import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

# from app.middleware.dbmiddleware import DBSessionMiddleware
from app.admin.settings import admin, platform_admin
from app.config import settings
from app.routers import (
    cashier_router,
    kitchen_router,
    login_router,
    reports_router,
    user_router,
    waiter_router,
)

app = FastAPI(title="ZIYOFAT-DAY")

# CSS/JS/JSON'ni siqib yuboradi: admin paneldagi tabler.css (~520 KB), DataTables
# (~350 KB), remixicon.css (~120 KB) tarmoq orqali 4-8 marta kichikroq boradi.
app.add_middleware(GZipMiddleware, minimum_size=1024)

# Frontend (index.html, JS, CSS) har safar server bilan tekshiriladi: fayl
# o'zgarmagan bo'lsa brauzer 304 oladi va keshdagisini ishlatadi, o'zgargan bo'lsa
# yangisini yuklaydi. Aks holda brauzer eski JS'ni soatlab ishlatib, yangilanishdan
# keyin "rol aniqlanmadi" kabi xatolar chiqadi.
NO_CACHE = {"Cache-Control": "no-cache"}


class FrontendStaticFiles(StaticFiles):
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers.update(NO_CACHE)
        return response


# Frontend is served by this same app (see the static mounts and SPA
# fallback route below), so requests are same-origin and CORS isn't needed.

app.include_router(login_router)
app.include_router(user_router)
app.include_router(cashier_router)
app.include_router(waiter_router)
app.include_router(kitchen_router)
app.include_router(reports_router)


admin.mount_to(app=app)
platform_admin.mount_to(app=app)


# Mount uploaded media. The folder is git-ignored, so create it on startup
# instead of crashing on a fresh checkout.
os.makedirs(settings.MEDIA_PATH, exist_ok=True)
app.mount("/static", StaticFiles(directory=settings.MEDIA_PATH), name="uploads")

# Serve frontend assets
app.mount("/css", FrontendStaticFiles(directory="frontend/css"), name="css")
app.mount("/js", FrontendStaticFiles(directory="frontend/js"), name="js")
app.mount("/img", FrontendStaticFiles(directory="frontend/img"), name="img")

FRONTEND_DIR = Path("frontend").resolve()
PLATFORM_SEGMENT = settings.PLATFORM_ADMIN_PATH.lstrip("/")


# Serve index.html for all non-API routes (SPA support)
# This must be last so API routes are matched first
@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    """Serve index.html for SPA routing"""
    # Skip API routes
    api_prefixes = {
        "auth",
        "waiter",
        "kitchen",
        "cashier",
        "user",
        "admin",
        "static",
        "reports",
        "img",
    }
    # Admin panellar /admin/ va /<platforma>/ ga o'rnatilgan (Mount): slash'siz yo'l unga tushmaydi
    # va shu route'ga keladi - 404 o'rniga panelga yo'naltiramiz.
    if full_path in ("admin", PLATFORM_SEGMENT):
        return RedirectResponse(f"/{full_path}/")

    if full_path.split("/", 1)[0] in api_prefixes | {PLATFORM_SEGMENT}:
        return JSONResponse({"detail": "Not found"}, status_code=404)

    # Resolve against FRONTEND_DIR and confirm the result is still inside it,
    # so "../.env" or similar can't escape the frontend directory.
    requested_path = (FRONTEND_DIR / full_path).resolve() if full_path else None

    if (
        requested_path is not None
        and requested_path.is_relative_to(FRONTEND_DIR)
        and requested_path.is_file()
    ):
        if full_path.endswith(".css"):
            return FileResponse(requested_path, media_type="text/css", headers=NO_CACHE)
        elif full_path.endswith(".js"):
            return FileResponse(
                requested_path, media_type="application/javascript", headers=NO_CACHE
            )
        elif full_path.endswith(".html"):
            return FileResponse(requested_path, media_type="text/html", headers=NO_CACHE)
        return FileResponse(requested_path, headers=NO_CACHE)

    # Default to index.html for SPA client-side routing
    return FileResponse(FRONTEND_DIR / "index.html", media_type="text/html", headers=NO_CACHE)
