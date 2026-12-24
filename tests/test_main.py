from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready():
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["ready"] is True


def test_config():
    r = client.get("/config")
    assert r.status_code == 200
    assert "environment" in r.json()
    assert "log_level" in r.json()


def test_predict():
    assert client.get("/predict?x=1").json()["label"] == "positive"


def test_ask(monkeypatch):
    monkeypatch.setenv("USE_LOCAL_FALLBACK", "1")
    r = client.post("/ask?prompt=bonjour")
    assert r.status_code == 200
    body = r.json()
    assert "latency_s" in body
    assert "total_tokens" in body
    assert body["total_tokens"] > 0
