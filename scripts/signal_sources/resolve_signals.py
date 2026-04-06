#!/usr/bin/env python3
"""
Resolve pending signals by matching to existing companies or creating new ones via Apollo.

Resolution flow per signal:
1. Search local DB by domain → use existing company
2. Search local DB by name → use existing company
3. If domain exists → company_manager.create(domain) for Apollo enrichment
4. If no domain → apollo_client.search_organizations(name) to find domain, then create
5. If still not found → add to unresolved list

Connects to prod DB via Cloud SQL proxy.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from dotenv import load_dotenv
load_dotenv()

# Prod Cloud SQL config
CLOUD_SQL_INSTANCE = "melting-479219:us-central1:melting-db"
CLOUD_SQL_PROXY_PORT = 5433
PROD_DB_NAME = "melting_db_v2"
PROD_DB_USER = "postgres"

OUTPUT_DIR = Path(__file__).parent.parent.parent / "output"


def _is_port_open(port: int) -> bool:
    """Check if a port is listening."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("localhost", port)) == 0


def start_cloud_sql_proxy() -> subprocess.Popen | None:
    """Start Cloud SQL proxy. Returns process or None if already running."""
    if _is_port_open(CLOUD_SQL_PROXY_PORT):
        print(f"Cloud SQL proxy already running on port {CLOUD_SQL_PROXY_PORT}")
        return None

    print(f"Starting Cloud SQL proxy on port {CLOUD_SQL_PROXY_PORT}...")
    proc = subprocess.Popen(
        [
            "cloud-sql-proxy",
            CLOUD_SQL_INSTANCE,
            f"--port={CLOUD_SQL_PROXY_PORT}",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    for _ in range(10):
        time.sleep(0.5)
        if proc.poll() is not None:
            stderr = proc.stderr.read().decode()
            raise RuntimeError(f"Cloud SQL proxy exited unexpectedly: {stderr}")
        if _is_port_open(CLOUD_SQL_PROXY_PORT):
            print("Cloud SQL proxy ready")
            return proc

    proc.kill()
    raise RuntimeError("Cloud SQL proxy failed to start")


def configure_prod_db():
    """Override env vars to point at prod DB via Cloud SQL proxy."""
    result = subprocess.run(
        [
            "gcloud", "secrets", "versions", "access", "latest",
            "--secret=DB_PASSWORD", "--project=melting-479219",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Failed to get DB_PASSWORD: {result.stderr}")

    os.environ["DB_HOST"] = "localhost"
    os.environ["DB_PORT"] = str(CLOUD_SQL_PROXY_PORT)
    os.environ["DB_NAME"] = PROD_DB_NAME
    os.environ["DB_USER"] = PROD_DB_USER
    os.environ["DB_PASSWORD"] = result.stdout.strip()


from melting.connectors.apollo_client import apollo_client
from melting.core.company_manager import company_manager
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.pending_signals_dao import pending_signals_dao
from melting.core.exceptions import ValidationException
from melting.core.signals_manager import signals_manager
from melting.infra.pool_manager import ThreadAwarePoolManager


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Resolve pending signals with Apollo enrichment")
    parser.add_argument("--source", help="Filter pending signals by source")
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen without resolving")
    parser.add_argument("--batch-size", type=int, default=500, help="Max pending signals to fetch (default: 500)")
    parser.add_argument("--user-id", help="User ID for Apollo tracking (falls back to MCP_USER_ID env var)")
    return parser.parse_args()


async def _try_create_company(domain: str, user_id: str):
    """Try to create a company via Apollo. Returns Company or None if Apollo can't find it."""
    try:
        return await company_manager.create(domain, user_id)
    except ValidationException:
        # Apollo can't find/enrich this domain — expected for some companies
        return None


async def resolve_signal(signal: dict, user_id: str, dry_run: bool) -> dict:
    """Resolve a single signal. Returns a result dict."""
    company_name = signal["company_name"]
    company_domain = signal["company_domain"]  # nullable
    signal_id = signal["id"]

    # 1. Search local DB by domain
    if company_domain:
        company = await companies_dao.get_by_domain(company_domain)
        if company:
            if dry_run:
                return {"status": "would_resolve", "method": "search", "company": company.name, "signal_id": signal_id}
            await signals_manager.resolve_pending_signal(
                pending_signal_id=signal_id, company_id=company.id, resolution_method="search"
            )
            return {"status": "resolved", "method": "search", "company": company.name}

    # 2. Search local DB by name
    company = await companies_dao.get_by_name(company_name)
    if company:
        if dry_run:
            return {"status": "would_resolve", "method": "search", "company": company.name, "signal_id": signal_id}
        await signals_manager.resolve_pending_signal(
            pending_signal_id=signal_id, company_id=company.id, resolution_method="search"
        )
        return {"status": "resolved", "method": "search", "company": company.name}

    # 3. If domain exists, create via company_manager (Apollo enrichment)
    domain_to_try = company_domain
    if not domain_to_try:
        # 4. No domain — search Apollo for domain (free endpoint)
        if dry_run:
            return {"status": "would_search_apollo", "name": company_name, "signal_id": signal_id}
        orgs = await apollo_client.search_organizations(company_name, limit=1)
        if orgs and orgs[0]["domain"]:
            domain_to_try = orgs[0]["domain"]

    if domain_to_try:
        if dry_run:
            return {"status": "would_create", "method": "apollo", "domain": domain_to_try, "signal_id": signal_id}
        company = await _try_create_company(domain_to_try, user_id)
        if company:
            await signals_manager.resolve_pending_signal(
                pending_signal_id=signal_id, company_id=company.id, resolution_method="apollo"
            )
            return {"status": "created", "method": "apollo", "company": company.name}

    # 5. Unresolved — no domain found or Apollo enrichment failed
    return {
        "status": "unresolved",
        "signal_id": signal_id,
        "company_name": company_name,
        "company_domain": company_domain,
        "source": signal["source"],
        "data": signal["data"],
    }


async def main():
    args = parse_args()
    user_id = args.user_id or os.environ.get("MCP_USER_ID")
    if not user_id and not args.dry_run:
        print("Error: --user-id or MCP_USER_ID env var required")
        sys.exit(1)

    # Configure prod DB connection
    configure_prod_db()
    proxy_proc = start_cloud_sql_proxy()

    try:
        pending = await pending_signals_dao.get_pending(
            source=args.source, unresolved_only=True, limit=args.batch_size
        )
        print(f"Found {len(pending)} pending signals" + (f" (source: {args.source})" if args.source else ""))

        if not pending:
            print("Nothing to resolve.")
            return

        if args.dry_run:
            print("\n--- DRY RUN ---\n")

        resolved = 0
        created = 0
        failed = 0
        unresolved_list = []

        for i, signal in enumerate(pending, 1):
            try:
                result = await resolve_signal(signal, user_id or "", args.dry_run)

                if args.dry_run:
                    status = result["status"]
                    name = signal["company_name"]
                    if status == "would_resolve":
                        print(f"  [{i}] {name} -> existing company: {result['company']}")
                    elif status == "would_create":
                        print(f"  [{i}] {name} -> would create via Apollo (domain: {result['domain']})")
                    elif status == "would_search_apollo":
                        print(f"  [{i}] {name} -> would search Apollo for domain")
                    continue

                if result["status"] == "resolved":
                    resolved += 1
                elif result["status"] == "created":
                    resolved += 1
                    created += 1
                elif result["status"] == "unresolved":
                    unresolved_list.append(result)

                if i % 25 == 0:
                    print(f"  [{i}/{len(pending)}] resolved={resolved} created={created} unresolved={len(unresolved_list)}")

            except Exception as e:
                failed += 1
                if failed <= 5:
                    print(f"  [{i}] Error resolving '{signal['company_name']}': {e}")

        if args.dry_run:
            print(f"\nDry run complete. {len(pending)} signals would be processed.")
            return

        # Write unresolved signals to output file
        if unresolved_list:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            output_path = OUTPUT_DIR / "unresolved_signals.json"
            with open(output_path, "w") as f:
                json.dump(unresolved_list, f, indent=2, default=str)
            print(f"\nWrote {len(unresolved_list)} unresolved signals to {output_path}")

        await ThreadAwarePoolManager.close_all_pools()

        print(f"\nComplete!")
        print(f"  Resolved: {resolved}")
        print(f"  New companies created (Apollo): {created}")
        print(f"  Unresolved: {len(unresolved_list)}")
        print(f"  Failed: {failed}")

    finally:
        if proxy_proc:
            proxy_proc.terminate()
            proxy_proc.wait(timeout=5)
            print("Cloud SQL proxy stopped")


if __name__ == "__main__":
    asyncio.run(main())
