from fastapi.testclient import TestClient

from app import api_settings
from app.main import app


def test_gemini_api_key_is_saved_and_never_returned(tmp_path, monkeypatch):
    monkeypatch.setattr(api_settings, "config_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(app)
    assert client.get("/api/settings/gemini").json() == {"configured": False, "masked": ""}
    assert client.put("/api/settings/gemini", json={"api_key": "too-short"}).status_code == 422
    secret = "AIzaSyExampleLocalTestKey1234567890"
    saved = client.put("/api/settings/gemini", json={"api_key": secret})
    assert saved.status_code == 200
    assert saved.json() == {"configured": True, "masked": "••••7890"}
    assert secret not in saved.text
    assert api_settings.config_path().read_text().find(secret) >= 0
    assert client.get("/api/settings/gemini").json() == saved.json()


def test_api_key_clear_removes_server_value(tmp_path, monkeypatch):
    monkeypatch.setattr(api_settings, "config_path", lambda: tmp_path / ".env")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyExampleLocalTestKey1234567890")
    client = TestClient(app)
    assert client.delete("/api/settings/gemini").json() == {"configured": False, "masked": ""}
    assert "GEMINI_API_KEY" not in __import__("os").environ
