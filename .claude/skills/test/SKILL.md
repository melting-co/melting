---
name: test
description: Use when writing tests for existing code — unit, integration, or E2E. For adding test coverage, testing bug fixes, or writing test suites. Different from /tdd which drives design through tests.
---

# Writing Tests

STARTER_CHARACTER = 🧪

When starting, announce: "🧪 Using TEST skill — Writing tests"

## When to Use This vs. /tdd

| This skill (`/test`) | TDD skill (`/tdd`) |
|---|---|
| Adding tests to existing code | Writing new complex code test-first |
| Covering untested paths | Design emerging from tests |
| Testing a bug fix | Building new modules |
| Writing a test suite for a feature | — |

## Running Tests

Always use the test script — never run pytest directly:

```bash
source venv/bin/activate
./tests/run_tests.sh                                        # all tests
./tests/run_tests.sh --fast                                 # unit tests only (no DB)
./tests/run_tests.sh --integration                          # integration tests only
./tests/run_tests.sh --test test_companies_dao              # one test file
./tests/run_tests.sh --test test_companies_dao:test_create  # one test function
./tests/run_tests.sh --no-smoke                             # skip external API tests
./tests/run_tests.sh --info-logs --test-output              # full debug output
```

## What Makes a Valuable Test

**A good test proves the system behaves correctly. A bad test proves the code was written.**

Tests should verify **observable behavior** — what the system does, not how it does it. If you can refactor the internals without breaking any test, your tests are testing the right thing.

```python
# VALUABLE — verifies actual behavior
def test_discount_applied_to_order_total():
    order = create_order(items=[item(price=100)], coupon="SAVE20")
    assert order.total == 80

# WORTHLESS — just asserts a method was called
def test_create_order_calls_discount_service(mock_discount):
    create_order(items=[item(price=100)], coupon="SAVE20")
    mock_discount.apply.assert_called_once_with("SAVE20")
```

### The Litmus Test

Before writing a test, ask: **"If the code had a bug, would this test catch it?"**

### What NOT to Test

- Don't assert mocks were called — assert the *result* instead
- Don't test framework behavior (Pydantic validation, FastAPI routing)
- Don't test getters/setters unless they have logic
- Don't test private methods directly — test through the public interface

## Pre-check

1. Read `agent_docs/testing.md` for Melting's test conventions
2. **Read 2-3 existing test files** to match patterns, naming, fixture usage

## Test Organization

Melting tests mirror the source structure:
- `tests/unit/` — unit tests (mocked DAOs, no DB)
- `tests/integration/` — integration tests (real test DB)
- `tests/e2e/` — end-to-end API tests

### Naming

- Test files: `test_<module>.py`
- Test functions: `test_<behavior_description>`
- Name tests for **what they verify**, not what they call

## Process

### Step 1: Identify What to Test

- Read the code under test
- Identify the public interface
- List the **behaviors** to verify (happy path, edge cases, errors)
- Check existing test coverage — don't duplicate
- Ask: "What bugs could exist here?"

### Step 2: Determine Test Type

- Pure logic → unit test
- DB interactions → integration test
- API endpoint → E2E test

### Step 3: Write Tests

For each behavior:
1. **Arrange** — set up test data and dependencies
2. **Act** — call the function/endpoint
3. **Assert** — verify the *result or state*, not which methods were called

### Step 4: Run and Verify

```bash
./tests/run_tests.sh --test test_file_name
```

## Checklist

Before marking complete:
- [ ] Every test verifies behavior/outcome, not method calls
- [ ] Tests are named for behavior, not implementation
- [ ] Arrange-Act-Assert structure
- [ ] Parametrize used for variations instead of copy-paste tests
- [ ] Tests match existing patterns in the project
- [ ] All tests pass
- [ ] No flaky tests (no sleep, no order-dependence)
