# =============================================================================
# Scraper Service Dockerfile
# =============================================================================
# Runs Playwright/Chromium natively on GCE VM.
# This image is NOT for Cloud Run (gVisor doesn't support Chromium).
# =============================================================================

FROM python:3.12-slim

# Environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8080 \
    PLAYWRIGHT_BROWSERS_PATH=/app/.playwright

WORKDIR /app

# =============================================================================
# System Dependencies for Playwright/Chromium
# =============================================================================
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Playwright Chromium dependencies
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
    # Fonts (for proper rendering)
    fonts-liberation \
    # Cleanup
    && rm -rf /var/lib/apt/lists/*

# =============================================================================
# Python Dependencies
# =============================================================================
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers (Chromium only)
RUN playwright install chromium

# =============================================================================
# Application Code
# =============================================================================
COPY . .

# =============================================================================
# Run as non-root user
# =============================================================================
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app /app/.playwright
USER appuser

# =============================================================================
# Expose port and run
# =============================================================================
EXPOSE 8080

CMD ["uvicorn", "api.servers.main:app", "--host", "0.0.0.0", "--port", "8080"]
