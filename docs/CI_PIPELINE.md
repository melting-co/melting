# CI Pipeline

GitHub Actions CI runs on all pull requests to `main`.

## Jobs

### 1. Lint (blocking)
- Ruff, Bandit, Semgrep, custom linters
- Mypy and pip-audit run but don't block

### 2. Test (runs after lint passes)
- PostgreSQL service container
- Runs all pytest tests with coverage (shown in logs)
- Uses VCR cassettes for API replay (no secrets needed)

## Branch Protection

PRs to `main` require:
- `lint` and `test` status checks to pass
- Branch to be up to date

Direct pushes to `main` are blocked.

## Environment Variables (CI)

```yaml
ENVIRONMENT: test
DB_HOST: localhost
DB_NAME: melting_test
TOKEN_ENCRYPTION_KEY: <valid-fernet-key>
VCR_RECORD_MODE: once
```

## Updating VCR Cassettes

When external APIs change, re-record locally with real keys:

```bash
VCR_RECORD_MODE=all pytest tests/e2e/test_apollo_integration.py -v
git add tests/e2e/cassettes/
git commit -m "chore: update VCR cassettes"
```

## Skipped Tests

Tests requiring GCS credentials are skipped in CI via `@pytest.mark.skipif`.

## Files

- `.github/workflows/ci.yml` - Workflow definition
- `tests/e2e/cassettes/` - VCR recordings (must be committed)
