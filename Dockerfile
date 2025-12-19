# Melting Production Dockerfile
# Multi-stage build: Frontend -> Python App

# =============================================================================
# Stage 1: Build Frontend
# =============================================================================
FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend

# Copy package files first for better caching
COPY frontend/package*.json ./

# Install dependencies
RUN npm ci --production=false

# Copy frontend source and build
COPY frontend/ ./
RUN npm run build

# =============================================================================
# Stage 2: Python Runtime (Official Playwright image with all browser deps)
# =============================================================================
FROM mcr.microsoft.com/playwright/python:v1.49.1-noble

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    # Production defaults
    SERVER_HOST=0.0.0.0 \
    SERVER_PORT=8080 \
    RELOAD=false \
    LOG_LEVEL=INFO \
    # Connection pool settings for Cloud Run
    DB_POOL_MIN_SIZE=1 \
    DB_POOL_MAX_SIZE=5 \
    MELTING_THREAD_POOL_SIZE=4 \
    # Playwright browsers are pre-installed in the official image
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# Install additional system dependencies not in Playwright image
# - libpq-dev: PostgreSQL client libraries
# - libxml2/libxslt: Required by lxml (web scraping)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt pyproject.toml ./

# Install Python dependencies
# Note: Playwright browsers are already installed in the base image
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY src/ ./src/
COPY scripts/create_database.sql ./scripts/
COPY scripts/migrations/ ./scripts/migrations/

# Copy built frontend from stage 1
COPY --from=frontend-builder /app/frontend/build ./frontend/build

# Create logs directory
RUN mkdir -p /app/logs

# Create non-root user for security
# Grant access to /ms-playwright where browsers are pre-installed
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app /ms-playwright
USER appuser

# Health check endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8080/health', timeout=5)" || exit 1

# Expose port (Cloud Run uses 8080 by default)
EXPOSE 8080

# Start the application
CMD ["python", "src/melting/api/servers/main.py"]
