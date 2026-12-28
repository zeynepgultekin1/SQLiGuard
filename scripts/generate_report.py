from pathlib import Path
import json, sys
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, ListFlowable, ListItem
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
ROOT=Path(__file__).resolve().parents[1]
metrics_path=ROOT/"models"/"metrics.json"
profile_path=ROOT/"data"/"processed"/"dataset_profile.json"
if not metrics_path.exists(): raise SystemExit("Önce python scripts/train_model.py çalıştırılmalı.")
m=json.loads(metrics_path.read_text(encoding="utf-8")); p=json.loads(profile_path.read_text(encoding="utf-8"))
font_regular = ROOT/"assets"/"DejaVuSans.ttf"
font_bold = ROOT/"assets"/"DejaVuSans-Bold.ttf"
if font_regular.exists() and font_bold.exists():
    pdfmetrics.registerFont(TTFont("TR", str(font_regular)))
    pdfmetrics.registerFont(TTFont("TRB", str(font_bold)))
else:
    pdfmetrics.registerFont(TTFont("TR","Helvetica"))
    pdfmetrics.registerFont(TTFont("TRB","Helvetica-Bold"))
s=getSampleStyleSheet()
s.add(ParagraphStyle(name="TitleTR",fontName="TRB",fontSize=19,leading=25,alignment=1,spaceAfter=14))
s.add(ParagraphStyle(name="H",fontName="TRB",fontSize=13,leading=17,spaceBefore=8,spaceAfter=6))
s.add(ParagraphStyle(name="B",fontName="TR",fontSize=9,leading=14,spaceAfter=7))
s.add(ParagraphStyle(name="SmallTR",fontName="TR",fontSize=8,leading=11))
s.add(ParagraphStyle(name="APA",fontName="TR",fontSize=8.2,leading=12,leftIndent=18,firstLineIndent=-18,spaceAfter=8))
story=[]
def para(t,st="B"): story.append(Paragraph(t,s[st]))
def page(title,body):
    para(title,"H")
    for x in body: para(x)
    story.append(PageBreak())
