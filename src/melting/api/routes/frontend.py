"""
Frontend static file serving for Melting
Serves the built React app from ./frontend/build
"""

import os

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

router = APIRouter()

BUILD_DIR = "./frontend/build"


async def _serve_spa_index():
    """Helper to serve the React app index.html with no-cache headers"""
    response = FileResponse(os.path.join(BUILD_DIR, "index.html"))
    # Prevent caching of the main index.html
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
    """Serve favicon - redirect to SVG logo"""
    svg_path = os.path.join(BUILD_DIR, "melting-logo.svg")
    if os.path.exists(svg_path):
        return FileResponse(svg_path, media_type="image/svg+xml")
    # Return 204 No Content if no favicon exists (suppresses browser errors)
    from fastapi.responses import Response
    return Response(status_code=204)


@router.get("/reset-password")
async def serve_reset_password():
    """Serve the React app for password reset route"""
    return await _serve_spa_index()


@router.get("/forgot-password")
async def serve_forgot_password():
    """Serve the React app for forgot password route"""
    return await _serve_spa_index()


def register_static_file_mounts(app: FastAPI):
    """
    Register static file mounts with the FastAPI app.
    Must be called AFTER all API routes are registered.
    """
    if not os.path.exists(BUILD_DIR):
        return  # Skip if frontend not built yet

    # Mount assets separately for proper caching
    assets_dir = os.path.join(BUILD_DIR, "assets")
    if os.path.exists(assets_dir):
        app.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="assets",
        )

    # Mount the build directory for SPA fallback (html=True serves index.html for unknown routes)
    app.mount(
        "/",
        StaticFiles(directory=BUILD_DIR, html=True),
        name="build",
    )
