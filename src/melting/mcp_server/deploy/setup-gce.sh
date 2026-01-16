#!/bin/bash
# =============================================================================
# Create GCE VM for MCP Server
# =============================================================================
# Run this ONCE to set up the infrastructure.
# After this, use deploy.sh to deploy updates.
#
# Prerequisites:
#   - gcloud CLI authenticated
#   - DNS for mcp.melting.co pointing to the VM's external IP
#   - SSL certificate (we use certbot/Let's Encrypt)
# =============================================================================

set -e

PROJECT_ID="melting-479219"
REGION="us-central1"
ZONE="${REGION}-a"
VM_NAME="mcp-server"
MACHINE_TYPE="e2-small"  # 2 vCPU, 2GB RAM (MCP server is lightweight)

echo "=========================================="
echo "Setting up GCE Infrastructure for MCP Server"
echo "=========================================="

# Step 1: Create firewall rule for external HTTPS traffic
echo ""
echo "[1/5] Creating firewall rule for HTTPS..."
gcloud compute firewall-rules create allow-mcp-https \
    --project="${PROJECT_ID}" \
    --network=default \
    --direction=INGRESS \
    --priority=1000 \
    --action=ALLOW \
    --rules=tcp:443,tcp:80 \
    --source-ranges=0.0.0.0/0 \
    --target-tags=mcp-server \
    2>/dev/null || echo "Firewall rule already exists"

# Step 2: Reserve a static external IP
echo ""
echo "[2/5] Reserving static external IP..."
gcloud compute addresses create mcp-server-ip \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    2>/dev/null || echo "IP address already reserved"

EXTERNAL_IP=$(gcloud compute addresses describe mcp-server-ip \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format='get(address)')
echo "External IP: ${EXTERNAL_IP}"

# Step 3: Create GCE VM with external IP
echo ""
echo "[3/5] Creating GCE VM..."
gcloud compute instances create "${VM_NAME}" \
    --project="${PROJECT_ID}" \
    --zone="${ZONE}" \
    --machine-type="${MACHINE_TYPE}" \
    --network-interface=network-tier=PREMIUM,subnet=default,address="${EXTERNAL_IP}" \
    --metadata=enable-osconfig=TRUE \
    --maintenance-policy=MIGRATE \
    --provisioning-model=STANDARD \
    --scopes=https://www.googleapis.com/auth/cloud-platform \
    --tags=mcp-server \
    --create-disk=auto-delete=yes,boot=yes,device-name="${VM_NAME}",image=projects/debian-cloud/global/images/family/debian-12,mode=rw,size=20,type=pd-ssd \
    --shielded-secure-boot \
    --shielded-vtpm \
    --shielded-integrity-monitoring

# Step 4: Wait for VM to be ready
echo ""
echo "[4/5] Waiting for VM to be ready..."
sleep 30

# Step 5: Install Docker and Nginx on VM
echo ""
echo "[5/5] Installing Docker and Nginx on VM..."
gcloud compute ssh "${VM_NAME}" --zone="${ZONE}" --project="${PROJECT_ID}" --command="
    # Install Docker
    sudo apt-get update
    sudo apt-get install -y docker.io nginx certbot python3-certbot-nginx

    # Add current user to docker group
    sudo usermod -aG docker \$USER

    # Enable services
    sudo systemctl enable docker nginx
    sudo systemctl start docker nginx

    # Configure Docker to authenticate with GCR
    gcloud auth configure-docker --quiet

    # Set up weekly Docker cleanup cron (every Sunday at 3am)
    (crontab -l 2>/dev/null; echo '0 3 * * 0 docker image prune -a -f >> /var/log/docker-cleanup.log 2>&1') | crontab -

    echo ''
    echo 'Docker and Nginx installed successfully!'
    docker --version
    nginx -v
"

echo ""
echo "=========================================="
echo "GCE Setup Complete!"
echo "=========================================="
echo ""
echo "VM Name: ${VM_NAME}"
echo "External IP: ${EXTERNAL_IP}"
echo ""
echo "NEXT STEPS:"
echo ""
echo "1. Point DNS for mcp.melting.co to: ${EXTERNAL_IP}"
echo ""
echo "2. SSH to VM and set up SSL certificate:"
echo "   gcloud compute ssh ${VM_NAME} --zone=${ZONE}"
echo "   sudo certbot --nginx -d mcp.melting.co"
echo ""
echo "3. Copy nginx config to the VM:"
echo "   gcloud compute scp nginx.conf ${VM_NAME}:/tmp/ --zone=${ZONE}"
echo "   gcloud compute ssh ${VM_NAME} --zone=${ZONE} --command='sudo mv /tmp/nginx.conf /etc/nginx/sites-available/mcp && sudo ln -sf /etc/nginx/sites-available/mcp /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx'"
echo ""
echo "4. Set up secrets in GCP Secret Manager (if not already):"
echo "   - MCP_JWT_SECRET (same as main API JWT_SECRET)"
echo "   - MCP_DB_PASSWORD"
echo ""
echo "5. Deploy the application:"
echo "   ./deploy.sh"
echo ""
