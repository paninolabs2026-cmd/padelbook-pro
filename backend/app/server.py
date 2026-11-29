"""Servidor de demo: API en /api + web (React) en el mismo contenedor. Desarrollado por Panino Labs."""
import os, pathlib
from starlette.responses import FileResponse
from .main import app as api

if os.getenv("DEMO_MODE") == "1":
    from .demo import seed
    seed()

DIST = pathlib.Path(os.getenv("FRONTEND_DIST", "/srv/static")).resolve()
API_PATHS = ("/docs", "/openapi.json", "/redoc", "/media")

class Site:
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await api(scope, receive, send)
        path = scope["path"]
        if path == "/api" or path.startswith("/api/"):
            scope = dict(scope); scope["path"] = path[4:] or "/"
            if "raw_path" in scope and scope["raw_path"]: scope["raw_path"] = scope["raw_path"][4:] or b"/"
            return await api(scope, receive, send)
        if path in API_PATHS or path.startswith("/media/"):
            return await api(scope, receive, send)
        f = (DIST / path.lstrip("/")).resolve()
        if not (f.is_file() and DIST in f.parents):
            f = DIST / "index.html"  # fallback SPA (/club/<slug>)
        headers = {"Cache-Control": "public, max-age=31536000, immutable"} if "/assets/" in str(f) else {"Cache-Control": "no-cache"}
        return await FileResponse(f, headers=headers)(scope, receive, send)

site = Site()
