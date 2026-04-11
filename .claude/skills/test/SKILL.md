---
name: test
description: Use when writing tests for existing code — unit, integration, or E2E. For adding test coverage, testing bug fixes, or writing test suites. Different from /tdd which drives design through tests.
---

# Writing Tests

STARTER_CHARACTER = 🧪

When starting, announce: "🧪 Using TEST skill — Writing tests"

## Pre-check

1. Read the relevant sections of `agent_docs/testing.md` — **Test Philosophy**, **Key Fixtures**, and the test type section (DAO/Manager/etc.) that matches your task. Do NOT load the entire file.
2. **Read 2-3 existing test files** near the code under test to match patterns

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
