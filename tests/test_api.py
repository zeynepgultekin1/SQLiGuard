from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def test_health():
    r=client.get("/api/health")
    assert r.status_code==200
def test_quick_check():
    r=client.post("/api/quick-check",json={"query":"SELECT * FROM users"})
    assert r.status_code==200
    assert "preliminary_risk" in r.json()
def test_empty_query_rejected():
    r=client.post("/api/quick-check",json={"query":""})
    assert r.status_code==422


def test_plain_select_is_not_flagged_as_sqli():
    r=client.post("/api/analyze",json={
        "query":"SELECT id, username, email FROM users WHERE id = 5;"
    })
    assert r.status_code==200
    data=r.json()
    assert data["is_sqli"] is False
    assert data["attack_probability"] == 0.0
    assert data["model_attack_probability"] > 0.5
    assert data["decision_note"]


def test_union_select_is_flagged_as_sqli():
    r=client.post("/api/analyze",json={
        "query":"SELECT * FROM users WHERE id = 1 UNION SELECT username, password FROM users;"
    })
    assert r.status_code==200
    assert r.json()["is_sqli"] is True


def test_boolean_injection_rule_overrides_low_model_score():
    r=client.post("/api/analyze",json={
        "query":"SELECT * FROM users WHERE username = 'admin' OR '1'='1';"
    })
    assert r.status_code==200
    data=r.json()
    assert data["is_sqli"] is True
    assert data["attack_probability"] >= 0.90
    assert data["decision_source"] == "Kural + ML"


def test_stacked_query_is_detected():
    r=client.post("/api/analyze",json={
        "query":"SELECT * FROM users WHERE id = 5; DROP TABLE users;"
    })
    assert r.status_code==200
    assert r.json()["is_sqli"] is True


def test_and_boolean_tautology_is_detected():
    r=client.post("/api/analyze",json={
        "query":"SELECT * FROM users WHERE username = 'admin' AND '1'='1';"
    })
    assert r.status_code==200
    data=r.json()
    assert data["is_sqli"] is True
    assert data["attack_probability"] >= 0.90
    assert any(x["pattern"] == "AND boolean tautolojisi" for x in data["suspicious_elements"])


def test_normal_and_filter_is_not_flagged_as_sqli():
    r=client.post("/api/analyze",json={
        "query":"SELECT * FROM users WHERE id = 5 AND active = 1;"
    })
    assert r.status_code==200
    assert r.json()["is_sqli"] is False


def test_history_search_filter_and_clear():
    client.delete("/api/history")
    client.post("/api/analyze",json={"query":"SELECT * FROM users"})
    client.post("/api/analyze",json={"query":"SELECT * FROM users WHERE id=1 UNION SELECT name FROM admins"})
    all_rows=client.get("/api/history").json()
    assert len(all_rows)==2
    assert len(client.get("/api/history?result_type=attack").json())==1
    assert len(client.get("/api/history?result_type=normal").json())==1
    assert len(client.get("/api/history?search=UNION").json())==1
    assert client.delete("/api/history").status_code==200
    assert client.get("/api/history").json()==[]