story += [Spacer(1,55),Paragraph("MAKİNE ÖĞRENMESİYLE<br/>SQL INJECTION TESPİTİ",s["TitleTR"]),Spacer(1,25)]
para("Proje Raporu", "H")
para("Öğrenci Adı Soyadı: Zeynep Gültekin")
para("Öğrenci Numarası: 02230224030")
para("Ders: Makine Öğrenmesi")
para("Tarih: 28.12.2026")
para("Bu rapor, kamuya açık etiketli SQL Injection veri seti üzerinde metin sınıflandırma modelleri geliştirilmesini, modellerin karşılaştırılmasını ve sonuçların FastAPI tabanlı web uygulamasında sunulmasını belgelemektedir.")
story.append(PageBreak())
page("ÖZET",[
f"Bu çalışmada web uygulamalarına ulaşan sorgu metinlerinin SQL Injection içerip içermediğini sınıflandıran makine öğrenmesi destekli bir prototip geliştirilmiştir. Kullanılan veri kaynağı {m['dataset_name']} dosyasıdır (Ibrahim & Alyasiri, 2026). Temizleme sonrasında {m['dataset_rows_after_cleaning']:,} kayıt kalmıştır.",
"Metinler kelime düzeyinde TF-IDF ve karakter düzeyinde hashing n-gram özellikleriyle temsil edilmiş; Logistic Regression, Linear SVM ve Random Forest algoritmaları karşılaştırılmıştır. Veri, sınıf oranı korunarak eğitim ve test kümelerine ayrılmıştır.",
f"Test kümesinde F1 ölçütüne göre seçilen en iyi model {m['best_model']} olmuştur. En iyi modelin F1 değeri {m['models'][m['best_model']]['f1']:.4f}, precision değeri {m['models'][m['best_model']]['precision']:.4f}, recall değeri {m['models'][m['best_model']]['recall']:.4f} ve ROC-AUC değeri {m['models'][m['best_model']]['roc_auc']:.4f} olarak ölçülmüştür.",
"Anahtar Kelimeler: SQL Injection, Makine Öğrenmesi, TF-IDF, FastAPI, Siber Güvenlik."
])
page("1. GİRİŞ",[
"SQL Injection, kullanıcı girdisinin SQL sorgusunun yapısını değiştirecek biçimde yorumlanmasıyla ortaya çıkan bir enjeksiyon zafiyetidir. Saldırının etkisi, uygulamanın veritabanı hesabına tanınan yetkilere bağlı olarak veri okuma, değiştirme veya silme gibi sonuçlar doğurabilir.",
"Bu projenin amacı, sorgu metinlerini otomatik sınıflandıran bir model geliştirmek ve modeli kullanıcıların erişebileceği bir web arayüzü üzerinden sunmaktır. Çalışma, ders yönergesinde belirtilen veri analizi, model geliştirme, arka uç servis ve dört web ekranını kapsar.",
"Bu prototip bir güvenlik katmanının veya WAF ürününün yerine geçmez. Makine öğrenmesi tahminleri olasılıksaldır; gerçek sistemlerde parametreli sorgular, en az ayrıcalık ilkesi ve güvenli yazılım geliştirme uygulamaları temel savunma olmaya devam eder (OWASP Foundation, n.d.-a, n.d.-b)."
])
page("2. VERİ SETİ VE VERİ ANALİZİ",[
f"Çalışmada kullanılan veri seti: {m['dataset_name']}. Temizleme ve çelişkili etiketli normalize metinlerin çıkarılmasından sonra toplam {p['rows']:,} örnek kullanılmıştır. Veri setindeki sınıf sayıları: normal={m['class_counts'].get('0',0):,}, SQLi={m['class_counts'].get('1',0):,}.",
f"Sorgu uzunluklarının ortalaması {p['mean_length']:.2f}, medyanı {p['median_length']:.2f}, minimumu {p['min_length']} ve maksimumu {p['max_length']} karakterdir.",
"Veri analizi notebook'u sınıf dağılımı, sorgu uzunluklarının sınıfa göre dağılımı, sık görülen tokenlar ve veri dengesizliği incelemelerini üretir. Tekrarlı örnekler kaldırılmış; aynı normalize metnin iki farklı etikete sahip olduğu çelişkili gruplar model eğitiminden çıkarılmıştır."
])
page("3. ÖN İŞLEME VE ÖZELLİK ÇIKARIMI",[
"Metinler boş değerlerden arındırılmış, metin ve etiket sütunları standartlaştırılmış, etiketler 0=normal ve 1=SQL Injection biçiminde ikili hale getirilmiştir. Aynı sorgu ve etiket tekrarları temizlenmiştir. Veri işleme ve tablo analizlerinde pandas kullanılmıştır (McKinney, 2010).",
"Logistic Regression ve Linear SVM için kelime TF-IDF (1-2 n-gram) ile karakter hashing n-gram (3-5 karakter) özellikleri birleştirilmiştir. Hashing yaklaşımı, sabit boyutlu özellik uzayı sağlayarak karakter özelliklerinin daha verimli çıkarılmasına yardımcı olur. Random Forest modeli ise hesaplama maliyetini sınırlamak için 1-2 n-gram kelime TF-IDF özellikleriyle eğitilmiştir.",
"Veri, stratified train-test split ile yüzde 80 eğitim ve yüzde 20 test olarak ayrılmıştır. random_state=42 sabitlenerek deneyin tekrarlanabilirliği artırılmıştır (Pedregosa et al., 2011)."
])
page("4. MODEL GELİŞTİRME VE DENEY DÜZENİ",[
"Üç farklı algoritma karşılaştırılmıştır: Logistic Regression, Linear Support Vector Machine (SVM) ve Random Forest. Logistic Regression doğrusal karar sınırı ve yorumlanabilir başlangıç modeli olarak; Linear SVM yüksek boyutlu seyrek metin vektörlerinde güçlü bir ayırıcı olarak; Random Forest doğrusal olmayan ilişkileri yakalayabilen ağaç topluluğu olarak seçilmiştir.",
"Üç model aynı stratified eğitim/test bölmesi üzerinde karşılaştırılmıştır. Logistic Regression ve Linear SVM kelime+karakter özelliklerini, Random Forest ise daha kompakt kelime özelliklerini kullanmıştır. Sınıf dengesizliğinin etkisini azaltmak amacıyla sınıf ağırlıkları kullanılmıştır. Linear SVM olasılık skoru sunabilmesi için kalibre edilmiştir.",
"Başarı değerlendirmesinde Accuracy, Precision, Recall, F1-score, ROC-AUC ve confusion matrix kullanılmıştır. Güvenlik bağlamında Recall önemlidir; saldırı örneklerinin kaçırılması risklidir. Bununla birlikte düşük Precision gereksiz alarm üretir. Bu nedenle F1 ve ROC-AUC birlikte değerlendirilmiştir."
])
para("5. DENEYSEL SONUÇLAR", "H")
para(f"Deneyde {m['train_rows']:,} kayıt eğitim, {m['test_rows']:,} kayıt test için kullanılmıştır. Sonuç tablosu:")
rows=[["Model","Accuracy","Precision","Recall","F1","ROC-AUC"]]
for name,v in m["models"].items():
    rows.append([name,*[f"{v[k]:.4f}" if v[k] is not None else "—" for k in ["accuracy","precision","recall","f1","roc_auc"]]])
