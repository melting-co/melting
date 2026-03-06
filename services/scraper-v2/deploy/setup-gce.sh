#!/bin/bash
# =============================================================================
# Create GCE VM for Scraper Service v2
# =============================================================================
# Run this ONCE to set up the infrastructure.
# After this, use deploy.sh to deploy updates.
#
# The VM is shared between v1 and v2 - this script only needs to run once ever.
# =============================================================================

set -e

PROJECT_ID="melting-479219"
REGION="us-central1"
ZONE="${REGION}-a"
VM_NAME="scraper-service"
MACHINE_TYPE="e2-standard-4"  # 4 vCPU, 16GB RAM (supports 4 concurrent browsers)

echo "=========================================="
echo "Setting up GCE Infrastructure for Scraper v2"
echo "=========================================="

# Step 1: Create firewall rule for internal traffic
echo ""
echo "[1/4] Creating firewall rule..."
gcloud compute firewall-rules create allow-scraper-internal \
    --project="${PROJECT_ID}" \
    --network=default \
    --direction=INGRESS \
    --priority=1000 \
    --action=ALLOW \
    --rules=tcp:8080 \
    --source-ranges=10.0.0.0/8 \
    --target-tags=scraper-service \
    2>/dev/null || echo "Firewall rule already exists"

# Step 2: Create GCE VM
echo ""
echo "[2/4] Creating GCE VM..."
gcloud compute instances create "${VM_NAME}" \
    --project="${PROJECT_ID}" \
    --zone="${ZONE}" \
    --machine-type="${MACHINE_TYPE}" \
    --network-interface=network-tier=PREMIUM,subnet=default \
    --metadata=enable-osconfig=TRUE \
    --maintenance-policy=MIGRATE \
    --provisioning-model=STANDARD \
    --scopes=https://www.googleapis.com/auth/cloud-platform \
    --tags=scraper-service \
    --create-disk=auto-delete=yes,boot=yes,device-name="${VM_NAME}",image=projects/debian-cloud/global/images/family/debian-12,mode=rw,size=20,type=pd-ssd \
    --shielded-secure-boot \
    --shielded-vtpm \
    --shielded-integrity-monitoring

# Step 3: Wait for VM to be ready
echo ""
echo "[3/4] Waiting for VM to be ready..."
sleep 30

# Step 4: Install Docker on VM
echo ""
echo "[4/4] Installing Docker on VM..."
gcloud compute ssh "${VM_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" --command="
    # Install Docker
    sudo apt-get update
    sudo apt-get install -y docker.io

    # Add current user to docker group
    sudo usermod -aG docker \$USER

    # Enable Docker service
    sudo systemctl enable docker
    sudo systemctl start docker

    # Configure Docker to authenticate with GCR
    gcloud auth configure-docker --quiet

    # Set up weekly Docker cleanup cron (every Sunday at 3am)
    (crontab -l 2>/dev/null; echo '0 3 * * 0 docker image prune -a -f >> /var/log/docker-cleanup.log 2>&1') | crontab -

    echo ''
    echo 'Docker installed successfully!'
    docker --version
    echo ''
    echo 'Weekly Docker cleanup cron installed:'
    crontab -l | grep docker
"

# Get VM IP
INTERNAL_IP=$(gcloud compute instances describe "${VM_NAME}" \
    --zone="${ZONE}" \
    --project="${PROJECT_ID}" \
    --format='get(networkInterfaces[0].networkIP)')

echo ""
echo "=========================================="
echo "GCE Setup Complete!"
echo "=========================================="
echo ""
echo "VM Name: ${VM_NAME}"
echo "Internal IP: ${INTERNAL_IP}"
echo ""
echo "IMPORTANT: Secrets are loaded from GCP Secret Manager in production."
echo "Required secrets (create in Secret Manager if not exists):"
echo "  - SCRAPER_AUTH_TOKEN"
echo "  - SCRAPER_WEBHOOK_SECRET"
echo "  - OPENAI_API_KEY"
echo ""
echo "Deploy with:"
echo "  cd services/scraper-v2 && ./deploy/deploy.sh"
echo ""
