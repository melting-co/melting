# Managing GCP Services

Quick reference for managing the two Melting services in GCP.

---

## Services Overview

| Service | Type | Purpose | Console Link |
|---------|------|---------|--------------|
| **melting** | Cloud Run | Main app (API + Frontend) | [Cloud Run Console](https://console.cloud.google.com/run?project=melting-479219) |
| **scraper-service** | GCE VM | Browser automation | [Compute Engine Console](https://console.cloud.google.com/compute/instances?project=melting-479219) |

---

## 1. Main Application (Cloud Run)

### Check Status

**Console:** [Cloud Run Services](https://console.cloud.google.com/run?project=melting-479219)

**CLI:**
```bash
gcloud run services describe melting --region=us-central1 --format="table(status.url,status.conditions[0].status)"
```

### View Logs

**Console:** [Cloud Run Logs](https://console.cloud.google.com/run/detail/us-central1/melting/logs?project=melting-479219)

**CLI:**
```bash
# Recent logs
gcloud run services logs read melting --region=us-central1 --limit=50

# Tail logs (live)
gcloud beta run services logs tail melting --region=us-central1
```

### Deploy

Automatic deployment happens on push to `main` via GitHub Actions.

**Manual deploy:**
```bash
gcloud builds submit --config=cloudbuild.yaml --project=melting-479219
```

### Restart

```bash
# Force new revision (restarts all instances)
gcloud run services update melting --region=us-central1 --no-traffic
gcloud run services update-traffic melting --region=us-central1 --to-latest
```

---

## 2. Scraper Service (GCE VM)

### Check Status

**Console:** [Compute Engine Instances](https://console.cloud.google.com/compute/instances?project=melting-479219)

**CLI:**
```bash
# VM status
gcloud compute instances describe scraper-service --zone=us-central1-a --format="table(status,networkInterfaces[0].networkIP)"

# Container health
gcloud compute ssh scraper-service --zone=us-central1-a --command="curl -s localhost:8080/health"

# Browser concurrency status
gcloud compute ssh scraper-service --zone=us-central1-a --command="curl -s localhost:8080/health/status"
```

### View Logs

**CLI:**
```bash
# Recent logs
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker logs scraper --tail 100"

# Tail logs (live)
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker logs scraper -f"
```

### Deploy

```bash
cd services/scraper && ./deploy.sh
```

### Restart Container

```bash
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker restart scraper"
```

### SSH to VM

```bash
gcloud compute ssh scraper-service --zone=us-central1-a
```

Once inside:
```bash
docker ps                    # Check container status
docker logs scraper          # View logs
docker restart scraper       # Restart
curl localhost:8080/health   # Test health
```

### Start/Stop VM

```bash
# Stop VM (saves cost when not needed)
gcloud compute instances stop scraper-service --zone=us-central1-a

# Start VM
gcloud compute instances start scraper-service --zone=us-central1-a
```

---

## 3. Quick Health Check (Both Services)

```bash
# Cloud Run
curl -s https://melting.live/health | jq .

# Scraper (from VM)
gcloud compute ssh scraper-service --zone=us-central1-a --command="curl -s localhost:8080/health/status"
```

---

## 4. Troubleshooting

### Cloud Run Not Responding

1. Check service status in [Console](https://console.cloud.google.com/run?project=melting-479219)
2. Check logs for errors:
   ```bash
   gcloud run services logs read melting --region=us-central1 --limit=50
   ```
3. Check if database is accessible (Cloud SQL)

### Scraper Service Not Responding

1. Check if VM is running:
   ```bash
   gcloud compute instances describe scraper-service --zone=us-central1-a --format="value(status)"
   ```

2. Check if container is running:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a --command="docker ps"
   ```

3. Check container logs:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a --command="docker logs scraper --tail 50"
   ```

4. Restart container:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a --command="docker restart scraper"
   ```

### Browser Timeouts on Scraper

Check concurrency - if `queued` is high, requests are waiting:
```bash
gcloud compute ssh scraper-service --zone=us-central1-a --command="curl -s localhost:8080/health/status"
```

If consistently queued, consider increasing `MAX_CONCURRENT_BROWSERS` in `services/scraper/scrapers/infrastructure/browser_pool.py` (requires more VM memory).

---

## 5. Cost Management

| Service | Approx. Monthly Cost |
|---------|---------------------|
| Cloud Run (0-3 instances, scales to zero) | ~$15-25 |
| GCE VM (e2-medium, SPOT) | ~$5 |
| Cloud SQL (db-f1-micro) | ~$9 |
| VPC Connector | ~$7-10 |
| Artifact Registry | ~$2 |
| **Total** | **~$45-55** |

**Cost optimizations applied:**
- Cloud Run min-instances=0 (scales to zero when idle)
- Cloud Run max-instances=3 (sufficient for ~100 users)
- Scraper VM uses SPOT provisioning (~60% cheaper, but can be preempted)
- Artifact Registry cleanup policy keeps only 10 newest images

**Note on SPOT VMs:**
The scraper VM uses SPOT provisioning which means GCP can preempt it with 30s notice. If the VM is terminated, restart it:
```bash
gcloud compute instances start scraper-service --zone=us-central1-a
```
