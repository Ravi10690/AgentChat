"""Tests for the server-side model catalogue (GET/PUT /api/models + store)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import server.core.model_catalog as catalog_mod
from server.api.models import router
from server.core.model_catalog import load_catalog, save_catalog, DEFAULT_PROVIDERS


@pytest.fixture
def tmp_catalog(tmp_path, monkeypatch):
    """Point the catalogue at an isolated temp file so the real one is untouched."""
    path = tmp_path / "model_catalog.json"
    monkeypatch.setattr(catalog_mod, "CATALOG_PATH", path)
    return path


@pytest.fixture
def client(tmp_catalog):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


SAMPLE = {
    "providers": [
        {"id": "groq", "label": "Groq", "color": "#f55036", "models": [
            {"id": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B"},
        ]},
    ]
}


# ── store unit tests ─────────────────────────────────────────────────────────

def test_load_returns_defaults_when_no_file(tmp_catalog):
    assert not tmp_catalog.exists()
    cat = load_catalog()
    assert [p["id"] for p in cat] == [p["id"] for p in DEFAULT_PROVIDERS]


def test_save_then_load_roundtrip(tmp_catalog):
    save_catalog(SAMPLE["providers"])
    assert tmp_catalog.exists()
    assert load_catalog() == SAMPLE["providers"]


def test_load_falls_back_on_corrupt_file(tmp_catalog):
    tmp_catalog.write_text("{ not valid json")
    cat = load_catalog()
    assert [p["id"] for p in cat] == [p["id"] for p in DEFAULT_PROVIDERS]


# ── API tests ────────────────────────────────────────────────────────────────

def test_get_models_returns_defaults(client):
    resp = client.get("/api/models")
    assert resp.status_code == 200
    ids = [p["id"] for p in resp.json()["providers"]]
    assert ids == [p["id"] for p in DEFAULT_PROVIDERS]


def test_put_persists_and_get_reflects(client, tmp_catalog):
    put = client.put("/api/models", json=SAMPLE)
    assert put.status_code == 200
    assert put.json() == SAMPLE
    assert tmp_catalog.exists()
    assert client.get("/api/models").json() == SAMPLE


def test_edit_survives_restart(client, tmp_catalog):
    """Persistence: a fresh app reading the same file still sees the edit."""
    client.put("/api/models", json=SAMPLE)
    fresh = FastAPI()
    fresh.include_router(router, prefix="/api")
    fresh_client = TestClient(fresh)
    assert fresh_client.get("/api/models").json() == SAMPLE


def test_put_preserves_slashes_in_model_id(client):
    payload = {"providers": [
        {"id": "nvidia", "label": "NVIDIA", "color": "#76b900", "models": [
            {"id": "meta/llama-3.1-405b-instruct", "label": "Llama 3.1 405B"},
        ]},
    ]}
    client.put("/api/models", json=payload)
    got = client.get("/api/models").json()
    assert got["providers"][0]["models"][0]["id"] == "meta/llama-3.1-405b-instruct"


def test_put_applies_default_color(client):
    """color is optional — a provider without one gets the default."""
    resp = client.put("/api/models", json={"providers": [
        {"id": "x", "label": "X", "models": []},
    ]})
    assert resp.status_code == 200
    assert resp.json()["providers"][0]["color"] == "#888888"


def test_put_rejects_malformed_body(client):
    # missing required 'label' → 422 validation error
    resp = client.put("/api/models", json={"providers": [{"id": "x"}]})
    assert resp.status_code == 422
