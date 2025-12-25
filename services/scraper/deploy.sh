#!/bin/bash
# =============================================================================
# Deploy Scraper Service to GCE
# =============================================================================
# Usage: ./deploy.sh
#
# Prerequisites:
#   - gcloud CLI authenticated
#   - Docker installed locally (for building)
#   - GCE VM 'scraper-service' exists with Docker installed
# =============================================================================

set -e  # Exit on error

# Configuration
PROJECT_ID="melting-479219"
REGION="us-central1"
ZONE="${REGION}-a"
VM_NAME="scraper-service"
IMAGE_NAME="gcr.io/${PROJECT_ID}/scraper-service"

echo "=========================================="
echo "Deploying Scraper Service"
echo "=========================================="

# =============================================================================
# Auto-load secrets from .env and running container
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${SCRIPT_DIR}/../../.env"

# Source .env file if it exists
if [ -f "$ENV_FILE" ]; then
    echo "Loading secrets from .env..."
    set -a  # Auto-export variables
    source "$ENV_FILE"
    set +a
fi

# Function to get secret from running container
get_container_secret() {
    local secret_name=$1
    gcloud compute ssh "${VM_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" \
        --command="docker inspect scraper --format='{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | grep '^${secret_name}=' | cut -d= -f2" \
        2>/dev/null || echo ""
}

# Check if SCRAPER_AUTH_TOKEN is set locally, otherwise use default
if [ -z "$SCRAPER_AUTH_TOKEN" ]; then
    echo "Warning: SCRAPER_AUTH_TOKEN not set locally, using 'dev-token'"
    DEPLOY_TOKEN="dev-token"
else
    DEPLOY_TOKEN="$SCRAPER_AUTH_TOKEN"
fi

# Check if OPENAI_API_KEY is set (from .env or environment)
if [ -z "$OPENAI_API_KEY" ]; then
    echo "ERROR: OPENAI_API_KEY not set in .env or environment."
    exit 1
fi
DEPLOY_OPENAI_KEY="$OPENAI_API_KEY"
echo "OPENAI_API_KEY: loaded"

# Check if WEBHOOK_SECRET is set, otherwise pull from running container
if [ -z "$WEBHOOK_SECRET" ]; then
    echo "WEBHOOK_SECRET not set locally, pulling from running container..."
    WEBHOOK_SECRET=$(get_container_secret "WEBHOOK_SECRET")
    if [ -z "$WEBHOOK_SECRET" ]; then
        echo "ERROR: WEBHOOK_SECRET not found in container. Generate one:"
        echo "  export WEBHOOK_SECRET=\$(openssl rand -hex 32)"
        exit 1
    fi
    echo "WEBHOOK_SECRET: loaded from container"
else
    echo "WEBHOOK_SECRET: loaded from environment"
fi
DEPLOY_WEBHOOK_SECRET="$WEBHOOK_SECRET"

# Step 1: Build and push image via Cloud Build
echo ""
echo "[1/3] Building image with Cloud Build..."
gcloud builds submit --tag "${IMAGE_NAME}" --project="${PROJECT_ID}" .

# Step 2: SSH to VM and pull/restart container
echo ""
echo "[2/3] Deploying to GCE VM..."

gcloud compute ssh "${VM_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" --command="
    echo 'Pulling latest image...'
    docker pull ${IMAGE_NAME}

    echo 'Stopping existing container (if any)...'
    docker stop scraper 2>/dev/null || true
    docker rm scraper 2>/dev/null || true

    echo 'Starting new container...'
    docker run -d \
        --name scraper \
        --restart=always \
        -p 8080:8080 \
        -v /app/data:/app/data \
        -e ENVIRONMENT=production \
        -e SCRAPER_AUTH_TOKEN=${DEPLOY_TOKEN} \
        -e OPENAI_API_KEY=${DEPLOY_OPENAI_KEY} \
        -e WEBHOOK_SECRET=${DEPLOY_WEBHOOK_SECRET} \
        -e JOB_QUEUE_DB_PATH=/app/data/jobs.db \
        ${IMAGE_NAME}

    echo 'Container started!'
    docker ps | grep scraper

    echo 'Cleaning up old images...'
    docker image prune -a -f
    echo 'Disk usage after cleanup:'
    df -h /
"

# Step 3: Get VM IP and test health
echo ""
echo "[3/3] Testing deployment..."
INTERNAL_IP=$(gcloud compute instances describe "${VM_NAME}" \
    --zone="${ZONE}" \
    --project="${PROJECT_ID}" \
    --format='get(networkInterfaces[0].networkIP)')

echo ""
echo "=========================================="
echo "Deployment complete!"
echo "=========================================="
echo ""
echo "Internal IP: ${INTERNAL_IP}"
echo ""
echo "Test commands:"
echo "  Health check:"
echo "    curl http://${INTERNAL_IP}:8080/health"
echo ""
echo "  Browser test (from another GCE VM or Cloud Run):"
echo "    curl -X POST http://${INTERNAL_IP}:8080/test-browser \\"
echo "      -H 'Authorization: Bearer ${DEPLOY_TOKEN}'"
echo ""
