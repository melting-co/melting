# Code Review

Multi-perspective code review before creating a PR.

## Before You Start

Ask: **What files or changes should I review?**

Options:
- Specific files (provide paths)
- All uncommitted changes (`git diff`)
- All changes on current branch vs main (`git diff main...HEAD`)

## Review Perspectives

### 1. Security Review

Check for OWASP Top 10 and project-specific security issues:

- [ ] **SQL Injection** - All queries use parameterized values (`$1, $2`), no f-strings
- [ ] **Authentication** - Protected routes require valid session/token
- [ ] **Authorization** - User can only access their own data (user_id checks)
- [ ] **Input Validation** - All API inputs validated before use
- [ ] **Exception Handling** - No internal details exposed in error messages
- [ ] **Secrets** - No hardcoded credentials, API keys, or tokens

**Run automated checks:**
```bash
ruff check src/ --select S
bandit -r src/ -ll
semgrep --config .semgrep.yml src/
```

### 2. Architecture Review

Verify layer boundaries per CLAUDE.md:

- [ ] **Routes → Managers** - Routes only delegate, no business logic
- [ ] **Managers → DAOs** - Managers don't execute raw SQL
- [ ] **DAOs use BaseDAO** - Inherit from BaseDAO, use `_execute_query`
- [ ] **No circular imports** - Use TYPE_CHECKING for type hints if needed
- [ ] **Async consistency** - All I/O operations are async

**Run architecture linter:**
```bash
python scripts/linting/lint_dao_usage.py
```

### 3. Performance Review

Identify potential performance issues:

- [ ] **N+1 queries** - Fetching related data in loops instead of joins/batch
- [ ] **Missing indexes** - New query patterns need appropriate indexes
- [ ] **Async blocking** - No sync I/O in async functions
- [ ] **Large data loading** - Pagination for list endpoints
- [ ] **Connection management** - Using connection pools, not creating new connections

### 4. Code Quality Review

Check CLAUDE.md principles:

- [ ] **No fallbacks** - Code fails fast, no silent defaults
- [ ] **No dict.get with defaults** - Direct key access, let KeyError surface
- [ ] **No exception swallowing** - Exceptions converted to SystemOperationException
- [ ] **No isinstance/hasattr fallbacks** - Expect correct types
- [ ] **Minimal changes** - Only what's needed, no over-engineering
- [ ] **No unnecessary abstractions** - Three similar lines > premature abstraction

**Run principles linter:**
```bash
python scripts/linting/lint_claude_principles.py
```

### 5. Testing Review

Ensure changes are properly tested:

- [ ] **New functionality has tests** - Module tests for business logic
- [ ] **Edge cases covered** - Error cases, empty inputs, boundaries
- [ ] **Mocks are appropriate** - DAOs mocked in manager tests
- [ ] **E2E tests if needed** - For new API endpoints or workflows
- [ ] **Tests pass locally**:
  ```bash
  ./tests/run_tests.sh --module
  ```

### 6. API Review (if applicable)

For changes to API routes:

- [ ] **Response format** - Uses `{"status": "success/failed", "data": ...}`
- [ ] **Error responses** - ValidationException for user errors, SystemOperationException for internal
- [ ] **HTTP methods** - GET for reads, POST for creates, PUT for updates, DELETE for deletes
- [ ] **Route prefix** - Matches pattern in `main.py` router mounting
- [ ] **Authentication** - Route protected if needed

## Review Checklist Summary

```
Security:
[ ] No SQL injection (parameterized queries)
[ ] No exposed secrets
[ ] Proper exception handling

Architecture:
[ ] Routes → Managers → DAOs
[ ] All I/O is async
[ ] No circular imports

Performance:
[ ] No N+1 queries
[ ] Indexes for new query patterns

Code Quality:
[ ] No fallbacks or defaults
[ ] No exception swallowing
[ ] Minimal, focused changes

Testing:
[ ] Tests for new functionality
[ ] Tests pass locally
```

## Run All Linters

```bash
# Full lint check (same as CI)
ruff check src/
bandit -r src/ -ll
semgrep --config .semgrep.yml src/
python scripts/linting/lint_dao_usage.py
python scripts/linting/lint_sql_injection.py
python scripts/linting/lint_claude_principles.py
```

## After Review

If issues found:
1. List each issue with file:line reference
2. Explain why it's a problem
3. Suggest the fix
4. Prioritize: Critical → High → Medium → Low

If review passes:
- Confirm all checks pass
- Ready for PR creation
