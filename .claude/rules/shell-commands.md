Always check current directory then activate venv from the project root before running anything:

```bash
pwd 
source venv/bin/activate                # NOT .venv — it's venv/
```

## Running tests

Always use the test script — never run pytest directly.

```bash
./tests/run_tests.sh                                        # all tests
./tests/run_tests.sh --fast                                 # unit tests only (no DB, fastest)
./tests/run_tests.sh --integration                          # integration tests only
./tests/run_tests.sh --test test_companies_dao              # one test file
./tests/run_tests.sh --test test_companies_dao:test_create  # one test function
./tests/run_tests.sh --no-smoke                             # skip external API tests
./tests/run_tests.sh --info-logs --test-output              # full debug output
```

## Dev server

Ports are auto-detected (multiple worktrees can run simultaneously).

```bash
./scripts/run_dev_server.sh                          # backend + frontend
./scripts/run_dev_server.sh --with-scraper           # + local scraper service
./scripts/run_dev_server.sh --with-tunnel --mcp-dev  # + cloudflare tunnel for MCP
./scripts/run_dev_server.sh --backend-only           # backend only
./scripts/run_dev_server.sh --port 8002              # force specific backend port
```

## Logs

```bash
tail -100 logs/server.log               # backend logs
tail -100 logs/frontend.log             # frontend logs
tail -100 logs/scraper.log              # scraper logs (if --with-scraper)
tail -100 logs/test_server.log          # test server logs
```
