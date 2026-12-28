@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo [1/4] Sanal ortam kontrol ediliyor...
if not exist ".venv\\Scripts\\python.exe" (
    python -m venv .venv
    if errorlevel 1 (
        echo HATA: Sanal ortam olusturulamadi. Python kurulumunu kontrol edin.
        pause
        exit /b 1
    )
)
set "PY=.venv\\Scripts\\python.exe"

echo [2/4] Kutuphaneler kontrol ediliyor...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo HATA: Kutuphaneler kurulamadi. Internet baglantisini kontrol edin.
    pause
    exit /b 1
)

echo [3/4] Model kontrol ediliyor...
if not exist "models\\best_model.joblib" set "NEED_TRAIN=1"
if not exist "models\\metrics.json" set "NEED_TRAIN=1"

if defined NEED_TRAIN (
    echo Egitilmis model bulunamadi. Veri seti kontrol ediliyor...
    set "DATASET="
    if exist "data\raw\*.csv" (
        set "DATASET=data\raw\sqli_dataset.csv"
    ) else if exist "data\processed\cleaned_dataset.csv" (
        set "DATASET=data\processed\cleaned_dataset.csv"
        echo Ham veri yok; paketteki temizlenmis veri kullanilacak.
    ) else (
        "%PY%" scripts\download_dataset.py
        if exist "data\raw\*.csv" set "DATASET=data\raw\sqli_dataset.csv"
    )
    if not defined DATASET (
        echo HATA: Egitim verisi bulunamadi.
        pause
        exit /b 1
    )
    echo Model egitimi baslatiliyor...
    "%PY%" scripts\train_model.py "%DATASET%"
    if errorlevel 1 (
        echo HATA: Model egitimi basarisiz oldu. Yukaridaki hata mesajini kontrol edin.
        pause
        exit /b 1
    )
) else (
    echo Hazir egitilmis model bulundu. Veri seti indirme ve egitim atlandi.
)

echo PDF raporu guncelleniyor...
"%PY%" scripts\\generate_report.py
if errorlevel 1 (
    echo UYARI: PDF raporu olusturulamadi.
)

echo [4/4] Web uygulamasi baslatiliyor...
echo Tarayicida http://127.0.0.1:8000 adresini acin.
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
