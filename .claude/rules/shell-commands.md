Always activate venv from the project root before running anything:

```bash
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

## Other commands

```bash
./scripts/run_dev_server.sh             # start dev server
tail -100 logs/server.log               # check server logs
tail -100 logs/test_server.log          # check test logs
```
