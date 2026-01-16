#!/bin/bash
# =============================================================================
# Deploy MCP Server to GCE
# =============================================================================
# Usage: ./deploy.sh
#
# Prerequisites:
#   - gcloud CLI authenticated
#   - GCE VM 'mcp-server' exists with Docker installed (run setup-gce.sh first)
#   - Nginx configured with SSL certificate
# =============================================================================

set -e  # Exit on error

# Configuration
PROJECT_ID="melting-479219"
REGION="us-central1"
ZONE="${REGION}-a"
VM_NAME="mcp-server"
IMAGE_NAME="gcr.io/${PROJECT_ID}/mcp-server"

# Navigate to project root (from deploy/ directory)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../../.." && pwd)"

echo "=========================================="
echo "Deploying MCP Server"
echo "=========================================="
echo "Project root: ${PROJECT_ROOT}"

# =============================================================================
# Secrets are loaded from GCP Secret Manager at runtime
# No need to pass secrets through deploy script
# =============================================================================
echo "Secrets will be loaded from GCP Secret Manager at runtime"

# Step 1: Build and push image via Cloud Build
echo ""
echo "[1/3] Building image with Cloud Build..."
cd "${PROJECT_ROOT}"
gcloud builds submit \
    --config=src/melting/mcp_server/deploy/cloudbuild.yaml \
    --project="${PROJECT_ID}" \
    .

# Step 2: SSH to VM and pull/restart container
echo ""
echo "[2/3] Deploying to GCE VM..."

gcloud compute ssh "${VM_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" --command="
    echo 'Pulling latest image...'
    docker pull ${IMAGE_NAME}

    echo 'Fetching secrets from Secret Manager...'
    JWT_SECRET_KEY=\$(gcloud secrets versions access latest --secret=JWT_SECRET_KEY --project=${PROJECT_ID})
    DB_HOST=\$(gcloud secrets versions access latest --secret=DB_HOST --project=${PROJECT_ID})
    DB_NAME=\$(gcloud secrets versions access latest --secret=DB_NAME --project=${PROJECT_ID})
    DB_USER=\$(gcloud secrets versions access latest --secret=DB_USER --project=${PROJECT_ID})
    DB_PASSWORD=\$(gcloud secrets versions access latest --secret=DB_PASSWORD --project=${PROJECT_ID})
    DB_PORT=\$(gcloud secrets versions access latest --secret=DB_PORT --project=${PROJECT_ID})

    echo 'Stopping existing container (if any)...'
    docker stop mcp-server 2>/dev/null || true
    docker rm mcp-server 2>/dev/null || true

    echo 'Starting new container...'
    docker run -d \
        --name mcp-server \
        --restart=always \
        -p 127.0.0.1:8080:8080 \
        -e ENVIRONMENT=production \
        -e BASE_URL=https://melting.live \
        -e MCP_BASE_URL=https://mcp.melting.live \
        -e JWT_SECRET_KEY=\"\${JWT_SECRET_KEY}\" \
        -e DB_HOST=\"\${DB_HOST}\" \
        -e DB_NAME=\"\${DB_NAME}\" \
        -e DB_USER=\"\${DB_USER}\" \
        -e DB_PASSWORD=\"\${DB_PASSWORD}\" \
        -e DB_PORT=\"\${DB_PORT}\" \
        ${IMAGE_NAME}

    echo 'Container started!'
    docker ps | grep mcp-server

    echo 'Cleaning up old images...'
    docker image prune -a -f
    echo 'Disk usage after cleanup:'
    df -h /
"

# Step 3: Test health
echo ""
echo "[3/3] Testing deployment..."

# Get external IP
EXTERNAL_IP=$(gcloud compute addresses describe mcp-server-ip \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format='get(address)')

echo ""
echo "=========================================="
echo "Deployment complete!"
echo "=========================================="
echo ""
echo "External IP: ${EXTERNAL_IP}"
echo "MCP URL: https://mcp.melting.live/sse"
echo ""
echo "Test commands:"
echo "  Health check (from VM):"
echo "    gcloud compute ssh ${VM_NAME} --zone=${ZONE} --command='curl http://localhost:8080/health'"
echo ""
echo "  External test:"
echo "    curl https://mcp.melting.live/health"
echo ""
