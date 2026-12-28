# SQLiGuard – Makine Öğrenmesi Destekli SQL Injection Tespit Sistemi

## Proje Hakkında
SQLiGuard, makine öğrenmesi algoritmaları kullanarak SQL Injection saldırılarını tespit etmek amacıyla geliştirilmiş akademik bir güvenlik uygulamasıdır.

## Kullanılan Teknolojiler
- Python
- FastAPI
- Scikit-learn
- Pandas ve NumPy
- HTML, CSS, JavaScript
- SQLite
- Jupyter Notebook

## Proje Özellikleri
- SQL sorgularının güvenlik analizi
- SQL Injection saldırılarının tespiti
- Makine öğrenmesi modellerinin karşılaştırılması
- Model performans metriklerinin görüntülenmesi
- Analiz sonuçlarının kaydedilmesi
- Analiz geçmişinin görüntülenmesi
- API desteği

## Makine Öğrenmesi
Projede Logistic Regression, Linear SVM ve Random Forest algoritmaları karşılaştırılmaktadır. Modeller Accuracy, Precision, Recall, F1 ve ROC-AUC metrikleriyle değerlendirilmektedir.

## Kurulum
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Tarayıcıdan `http://127.0.0.1:8000` adresine gidilebilir.

## Testler
```bash
python -m pytest -q
```

## Proje Sahibi
Zeynep Gültekin

## Proje Türü
Yazılım Projesi – 2026