t=Table(rows,colWidths=[120,65,65,65,55,65])
t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dce7f5")),("FONTNAME",(0,0),(-1,0),"TRB"),("FONTNAME",(0,1),(-1,-1),"TR"),("FONTSIZE",(0,0),(-1,-1),7.5),("GRID",(0,0),(-1,-1),.4,colors.grey),("PADDING",(0,0),(-1,-1),6)]))
story.append(t);story.append(Spacer(1,10))
# The confusion matrix is generated from the actual held-out test predictions.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.platypus import Image
best_metrics = m["models"][m["best_model"]]
cm = best_metrics["confusion_matrix"]
fig, ax = plt.subplots(figsize=(4.2, 2.7))
ax.imshow(cm, cmap="Blues")
ax.set_title(f"Confusion Matrix - {m['best_model']}")
ax.set_xlabel("Tahmin edilen sınıf")
ax.set_ylabel("Gerçek sınıf")
ax.set_xticks([0, 1], ["Normal", "SQLi"])
ax.set_yticks([0, 1], ["Normal", "SQLi"])
for i in range(2):
    for j in range(2):
        ax.text(j, i, f"{cm[i][j]:,}", ha="center", va="center", color="black", fontsize=11)
fig.tight_layout()
cm_path = ROOT / "assets" / "confusion_matrix.png"
fig.savefig(cm_path, dpi=180, bbox_inches="tight")
plt.close(fig)
story.append(Image(str(cm_path), width=260, height=167))
story.append(Spacer(1,5))
para(f"En iyi modelin hata matrisi: TN={cm[0][0]:,}, FP={cm[0][1]:,}, FN={cm[1][0]:,}, TP={cm[1][1]:,}. Bu test bölümünde {cm[1][0]:,} SQLi örneği kaçırılmış, {cm[0][1]:,} normal örnek yanlış alarm olarak sınıflandırılmıştır.", "SmallTR")
para(f"F1 ölçütüne göre seçilen model {m['best_model']} olmuştur. Seçim ölçütü, precision ve recall arasındaki dengeyi tek bir harmonik ortalamayla değerlendirmektir. Model performansları veri setinin dağılımı ve kullanılan test bölmesiyle sınırlıdır; bağımsız veri kaynaklarında ek doğrulama yapılması önerilir.")
story.append(PageBreak())
page("6. ARKA UÇ SERVİS VE WEB UYGULAMASI",[
"FastAPI tabanlı servis (FastAPI, n.d.), eğitilmiş model dosyasını yükleyerek sorgu analizi yapar. /api/analyze uç noktası SQLi var/yok kararı, güven düzeyi, saldırı olasılığı, tehlike seviyesi ve şüpheli kalıp açıklamalarını döndürür.",
"/api/quick-check uç noktası yazma sırasında hafif ve hızlı ön değerlendirme sunar. Bu kontrol kural tabanlıdır ve nihai model kararı olarak sunulmaz. /api/history geçmiş kayıtlarını arama ve sonuç türüne göre filtreleme olanağı verir; DELETE /api/history geçmişi temizler. /api/metrics karşılaştırılan modellerin performans metriklerini döndürür.",
"Web arayüzü dört ekrandan oluşur: Girdi Analizi, Analiz Sonucu, Model Performans Paneli ve Analiz Geçmişi. Performans ekranında tablo ve grafik; geçmiş ekranında arama, filtreleme ve tüm kayıtları temizleme işlevi bulunur."
])
page("7. GÜVENLİK, SINIRLILIKLAR VE ETİK",[
"Modelin çıktısı kesin hüküm değildir. Saldırganlar eğitim verisinde görülmeyen biçimler kullanabilir; meşru sorgular şüpheli kalıplara benzeyebilir. Bu nedenle yanlış pozitif ve yanlış negatifler düzenli incelenmelidir.",
"SQL Injection'a karşı temel önlem, kullanıcı girdisini SQL komut yapısından ayrı tutan parametreli sorgular kullanmaktır. Tablo/sütun adı gibi parametrelenemeyen yapısal seçimler izin listesiyle sınırlandırılmalıdır. Veritabanı hesabı en az ayrıcalıkla çalıştırılmalıdır.",
"Analiz geçmişi yerel SQLite veritabanında tutulur. Gerçek kullanıcı verileriyle çalışırken hassas bilgiler, kimlik bilgileri ve kişisel veriler kaydedilmemeli veya uygun şekilde maskelenmelidir. Bu uygulama akademik prototip olarak tasarlanmıştır."
])
page("8. SONUÇ VE GELECEK ÇALIŞMALAR",[
"Bu projede SQL Injection tespiti için uçtan uca bir makine öğrenmesi prototipi oluşturulmuştur. Veri hazırlama, keşifsel analiz, üç algoritmanın karşılaştırılması, en iyi modelin kaydedilmesi, API servisleri ve dört ekranlı web arayüzü tek bir proje yapısında birleştirilmiştir.",
"Gelecek çalışmalarda kaynak bazlı ve zamana göre ayrılmış testler, harici veri seti üzerinde çapraz doğrulama, karakter CNN/Transformer modelleri, model açıklanabilirliği, eşik optimizasyonu, kullanıcı kimlik doğrulaması ve denetim kayıtları eklenebilir."
])
para("KAYNAKÇA (APA 7)", "H")
references = [
    "Ibrahim, A., & Alyasiri, H. (2026). <i>Normal &amp; Malicious SQLi</i> (Version 1) [Data set]. Mendeley Data. https://doi.org/10.17632/sx84kj3xfz.1",
    "McKinney, W. (2010). Data structures for statistical computing in Python. <i>Proceedings of the 9th Python in Science Conference</i>, 56–61. https://doi.org/10.25080/Majora-92bf1922-00a",
    "OWASP Foundation. (n.d.-a). <i>Query parameterization cheat sheet</i>. https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html",
    "OWASP Foundation. (n.d.-b). <i>SQL injection prevention cheat sheet</i>. https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html",
    "FastAPI. (n.d.). <i>FastAPI documentation</i>. https://fastapi.tiangolo.com/",
    "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., &amp; Duchesnay, E. (2011). Scikit-learn: Machine learning in Python. <i>Journal of Machine Learning Research, 12</i>, 2825–2830. https://jmlr.org/papers/v12/pedregosa11a.html",
]
for reference in references:
    story.append(Paragraph(reference, s["APA"]))

def footer(c,doc):
    c.setTitle("Makine Öğrenmesiyle SQL Injection Tespiti - Proje Raporu")
    c.setAuthor("Zeynep Gültekin")
    c.setSubject("SQL Injection tespiti için makine öğrenmesi projesi")
    c.saveState();c.setFont("TR",7);c.setFillColor(colors.grey);c.drawString(42,22,"SQLiGuard - Makine Öğrenmesiyle SQL Injection Tespiti");c.drawRightString(A4[0]-42,22,f"Sayfa {doc.page}");c.restoreState()
out=ROOT/"reports"/"SQLi_Proje_Raporu.pdf"
SimpleDocTemplate(str(out),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=45,bottomMargin=40).build(story,onFirstPage=footer,onLaterPages=footer)
print(out)
