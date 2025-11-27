"""
Frontend static file serving for Melting.io
Serves the built React app from ./frontend/build
"""

import os

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

router = APIRouter()

BUILD_DIR = "./frontend/build"


@router.get("/")
async def serve_index():
    """Serve the React app index.html"""
    response = FileResponse(os.path.join(BUILD_DIR, "index.html"))
    # Prevent caching of the main index.html
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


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
