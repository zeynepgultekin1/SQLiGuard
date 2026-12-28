from pathlib import Path
import re
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

TEXT_CANDIDATES = ["query", "sentence", "payload", "full_query", "text", "request", "input", "url"]
LABEL_CANDIDATES = ["label", "class", "target", "type_attack", "is_sqli", "is_malicious", "result"]
BINARY_LABELS = {
    "0": 0, "1": 1,
    "normal": 0, "benign": 0, "safe": 0, "legitimate": 0,
    "malicious": 1, "attack": 1, "sqli": 1, "sql injection": 1,
    "true": 1, "false": 0,
}
MENDELEY_LABEL_RE = re.compile(r",\s*(malicious|normal)\s*,", re.IGNORECASE)


def normalize_col(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def locate_dataset(path=None):
    if path:
        p = Path(path)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            raise FileNotFoundError(f"Veri dosyası bulunamadı: {p}")
        if p.is_dir():
            raise ValueError(f"Veri dosyası yerine klasör verildi: {p}")
        return p

    candidates = sorted(
        p for p in RAW.rglob("*")
        if p.is_file() and p.suffix.lower() in (".csv", ".tsv", ".txt")
    )
    if not candidates:
        # The delivery archive also carries the cleaned, labeled dataset so
        # that a model can be retrained offline when the raw source is absent.
        cleaned_fallback = ROOT / "data" / "processed" / "cleaned_dataset.csv"
        if cleaned_fallback.is_file():
            return cleaned_fallback
        raise FileNotFoundError(
            "data/raw klasöründe CSV bulunamadı ve temizlenmiş veri yedeği de yok. "
            "Veri setini Mendeley kaynağından indirip data/raw klasörüne koyun."
        )
    # Prefer the named Mendeley file if multiple downloads/extractions exist.
    preferred = [p for p in candidates if "sqli_dataset" in p.name.lower()]
    return preferred[0] if preferred else candidates[0]


def read_mendeley_sqli(path):
    """
    Parse the supplied Mendeley export.

    Important: the downloaded file has a semicolon-separated header, but its
    records are comma-separated and padded with trailing semicolons. Query
    payloads can themselves contain commas, so locate the final
    ',Malicious,' / ',Normal,' marker instead of using a normal CSV split.
    A small number of source rows are truncated and are safely skipped.
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="latin-1")

    lines = text.splitlines()
    if not lines:
        raise ValueError("CSV dosyası boş.")

    header = lines[0].strip()
    if "query" not in header.lower() or "type attack" not in header.lower():
        return None

    records = []
    skipped = 0
    for line in lines[1:]:
        if not line.strip():
            continue

        # The source appends semicolon padding after the final numeric field.
        row = line.rstrip().rstrip(";")
        matches = list(MENDELEY_LABEL_RE.finditer(row))
        if not matches:
            skipped += 1
            continue

        # The actual class marker is the last such marker in the row. This
        # preserves commas that are part of the SQL payload itself.
        match = matches[-1]
        query = row[:match.start()].strip()
        label_text = match.group(1).lower()

        # Remove only a matching pair of CSV wrapper quotes; preserve SQL quotes.
        if len(query) >= 2 and query[0] == '"' and query[-1] == '"':
            query = query[1:-1].replace('""', '"')
        if not query:
            skipped += 1
            continue

        records.append((query, BINARY_LABELS[label_text]))

    if not records:
        return None

    result = pd.DataFrame(records, columns=["query", "label"])
    result.attrs["source_rows_skipped"] = skipped
    return result


def _read_regular_table(path):
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1", "utf-16"):
        for separator in (None, ",", ";", "\t"):
            try:
                candidate = pd.read_csv(
                    path, encoding=encoding, sep=separator,
                    engine="python", on_bad_lines="skip"
                )
                candidate.columns = [normalize_col(c) for c in candidate.columns]
                if len(candidate.columns) > 1:
                    return candidate
            except Exception as exc:
                last_error = exc
    raise ValueError(f"CSV okunamadı veya sütunlara ayrılamadı: {last_error}")


def load_dataset(path=None):
    p = locate_dataset(path)

    # Dataset-specific parser handles the mixed-delimiter Mendeley export.
    df = read_mendeley_sqli(p)
    if df is None:
        df = _read_regular_table(p)

    df.columns = [normalize_col(c) for c in df.columns]
    text_col = next((c for c in TEXT_CANDIDATES if c in df.columns), None)
    label_col = next((c for c in LABEL_CANDIDATES if c in df.columns), None)

    if text_col is None or label_col is None:
        raise ValueError(
            "Metin/etiket sütunları bulunamadı. "
            f"Algılanan sütunlar: {list(df.columns)}"
        )

    out = df[[text_col, label_col]].copy()
    out.columns = ["query", "label"]
    out["query"] = out["query"].fillna("").astype(str).str.strip()

    raw = out["label"].astype(str).str.strip().str.lower()
    mapped = raw.map(BINARY_LABELS)
    numeric = pd.to_numeric(raw, errors="coerce")
    out["label"] = mapped.fillna(numeric.where(numeric.isin([0, 1])))
    out = out.dropna(subset=["label"])
    out["label"] = out["label"].astype(int)
    out = out[out["query"].str.len() > 0]
    out = out.drop_duplicates(subset=["query", "label"])

    # Remove identical normalized payloads carrying contradictory labels.
    normalized = out["query"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
    conflicts = out.assign(_normalized=normalized).groupby("_normalized")["label"].nunique()
    conflicting_texts = set(conflicts[conflicts > 1].index)
    out = out.loc[~normalized.isin(conflicting_texts)].reset_index(drop=True)

    if out["label"].nunique() != 2:
        raise ValueError(
            "İki sınıf da bulunmalı. "
            f"Bulunan etiketler: {out['label'].unique().tolist()}. "
            "Veri setindeki etiket sütununu kontrol edin."
        )

    if out["label"].value_counts().min() < 2:
        raise ValueError("Her sınıfta eğitim/test ayrımı için en az iki örnek bulunmalı.")

    return out, p
