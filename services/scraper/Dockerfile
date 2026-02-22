# =============================================================================
# Scraper Service Dockerfile
# =============================================================================
# Runs Patchright/Chrome natively on GCE VM with Xvfb for headed stealth mode.
# This image is NOT for Cloud Run (gVisor doesn't support Chrome).
# =============================================================================

FROM python:3.12-slim

# Environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PLAYWRIGHT_BROWSERS_PATH=/app/.browsers \
    PORT=8080

WORKDIR /app

# =============================================================================
# System Dependencies for Chrome + Xvfb (headed stealth mode)
# =============================================================================
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Chrome dependencies
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    # Additional deps for headed mode
    libgtk-3-0 \
    libx11-xcb1 \
    # Virtual display for headed mode in Docker
    xvfb \
    xauth \
    # Fonts (for proper rendering)
    fonts-liberation \
    # Cleanup
    && rm -rf /var/lib/apt/lists/*

# =============================================================================
# Python Dependencies
# =============================================================================
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Chrome (not Chromium — real Chrome avoids automation detection)
RUN patchright install chrome

# =============================================================================
# Application Code
# =============================================================================
COPY . .

# =============================================================================
# Run as non-root user
# =============================================================================
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app
USER appuser

# =============================================================================
# Expose port and run with Xvfb (virtual display for headed Chrome)
# =============================================================================
EXPOSE 8080

CMD ["xvfb-run", "--auto-servernum", "--server-args=-screen 0 1536x864x24", \
     "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
