# SQLiGuard — Makine Öğrenmesiyle SQL Injection Tespiti

Bu proje, ders yönergesindeki dört bileşeni karşılamak üzere hazırlanmıştır: veri analizi, en az üç algoritmanın karşılaştırılması, backend API ve Streamlit kullanılmadan hazırlanmış dört ekranlı web arayüzü.

## Teknoloji
- Python 3.10+
- Pandas, Scikit-learn, Matplotlib
- FastAPI + Uvicorn
- HTML, CSS, JavaScript
- SQLite (analiz geçmişi)
- Jupyter Notebook

## Veri seti

Veri okuma betiği Mendeley dosyasındaki karışık ayraç biçimini (başlıkta `;`, veri satırlarında `,`) ve sorgu metninin içindeki virgülleri dikkate alır. Etiket satırından güvenilir biçimde ayrılır; bozuk/kesilmiş satırlar atlanır. 
Kullanılan kaynak: **Normal & Malicious SQLi**, Ahmed Ibrahim ve Hasanen Alyasiri (2026), Mendeley Data, CC BY 4.0.
- DOI: https://doi.org/10.17632/sx84kj3xfz.1
- Resmî indirme sayfası: https://data.mendeley.com/datasets/sx84kj3xfz/1
- 64.000'den fazla normal ve kötü amaçlı web isteği kaydı olarak tanımlanmıştır.
- Bu teslim paketinde kullanılan ham CSV ve temizlenmiş veri dosyası eğitim/yeniden üretilebilirlik amacıyla yer alır. Veri setinin asıl lisans ve atıf koşulları için yukarıdaki Mendeley kaynağı esas alınmalıdır. İndirme betiği de yeniden edinim için mevcuttur.

## Windows kurulum ve çalıştırma
1. Python 3.10 veya üzerini kurun.
2. CMD/PowerShell'de proje klasörüne girin.
3. Sanal ortam oluşturup etkinleştirin:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```
4. Paketleri kurun:
   ```powershell
   python -m pip install -r requirements.txt
   ```
5. Veri setini indirin:
   ```powershell
   python scripts\download_dataset.py
   ```
   Otomatik indirme başarısız olursa resmî Mendeley sayfasında **Download All** seçin ve indirilen CSV/ZIP'i `data/raw/` klasörüne koyun.
6. Model eğitimi ve üç algoritmanın karşılaştırılması (ilk eğitim donanıma göre birkaç dakika sürebilir):
   ```powershell
   python scripts\train_model.py
   ```
7. Eğitim metrikleriyle APA kaynakçalı PDF raporu üretin:
   ```powershell
   python scripts\generate_report.py
   ```
8. Uygulamayı başlatın:
   ```powershell
   python -m uvicorn app.main:app --reload
   ```
9. Tarayıcıda açın: http://127.0.0.1:8000

## Ekranlar
1. Girdi Analizi — sorgu girişi, yazarken hızlı ön değerlendirme, tehlike uyarısı, tam analiz.
2. Analiz Sonucu — SQLi var/yok, güven, saldırı olasılığı, tehlike seviyesi ve şüpheli unsurlar.
3. Model Performansı — üç modelin metrik tablosu ve grafik; en iyi model gerekçesi.
4. Analiz Geçmişi — liste, arama, sonuç türü filtresi ve tüm geçmişi silme.

## API uç noktaları
- `GET /api/health`
- `POST /api/quick-check` — `{ "query": "..." }`
- `POST /api/analyze` — `{ "query": "..." }`
- `GET /api/history?search=&result_type=all|attack|normal`
- `DELETE /api/history`
- `GET /api/metrics`

## Notebook
`notebooks/01_veri_analizi_ve_model.ipynb` veri keşfi grafiklerini, veri kalite kontrollerini, model karşılaştırma tablosunu ve Linear SVM hata matrisini kayıtlı hücre çıktılarıyla gösterir. Komut satırı eğitimi için `scripts/train_model.py` kullanılır.

## Önemli değerlendirme notları
- Eğitim sonuçları veri setinin gerçek içeriğiyle `train_model.py` çalıştırıldıktan sonra üretilir. Proje, sonuç uydurmamak için önceden sahte başarı metrikleri içermez.
- `scripts/generate_report.py` gerçek `metrics.json` dosyasını okuyarak raporun deneysel sonuçlarını doldurur.
- Hızlı ön kontrol endpoint'i hafif kural tabanlı uyarıdır; tam analiz yerine geçmez.
- Bu uygulama akademik prototiptir; üretim güvenlik ürünü değildir. Gerçek uygulamalarda SQL sorguları mutlaka parametreli hazırlanmalıdır.

## Tek tıkla başlatma (Windows)

Proje klasöründeki `BASLAT.bat` dosyasına çift tıklayın. Betik sanal ortamı ve paketleri kontrol eder, veri dosyasını kontrol eder, üç modeli eğitir, PDF raporunu üretir ve web sunucusunu başlatır. Veri seti zaten `data/raw/sqli_dataset.csv` içindeyse yeniden indirmeye çalışmaz.

## Testler

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Bu teslim paketinde ham ve temizlenmiş veri, `models/best_model.joblib` ve `models/metrics.json` eğitilmiş olarak bulunur. Ham CSV bulunmadığında eğitim betiği temizlenmiş veri dosyasını çevrimdışı yedek olarak kullanabilir. `BASLAT.bat` bunları bulursa eğitimi tekrar çalıştırmadan uygulamayı açar. Veri setini değiştirirseniz modeli yeniden eğitmek için proje klasöründe ` .venv\Scripts\python.exe scripts\train_model.py` komutunu çalıştırabilirsiniz.


## Analiz karar mantığı
Tam analizde Linear SVM tahmini, açıklayıcı güvenlik kurallarıyla birlikte değerlendirilir. Tek ifadeli, geleneksel ve yapısal olarak basit `SELECT` sorgularında modelin bilinen yanlış pozitif davranışını önleyen dar kapsamlı bir kontrol bulunur. UNION SELECT, OR tabanlı boolean koşulları, zaman geciktirme, yığın sorgular ve veri silme/değiştirme komutları gibi yüksek güvenli saldırı imzaları, model skoru düşük kalsa bile kural tabanlı kontrolle yakalanır. Tek başına SQL yorum işareti ise her durumda saldırı kabul edilmez; model ve diğer göstergelerle birlikte değerlendirilir. API yanıtındaki `model_attack_probability` ham model skorunu, `attack_probability` ise son karar için kullanılan birleşik risk skorunu gösterir. Kural tabanlı override uygulandığında bu birleşik skor en az %90 olarak gösterilir; bu değer kalibre edilmiş bir olasılık veya güvenlik garantisi değildir. Bu yaklaşım akademik prototip içindir; üretim ortamında gerçek SQL güvenliği için parametreli sorgular ve sunucu tarafı erişim kontrolleri gerekir.
