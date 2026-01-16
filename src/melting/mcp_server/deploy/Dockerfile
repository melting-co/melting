# =============================================================================
# MCP Server Dockerfile
# =============================================================================
# Runs the Melting MCP server for Claude Desktop integration.
# This is a lightweight server (no browser automation needed).
#
# Build from project root:
#   docker build -f src/melting/mcp_server/deploy/Dockerfile -t mcp-server .
# =============================================================================

FROM python:3.12-slim

# Environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PORT=8080

WORKDIR /app

# =============================================================================
# System Dependencies
# =============================================================================
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Build essentials for Python packages
    build-essential \
    libpq-dev \
    # Cleanup
    && rm -rf /var/lib/apt/lists/*

# =============================================================================
# Application Code & Dependencies
# =============================================================================
# Copy both pyproject.toml and src/ for installation
COPY pyproject.toml .
COPY src/ ./src/

# Install dependencies (not editable - this is production)
RUN pip install --no-cache-dir .

# =============================================================================
# Run as non-root user
# =============================================================================
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app
USER appuser

# =============================================================================
# Expose port and run
# =============================================================================
EXPOSE 8080

# Run MCP server in SSE mode
CMD ["melting-mcp", "--transport", "sse", "--host", "0.0.0.0", "--port", "8080"]
