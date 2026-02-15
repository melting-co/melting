"""
Frontend static file serving for Melting V2

Serves the built React app from ./frontend/build
"""

import os

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

router = APIRouter()

BUILD_DIR = "./frontend/build"


async def _serve_spa_index():
    """Serve React app index.html with no-cache headers."""
    response = FileResponse(os.path.join(BUILD_DIR, "index.html"))
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@router.get("/")
async def serve_index():
    """Serve the React app index.html"""
    return await _serve_spa_index()


@router.get("/favicon.ico")
async def serve_favicon():
    """Serve favicon - redirect to SVG logo if available."""
    svg_path = os.path.join(BUILD_DIR, "melting-logo.svg")
    if os.path.exists(svg_path):  # noqa: ASYNC240
        return FileResponse(svg_path, media_type="image/svg+xml")
    return Response(status_code=204)


@router.get("/reset-password")
async def serve_reset_password():
    """Serve React app for password reset route."""
    return await _serve_spa_index()


@router.get("/forgot-password")
async def serve_forgot_password():
    """Serve React app for forgot password route."""
    return await _serve_spa_index()


# ============================================
# SPA ROUTES - All frontend routes that need
# to serve index.html for client-side routing
# ============================================


@router.get("/login")
async def serve_login():
    """Serve React app for login route."""
    return await _serve_spa_index()


@router.get("/apply")
async def serve_apply():
    """Serve React app for apply route."""
    return await _serve_spa_index()


@router.get("/onboarding")
async def serve_onboarding():
    """Serve React app for onboarding route."""
    return await _serve_spa_index()


@router.get("/pipeline")
async def serve_pipeline():
    """Serve React app for pipeline route."""
    return await _serve_spa_index()


@router.get("/settings")
async def serve_settings():
    """Serve React app for settings route."""
    return await _serve_spa_index()


@router.get("/admin")
async def serve_admin():
    """Serve React app for admin route."""
    return await _serve_spa_index()


@router.get("/companies/{company_id}")
async def serve_company(company_id: str):
    """Serve React app for company detail route."""
    return await _serve_spa_index()


@router.get("/jobs/{job_id}")
async def serve_job(job_id: str):
    """Serve React app for job detail route."""
    return await _serve_spa_index()


@router.get("/contacts/{contact_id}")
async def serve_contact(contact_id: str):
    """Serve React app for contact detail route."""
    return await _serve_spa_index()


# ============================================
# CATCH-ALL ROUTE - Must be LAST in router
# ============================================


@router.get("/{path:path}")
async def serve_spa_catchall(path: str):
    """
    Catch-all for SPA client-side routing and static file serving.

    Handles any frontend path not explicitly defined above.
    This is safe because API routes (/api/*) are registered BEFORE this router.
    """
    # Serve static files from /assets/
    if path.startswith("assets/"):
        file_path = os.path.join(BUILD_DIR, path)
        if os.path.exists(file_path) and os.path.isfile(file_path):  # noqa: ASYNC240
            return FileResponse(file_path)
        return Response(status_code=404)

    # Serve other static files from build root (e.g., melting-logo.svg)
    if "." in path.split("/")[-1]:
        file_path = os.path.join(BUILD_DIR, path)
        if os.path.exists(file_path) and os.path.isfile(file_path):  # noqa: ASYNC240
            return FileResponse(file_path)
        return Response(status_code=404)

    # For all other paths, serve the SPA index.html
    return await _serve_spa_index()


def register_static_file_mounts(app: FastAPI):
    """
    Register static file mounts with the FastAPI app.
    Must be called AFTER all API routes are registered.

    NOTE: We only mount /assets, NOT the root "/".
    The root mount was intercepting SPA routes like /companies/{id}
    and returning 404 because StaticFiles looks for literal files.
    Explicit routes in this file handle all SPA paths.
    """
    if not os.path.exists(BUILD_DIR):
        return

    assets_dir = os.path.join(BUILD_DIR, "assets")
    if os.path.exists(assets_dir):
        app.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="assets",
        )
