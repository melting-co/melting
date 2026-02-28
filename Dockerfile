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
# Stage 2: Python Runtime
# =============================================================================
FROM python:3.12-slim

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
    # Playwright browser path (shared between root install and appuser runtime)
    PLAYWRIGHT_BROWSERS_PATH=/app/.playwright

WORKDIR /app

# Install system dependencies
# - postgresql-client: psql and pg_isready for migrations
# - libpq-dev: PostgreSQL client libraries
# - libxml2/libxslt: Required by lxml (web scraping)
# - Playwright dependencies for headless browser
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    # Build tools (required by pycairo which is a transitive dep of xhtml2pdf)
    gcc \
    # Playwright dependencies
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
    libcairo2-dev \
    pkg-config \
    # Cleanup
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt pyproject.toml ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers (Chromium only for smaller image)
RUN playwright install chromium --with-deps

# Copy application source
COPY src/ ./src/
COPY scripts/create_database.sql ./scripts/
COPY scripts/migrations/ ./scripts/migrations/
COPY scripts/run_migrations.py ./scripts/

# Copy built frontend from stage 1
COPY --from=frontend-builder /app/frontend/build ./frontend/build

# Create logs directory
RUN mkdir -p /app/logs

# Copy entrypoint script for automatic migrations
COPY docker-entrypoint.sh /app/
RUN chmod +x /app/docker-entrypoint.sh

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app /app/.playwright
USER appuser

# Set entrypoint to run migrations before starting app
ENTRYPOINT ["/app/docker-entrypoint.sh"]

# Health check endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8080/health', timeout=5)" || exit 1

# Expose port (Cloud Run uses 8080 by default)
EXPOSE 8080

# Start the application
CMD ["python", "src/melting/api/servers/main.py"]
