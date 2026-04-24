from fastapi.testclient import TestClient

from seo_audit.api import create_app


def test_healthz():
    client = TestClient(create_app())
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_audits_unknown_id_404s():
    client = TestClient(create_app())
    r = client.get("/audits/nonexistent")
    assert r.status_code == 404
