from pathlib import Path
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer, HashingVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix, classification_report
)
from sklearn.model_selection import train_test_split
from sklearn.svm import LinearSVC

from data_utils import load_dataset, ROOT


def calculate_metrics(y_true, prediction, probability):
    try:
        auc = float(roc_auc_score(y_true, probability))
    except Exception:
        auc = None
    return {
        "accuracy": float(accuracy_score(y_true, prediction)),
        "precision": float(precision_score(y_true, prediction, zero_division=0)),
        "recall": float(recall_score(y_true, prediction, zero_division=0)),
        "f1": float(f1_score(y_true, prediction, zero_division=0)),
        "roc_auc": auc,
        "confusion_matrix": confusion_matrix(y_true, prediction).tolist(),
        "classification_report": classification_report(
            y_true, prediction, zero_division=0, output_dict=True
        ),
    }


def main():
    started = time.time()
    dataset_path = sys.argv[1] if len(sys.argv) > 1 else None
    df, source = load_dataset(dataset_path)

    X = df["query"]
    y = df["label"].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    print(f"Veri seti: {source.name}", flush=True)
    print(
        f"Temiz kayıt: {len(df):,} | Normal: {(y == 0).sum():,} | "
        f"SQLi: {(y == 1).sum():,}",
        flush=True,
    )
    print(f"Eğitim: {len(X_train):,} | Test: {len(X_test):,}", flush=True)

    # A common rich word+character representation for the two linear models.
    linear_features = FeatureUnion([
        ("word", TfidfVectorizer(
            analyzer="word", ngram_range=(1, 2), min_df=2,
            max_features=30000, sublinear_tf=True, strip_accents="unicode",
            dtype=np.float32
        )),
        ("char", HashingVectorizer(
            analyzer="char", ngram_range=(3, 5), n_features=2**16,
            alternate_sign=False, norm="l2", dtype=np.float32
        )),
    ], n_jobs=1)

    print("Kelime ve karakter TF-IDF özellikleri hazırlanıyor...", flush=True)
    X_train_linear = linear_features.fit_transform(X_train)
    X_test_linear = linear_features.transform(X_test)
    print(
        f"Doğrusal modeller için özellik matrisi: "
        f"{X_train_linear.shape[0]:,} x {X_train_linear.shape[1]:,}",
        flush=True,
    )

    linear_models = {
        "Logistic Regression": LogisticRegression(
            max_iter=1500, class_weight="balanced", C=2.0,
            solver="liblinear", random_state=42
        ),
        "Linear SVM": CalibratedClassifierCV(
            estimator=LinearSVC(
                class_weight="balanced", C=1.0, random_state=42
            ),
            cv=3, method="sigmoid", n_jobs=-1
        ),
    }

    results = {}
    fitted = {}
    vectorizers = {}
    for name, model in linear_models.items():
        model_start = time.time()
        print(f"\n{name} eğitiliyor...", flush=True)
        model.fit(X_train_linear, y_train)
        prediction = model.predict(X_test_linear)
        probability = model.predict_proba(X_test_linear)[:, 1]
        results[name] = calculate_metrics(y_test, prediction, probability)
        results[name]["training_seconds"] = round(time.time() - model_start, 2)
        fitted[name] = model
        vectorizers[name] = linear_features
        print(
            f"{name}: Accuracy={results[name]['accuracy']:.4f}, "
            f"Precision={results[name]['precision']:.4f}, "
            f"Recall={results[name]['recall']:.4f}, "
            f"F1={results[name]['f1']:.4f}, "
            f"ROC-AUC={results[name]['roc_auc']}",
            flush=True,
        )

    # Random Forest is trained on a smaller word-only space. This avoids
    # excessive RAM/time costs from growing hundreds of trees over 70k sparse
    # word+character columns, while keeping the same train/test examples.
    rf_features = TfidfVectorizer(
        analyzer="word", ngram_range=(1, 2), min_df=2,
        max_features=12000, sublinear_tf=True, strip_accents="unicode",
        dtype=np.float32
    )
    print("\nRandom Forest için kompakt TF-IDF özellikleri hazırlanıyor...", flush=True)
    X_train_rf = rf_features.fit_transform(X_train)
    X_test_rf = rf_features.transform(X_test)
    rf_model = RandomForestClassifier(
        n_estimators=60, max_depth=20, min_samples_leaf=2,
        max_features="sqrt", class_weight="balanced_subsample",
        n_jobs=-1, random_state=42
    )
    model_start = time.time()
    print("Random Forest eğitiliyor...", flush=True)
    rf_model.fit(X_train_rf, y_train)
    rf_prediction = rf_model.predict(X_test_rf)
    rf_probability = rf_model.predict_proba(X_test_rf)[:, 1]
    results["Random Forest"] = calculate_metrics(
        y_test, rf_prediction, rf_probability
    )
    results["Random Forest"]["training_seconds"] = round(
        time.time() - model_start, 2
    )
    fitted["Random Forest"] = rf_model
    vectorizers["Random Forest"] = rf_features
    print(
        f"Random Forest: Accuracy={results['Random Forest']['accuracy']:.4f}, "
        f"Precision={results['Random Forest']['precision']:.4f}, "
        f"Recall={results['Random Forest']['recall']:.4f}, "
        f"F1={results['Random Forest']['f1']:.4f}, "
        f"ROC-AUC={results['Random Forest']['roc_auc']}",
        flush=True,
    )

    best_name = max(
        results,
        key=lambda n: (
            results[n]["f1"],
            results[n]["recall"],
            results[n]["roc_auc"] or 0,
        ),
    )

    models_dir = ROOT / "models"
    processed_dir = ROOT / "data" / "processed"
    models_dir.mkdir(exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    artifact = {
        "vectorizer": vectorizers[best_name],
        "model": fitted[best_name],
        "model_name": best_name,
        "label_map": {"0": "Normal", "1": "Malicious"},
        "version": 1,
    }
    joblib.dump(artifact, models_dir / "best_model.joblib", compress=3)

    metrics = {
        "dataset_name": source.name,
        "dataset_rows_after_cleaning": int(len(df)),
        "class_counts": {
            str(int(k)): int(v)
            for k, v in df["label"].value_counts().sort_index().items()
        },
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "test_size": 0.2,
        "random_state": 42,
        "models": results,
        "best_model": best_name,
        "feature_method": (
            "Logistic Regression / Linear SVM: Word TF-IDF + hashed Character n-grams; "
            "Random Forest: compact Word TF-IDF"
        ),
        "training_seconds_total": round(time.time() - started, 2),
        "notes": (
            "Stratified holdout (80/20). Duplicate rows and contradictory "
            "normalized query labels were removed before splitting. "
            "Character n-grams use a fixed hashing space for efficient "
            "feature extraction; Random Forest uses a compact word-only "
            "feature space for computational efficiency."
        ),
    }
    (models_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    profile = {
        "rows": int(len(df)),
        "class_counts": metrics["class_counts"],
        "mean_length": float(df["query"].str.len().mean()),
        "median_length": float(df["query"].str.len().median()),
        "max_length": int(df["query"].str.len().max()),
        "min_length": int(df["query"].str.len().min()),
        "top_tokens": pd.Series(
            " ".join(df["query"].str.lower()).split()
        ).value_counts().head(20).to_dict(),
    }
    (processed_dir / "dataset_profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    df.to_csv(processed_dir / "cleaned_dataset.csv", index=False)

    print("\n" + "=" * 58, flush=True)
    print(f"En iyi model: {best_name}", flush=True)
    print(f"Toplam süre: {time.time() - started:.1f} saniye", flush=True)
    print("Kaydedildi: models/best_model.joblib", flush=True)
    print("Kaydedildi: models/metrics.json", flush=True)
    print("Kaydedildi: data/processed/cleaned_dataset.csv", flush=True)


if __name__ == "__main__":
    main()
