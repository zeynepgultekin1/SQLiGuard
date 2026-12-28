from pathlib import Path
from datetime import datetime, timezone
import json, re, sqlite3, joblib, numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "best_model.joblib"
METRICS_PATH = ROOT / "models" / "metrics.json"
DB_PATH = ROOT / "data" / "analysis_history.db"
app = FastAPI(title="SQLiGuard - Makine Öğrenmesiyle SQL Injection Tespiti", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
model_bundle = None

class QueryInput(BaseModel):
    query: str = Field(min_length=1, max_length=10000)

SUSPICIOUS_PATTERNS = [
    ("UNION SELECT", r"\bunion\s+(all\s+)?select\b", "UNION tabanlı sorgu birleştirme ifadesi"),
    ("BOOLEAN koşulu", r"\bor\b\s+['\"]?\w+['\"]?\s*=\s*['\"]?\w+", "Şüpheli OR karşılaştırması"),
    ("AND boolean tautolojisi", r"\band\s+(?:'(\w+)'|\"(\w+)\"|(\w+))\s*=\s*(?:'\1'|\"\2\"|\3)", "AND ile kurulan sabitler arası doğru koşul"),
    ("Yorum işareti", r"(--|#|/\*)", "SQL yorum işareti"),
    ("Zaman geciktirme", r"\b(sleep|benchmark|waitfor\s+delay|pg_sleep)\s*\(", "Zaman geciktirme fonksiyonu"),
    ("Yığın sorgu", r";\s*(select|insert|update|delete|drop|alter)\b", "Noktalı virgülle ikinci SQL komutu"),
    ("Tehlikeli DDL/DML", r"\b(drop\s+table|truncate\s+table|delete\s+from)\b", "Veri silme/değiştirme komutu"),
    ("Sistem şeması", r"\b(information_schema|sqlite_master|sysobjects)\b", "Sistem şeması/tablosu referansı"),
    ("Kimlik doğrulama atlatma", r"(['\"]\s*or\s+['\"]?1['\"]?\s*=\s*['\"]?1)", "Her zaman doğru olabilecek koşul")
]

def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS analyses(
        id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL, is_sqli INTEGER NOT NULL,
        confidence REAL NOT NULL, severity TEXT NOT NULL, model_name TEXT NOT NULL,
        suspicious_json TEXT NOT NULL, created_at TEXT NOT NULL)""")
    con.commit()
    return con

def load_bundle():
    global model_bundle
    if model_bundle is None and MODEL_PATH.exists():
        model_bundle = joblib.load(MODEL_PATH)
    return model_bundle

def explain(query):
    found=[]
    for label, pattern, desc in SUSPICIOUS_PATTERNS:
        if re.search(pattern, query, flags=re.I):
            found.append({"pattern":label,"description":desc})
    return found

def is_plain_read_query(query):
    """Recognize a narrow, conventional SELECT form to suppress obvious ML false positives."""
    q = query.strip()
    if not q or not re.match(r"^select\b", q, flags=re.I):
        return False

    # Ambiguous or injection-oriented constructs always fall back to the ML model.
    blocked = (
        r"(--|#|/\*|\*/|;\s*\S|\b(union|intersect|except|or|sleep|"
        r"benchmark|waitfor|pg_sleep|information_schema|insert|update|delete|"
        r"drop|alter|exec|execute)\b|\b\d+\s*=\s*\d+\b)"
    )
    if re.search(blocked, q, flags=re.I):
        return False

    allowed = r"""^[A-Za-z0-9_\s.,*`"()='<>!+-]+;?$"""
    if not re.fullmatch(allowed, q):
        return False

    # Require a conventional SELECT ... FROM ... shape.
    if not re.search(r'^select\s+.+?\s+from\s+[A-Za-z0-9_`".]+', q, flags=re.I):
        return False

    # Avoid treating nested queries or malformed quoting as benign.
    if q.count("(") != q.count(")") or q.count("'") % 2 or q.count('"') % 2:
        return False
    return True


def quick_check(query):
    found=explain(query)
    # Deliberately conservative fast pre-screen; the ML endpoint is authoritative.
    risk = min(0.99, 0.12 + 0.24*len(found))
    return {"preliminary_risk": round(risk,4), "warning": bool(found),
            "severity": "Yüksek" if len(found)>=2 else ("Orta" if found else "Düşük"),
            "suspicious_elements":found,
            "message":"Bu sonuç hızlı ön değerlendirmedir; kesin değerlendirme için tam analiz yapın."}

@app.get("/api/health")
def health():
    return {"status":"ok","model_loaded":load_bundle() is not None}

@app.post("/api/quick-check")
def quick(payload: QueryInput):
    return quick_check(payload.query)

@app.post("/api/analyze")
def analyze(payload: QueryInput):
    bundle=load_bundle()
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model bulunamadı. Önce veri setini indirip python scripts/train_model.py çalıştırın.")
    q=payload.query.strip()
    if not q: raise HTTPException(status_code=422, detail="Sorgu boş olamaz.")
    vec=bundle["vectorizer"].transform([q])
    clf=bundle["model"]
    if hasattr(clf,"predict_proba"):
        prob=float(clf.predict_proba(vec)[0][1])
    else:
        score=float(clf.decision_function(vec)[0])
        prob=float(1/(1+np.exp(-np.clip(score,-30,30))))
    model_prob = prob
    suspicious=explain(q)

    # A narrow structural guard prevents the known false positive on ordinary
    # single-statement SELECT queries. The raw ML score remains available for
    # transparency; suspicious/ambiguous input is always evaluated by the model.
    plain_read = is_plain_read_query(q) and not suspicious
    strong_rule_labels = {
        "UNION SELECT", "BOOLEAN koşulu", "AND boolean tautolojisi",
        "Zaman geciktirme", "Yığın sorgu", "Tehlikeli DDL/DML",
        "Kimlik doğrulama atlatma"
    }
    rule_override = any(item["pattern"] in strong_rule_labels for item in suspicious)

    if plain_read:
        pred = 0
        prob = 0.0
    elif rule_override:
        # High-confidence attack signatures must not be hidden by a low ML score.
        pred = 1
        prob = max(prob, 0.90)
    else:
        pred = int(prob >= 0.5)

    if pred:
        severity="Kritik" if prob>=0.90 or len(suspicious)>=3 else ("Yüksek" if prob>=0.75 else "Orta")
    else:
        severity="Düşük"
    result={"is_sqli":bool(pred),"label":"SQL Injection Tespit Edildi" if pred else "SQL Injection Tespit Edilmedi",
            "confidence":round(prob if pred else 1-prob,4),"attack_probability":round(prob,4),
            "severity":severity,"suspicious_elements":suspicious,
            "model_name":bundle["model_name"],
            "model_attack_probability":round(model_prob,4),
            "decision_note":(
                "Standart, tek ifadeli SELECT yapısı nedeniyle olası model yanlış pozitifi engellendi."
                if plain_read else (
                    "Yüksek güvenli saldırı imzası kural tabanlı kontrolle doğrulandı."
                    if rule_override else ""
                )
            ),
            "decision_source": "Kural + ML" if rule_override else ("Yapısal kontrol + ML" if plain_read else "ML"),
            "created_at":datetime.now(timezone.utc).isoformat()}
    con=db()
    con.execute("INSERT INTO analyses(query,is_sqli,confidence,severity,model_name,suspicious_json,created_at) VALUES(?,?,?,?,?,?,?)",
                (q,pred,result["confidence"],severity,bundle["model_name"],json.dumps(suspicious,ensure_ascii=False),result["created_at"]))
    con.commit(); con.close()
    return result

@app.get("/api/history")
def history(search: str = "", result_type: str = "all", limit: int = Query(200,ge=1,le=1000)):
    con=db()
    sql="SELECT * FROM analyses WHERE query LIKE ?"
    args=[f"%{search}%"]
    if result_type=="attack": sql+=" AND is_sqli=1"
    elif result_type=="normal": sql+=" AND is_sqli=0"
    sql+=" ORDER BY id DESC LIMIT ?"; args.append(limit)
    rows=con.execute(sql,args).fetchall(); con.close()
    return [dict(r, suspicious_elements=json.loads(r["suspicious_json"])) for r in rows]

@app.delete("/api/history")
def clear_history():
    con=db(); con.execute("DELETE FROM analyses"); con.commit(); con.close()
    return {"deleted":True,"message":"Analiz geçmişi tamamen temizlendi."}

@app.get("/api/metrics")
def metrics():
    if not METRICS_PATH.exists():
        raise HTTPException(status_code=404,detail="Performans metrikleri henüz üretilmedi. Önce model eğitimi yapın.")
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))

app.mount("/", StaticFiles(directory=str(ROOT/"app"/"static"),html=True), name="static")
