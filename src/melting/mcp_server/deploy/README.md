# MCP Server Deployment

This directory contains deployment configuration for the Melting MCP server.

## Architecture

```
Claude Desktop
     │
     ▼ (HTTPS/SSE)
┌─────────────────┐
│  mcp.melting.co │  ◄── Nginx (SSL termination)
│    (GCE VM)     │
├─────────────────┤
│  Docker         │
│  (mcp-server)   │  ◄── MCP Server (port 8080)
└────────┬────────┘
         │
         ▼ (OAuth 2.1)
┌─────────────────┐
│  melting.co     │  ◄── Main API (OAuth endpoints)
│  (Cloud Run)    │
└─────────────────┘
```

## Environment Variables

The MCP server requires these environment variables:

| Variable | Description | Required | Example |
|----------|-------------|----------|---------|
| `ENVIRONMENT` | Deployment environment | Yes | `production` |
| `BASE_URL` | Main API URL for OAuth | Yes | `https://melting.co` |
| `JWT_SECRET` | JWT signing secret (same as main API) | Yes | Loaded from Secret Manager |
| `DB_HOST` | PostgreSQL host | Yes | `10.x.x.x` (Cloud SQL private IP) |
| `DB_PORT` | PostgreSQL port | No | `5432` (default) |
| `DB_NAME` | Database name | Yes | `melting_db` |
| `DB_USER` | Database user | Yes | `melting` |
| `DB_PASSWORD` | Database password | Yes | Loaded from Secret Manager |

### GCP Secret Manager

These secrets should be configured in GCP Secret Manager:
- `JWT_SECRET` - Same secret used by the main API
- `DB_PASSWORD` - PostgreSQL password

The MCP server loads these automatically when `ENVIRONMENT=production`.

## Deployment

### First-time setup

1. Run infrastructure setup (once):
   ```bash
   ./setup-gce.sh
   ```

2. Configure DNS: Point `mcp.melting.co` to the VM's external IP.

3. SSH to VM and set up SSL:
   ```bash
   gcloud compute ssh mcp-server --zone=us-central1-a
   sudo certbot --nginx -d mcp.melting.co
   ```

4. Install nginx config:
   ```bash
   gcloud compute scp nginx.conf mcp-server:/tmp/ --zone=us-central1-a
   gcloud compute ssh mcp-server --zone=us-central1-a --command='
     sudo mv /tmp/nginx.conf /etc/nginx/sites-available/mcp
     sudo ln -sf /etc/nginx/sites-available/mcp /etc/nginx/sites-enabled/
     sudo rm -f /etc/nginx/sites-enabled/default
     sudo nginx -t && sudo systemctl reload nginx
   '
   ```

5. Deploy the application:
   ```bash
   ./deploy.sh
   ```

### Subsequent deployments

Just run:
```bash
./deploy.sh
```

## Testing

Health check:
```bash
curl https://mcp.melting.co/health
```

SSE endpoint (Claude Desktop connects here):
```bash
curl https://mcp.melting.co/sse
```

## Logs

View container logs:
```bash
gcloud compute ssh mcp-server --zone=us-central1-a --command='docker logs -f mcp-server'
```

View nginx logs:
```bash
gcloud compute ssh mcp-server --zone=us-central1-a --command='sudo tail -f /var/log/nginx/mcp_*.log'
```

## Files

| File | Description |
|------|-------------|
| `Dockerfile` | Container image definition |
| `cloudbuild.yaml` | Cloud Build configuration |
| `deploy.sh` | Deployment script |
| `setup-gce.sh` | One-time infrastructure setup |
| `nginx.conf` | Nginx reverse proxy configuration |
