"""Serve the built web app from the API process (used by the demo image).

Enabled when FRONTEND_DIST points at a Vite build (frontend/dist). The API
stays under /api; everything else is the web app. index.html is served
with the public URL filled in, so link previews (WhatsApp, LinkedIn) get
absolute og:image and og:url values.
"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

PUBLIC_URL_PLACEHOLDER = "__PUBLIC_URL__"


def mount_frontend(app: FastAPI, dist: Path) -> None:
    index_html = (dist / "index.html").read_text(encoding="utf-8")

    @app.get("/", include_in_schema=False)
    def index(request: Request) -> HTMLResponse:
        base_url = str(request.base_url).rstrip("/")
        return HTMLResponse(index_html.replace(PUBLIC_URL_PLACEHOLDER, base_url))

    app.mount("/", StaticFiles(directory=dist), name="frontend")
