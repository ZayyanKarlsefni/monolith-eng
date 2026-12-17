"""
Pipe Engineering Toolkit - aplikasi FastAPI.

Jalankan:  python run.py
Lalu buka: http://127.0.0.1:8000
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from .api.routes import router

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
FRONTEND_LEGACY = Path(__file__).resolve().parent.parent / "frontend-legacy"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


class NoCacheStaticFiles(StaticFiles):
    """StaticFiles tanpa Cache-Control eksplisit membuat browser memakai
    heuristic caching (menyajikan JS/CSS lama diam-diam setelah file
    diedit, cuma revalidasi lewat ETag kalau kita minta). `no-cache`
    memaksa revalidasi tiap request; masih bisa 304 kalau memang belum
    berubah, jadi murah untuk file lokal."""

    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response

app = FastAPI(
    title="Pipe Engineering Toolkit",
    description=(
        "Automasi perhitungan piping engineering. Modul aktif: Pipe Sizing "
        "(liquid, gas, steam, two-phase) berbasis ASME B36.10M/B36.19M, "
        "Crane TP-410, dan API RP 14E."
    ),
    version="0.1.0",
)

# Dev only: frontend disajikan dari origin yang sama, tapi CORS terbuka
# memudahkan bila nanti frontend dipisah.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/health")
def health() -> dict:
    from .core.fluid import COOLPROP_AVAILABLE
    return {"status": "ok", "coolprop": COOLPROP_AVAILABLE}


if (FRONTEND_DIST / "index.html").is_file():
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", NoCacheStaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")
    if (FRONTEND_DIST / "fonts").is_dir():
        app.mount("/fonts", NoCacheStaticFiles(directory=str(FRONTEND_DIST / "fonts")), name="fonts")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(FRONTEND_DIST / "index.html"),
                            headers={"Cache-Control": "no-cache"})

    @app.get("/modul", include_in_schema=False)
    def modul_page() -> FileResponse:
        return FileResponse(str(FRONTEND_DIST / "index.html"),
                            headers={"Cache-Control": "no-cache"})

    @app.get("/hero-nordic.jpeg", include_in_schema=False)
    def hero_background_image() -> FileResponse:
        return FileResponse(str(FRONTEND_DIST / "hero-nordic.jpeg"),
                            headers={"Cache-Control": "no-cache"})

    @app.get("/app/{full_path:path}", include_in_schema=False)
    def spa_app(full_path: str) -> FileResponse:
        return FileResponse(str(FRONTEND_DIST / "index.html"),
                            headers={"Cache-Control": "no-cache"})
elif (FRONTEND_LEGACY / "index.html").is_file():
    app.mount("/static", NoCacheStaticFiles(directory=str(FRONTEND_LEGACY)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(FRONTEND_LEGACY / "index.html"),
                            headers={"Cache-Control": "no-cache"})
elif FRONTEND.is_dir() and (FRONTEND / "style.css").is_file():
    app.mount("/static", NoCacheStaticFiles(directory=str(FRONTEND)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(FRONTEND / "index.html"),
                            headers={"Cache-Control": "no-cache"})
