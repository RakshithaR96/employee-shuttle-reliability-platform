"""Serving the built web app from the API (app/web.py)."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import mount_frontend


def _app(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(
        '<meta property="og:image" content="__PUBLIC_URL__/og-preview.png">'
    )
    (tmp_path / "assets" / "app.js").write_text("console.log('hi')")
    app = FastAPI()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    mount_frontend(app, tmp_path)
    return TestClient(app, base_url="https://demo.example.com")


def test_index_gets_the_public_url(tmp_path: Path) -> None:
    response = _app(tmp_path).get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'content="https://demo.example.com/og-preview.png"' in response.text


def test_static_files_and_api_are_served(tmp_path: Path) -> None:
    client = _app(tmp_path)

    assert client.get("/assets/app.js").text == "console.log('hi')"
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/missing.js").status_code == 404
