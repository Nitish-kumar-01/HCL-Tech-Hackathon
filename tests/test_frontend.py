"""Phase 8 acceptance tests: offline vendored assets, SPA serving, and fixture coverage."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
from aegisiq.api.main import app
from aegisiq.core.config import BASE_DIR
from aegisiq.core.models import ResponseStatus


def test_frontend_serves_offline_without_cdn():
    frontend = BASE_DIR / "frontend"
    html = (frontend / "index.html").read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html

    with TestClient(app) as client:
        for path in [
            "/",
            "/styles.css",
            "/app.js",
            "/vendor/alpine.min.js",
            "/vendor/chart.umd.min.js",
            "/vendor/tailwind-browser.min.js",
            "/components/chat.js",
            "/components/evidence.js",
            "/components/explorer.js",
            "/components/admin.js",
            "/components/eval.js",
            "/fixtures/responses.json",
            "/fixtures/demo_state.json",
        ]:
            resp = client.get(path)
            assert resp.status_code == 200, f"Failed serving {path}"


def test_fixtures_cover_all_eight_statuses():
    fx_path = Path(BASE_DIR) / "frontend" / "fixtures" / "responses.json"
    data = json.loads(fx_path.read_text(encoding="utf-8"))
    statuses = {entry["status"] for entry in data.values()}
    assert {s.value for s in ResponseStatus}.issubset(statuses)

    demo_path = Path(BASE_DIR) / "frontend" / "fixtures" / "demo_state.json"
    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    assert len(demo["users"]) == 8


def test_streamlit_app_renders_cleanly():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(BASE_DIR / "streamlit_app.py"), default_timeout=15)
    at.run()
    assert not at.exception
    assert any("AegisIQ" in title.value for title in at.title)
