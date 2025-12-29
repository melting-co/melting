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
# Secrets are loaded from GCP Secret Manager at runtime (see core/config.py)
# No need to pass secrets through deploy script
# =============================================================================
echo "Secrets will be loaded from GCP Secret Manager at runtime"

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
echo "      -H 'Authorization: Bearer \$(gcloud secrets versions access latest --secret=SCRAPER_AUTH_TOKEN)'"
echo ""
