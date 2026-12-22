from fastapi.testclient import TestClient

from app import pet_assets, pet_preferences
from app.main import app


def test_settings_select_pages_without_starting_process(tmp_path, monkeypatch):
    monkeypatch.setattr(pet_assets, "data_directory", lambda: tmp_path)
    monkeypatch.setattr(pet_preferences, "data_directory", lambda: tmp_path)
    client = TestClient(app)
    initial = client.get("/api/pet/settings").json()
    assert [p["id"] for p in initial["pages"]][:2] == ["codex", "shiro"]
    def unexpected_process(*args, **kwargs):
        raise AssertionError("Selecting a page must not start a process")
    monkeypatch.setattr("app.pet_control.subprocess.Popen", unexpected_process)
    response = client.post("/api/pet/settings", json={"selected": "codex", "captions": False})
    assert response.status_code == 200
    assert response.json()["selected"] == "codex"
    assert response.json()["captions"] is False
    assert client.post("/api/pet/settings", json={"selected": "missing"}).status_code == 422
    preview = client.get("/api/pet/preview/codex")
    assert preview.status_code == 200 and preview.headers["content-type"] == "image/png"
    assert client.get("/api/pet/preview/missing").status_code == 404


def test_existing_artwork_switches_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(pet_assets, "data_directory", lambda: tmp_path)
    pet_assets.select_pet("shiro")
    artwork = pet_assets.PetArtwork(master=None)
    artwork.cache["old"] = object()
    pet_assets.select_pet("codex")
    assert artwork.refresh_selection(1000)
    assert artwork.folder.name == "codex"
    assert not artwork.cache
    assert not artwork.refresh_selection(1100)


def test_first_run_uses_shiro_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(pet_assets, "data_directory", lambda: tmp_path)
    assert pet_assets.selected_pet() == "shiro"
