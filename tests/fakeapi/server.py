"""
Fake API Server for Testing - Default Port 4001

Mocks external APIs (Apollo, Scraper) to avoid costs and rate limits.
"""
import os
import socket
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn

from tests.fakeapi.routes import apollo, scraper


def check_port_available(port: int) -> bool:
    """Check if a port is available for binding."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def find_available_port(start_port: int = 4001, max_attempts: int = 10) -> int:
    """Find an available port starting from start_port."""
    for offset in range(max_attempts):
        port = start_port + offset
        if check_port_available(port):
            return port
    raise RuntimeError(f"No available port found in range {start_port}-{start_port + max_attempts}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"Fake API server starting on port {app.state.port}...")
    yield
    print("Fake API server shutting down...")


app = FastAPI(
    title="Melting Fake API Server",
    description="Mock external APIs for testing",
    version="1.0.0",
    lifespan=lifespan,
)

# Mount routes
app.include_router(apollo.router, prefix="/apollo", tags=["Apollo"])
app.include_router(scraper.router, prefix="/scraper", tags=["Scraper"])


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "fake-api", "port": app.state.port}


if __name__ == "__main__":
    requested_port = int(os.getenv("FAKEAPI_PORT", "4001"))

    # Check if requested port is available
    if not check_port_available(requested_port):
        print(f"Port {requested_port} is in use.", file=sys.stderr)

        # Try to find an alternative
        if os.getenv("FAKEAPI_PORT"):
            # User explicitly requested this port, fail
            print("Set FAKEAPI_PORT to a different value or free the port.", file=sys.stderr)
            sys.exit(1)
        else:
            # Try to find an available port
            try:
                requested_port = find_available_port(requested_port + 1)
                print(f"Using alternative port {requested_port}", file=sys.stderr)
            except RuntimeError as e:
                print(str(e), file=sys.stderr)
                sys.exit(1)

    app.state.port = requested_port
    uvicorn.run(app, host="0.0.0.0", port=requested_port, log_level="warning")
