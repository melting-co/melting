# Linting & Security Infrastructure

This document describes the linting and security tools available for the Melting.io codebase.

---

## Quick Start

```bash
# Run all linters and security checks
./scripts/run_all_linters.sh

# Run only fast checks (skip security scanners)
./scripts/run_all_linters.sh --quick

# Run with auto-fix for Ruff issues
./scripts/run_all_linters.sh --fix
```

---

## Tools Overview

| Tool | Type | Purpose |
|------|------|---------|
| Ruff | Linting | Python linting with security rules |
| Mypy | Type Checking | Static type analysis |
| Bandit | Security | Python security scanner |
| Semgrep | Security | Advanced pattern-based security |
| pip-audit | Security | Dependency CVE scanner |
| Trivy | Security | Container/filesystem scanner |
| DAO Usage | Architecture | Routes must use managers (`lint_dao_usage.py`) |
| SQL Injection | Security | Parameterized query checker (`lint_sql_injection.py`) |
| Endpoint Coverage | API | Frontend/backend sync (`lint_endpoint_coverage.py`) |
| CLAUDE.md Principles | Quality | Anti-pattern detection (`lint_claude_principles.py`) |

All tools are run via the master script `run_all_linters.sh`.

---

## Running Individual Tools

All tools are integrated into `run_all_linters.sh`. To run individually:

### Ruff (Linting + Security)

```bash
# Check only
ruff check src/melting/

# Check and fix
ruff check src/melting/ --fix

# Or via master script
./scripts/run_all_linters.sh --fix
```

**Configuration in `pyproject.toml`. Enabled Rules:**
- `E` - Errors
- `F` - Pyflakes
- `I` - Import sorting
- `S` - Security (Bandit via Ruff)
- `B` - Bugbear (common bugs)
- `ASYNC` - Async correctness

### Mypy (Type Checking)

```bash
mypy src/melting/
```

**Configuration in `pyproject.toml`:**
- Python 3.12
- Permissive start (no `disallow_untyped_defs`)
- Ignores missing imports

### Bandit (Security)

```bash
bandit -r src/melting/ -c .bandit -f txt
```

**Configuration in `.bandit`:**
- Excludes: `tests`, `venv`, `.venv`
- Skips: `B101` (assert_used)

### Semgrep (Advanced Security)

**Note:** Semgrep has a version conflict with `rich`. The master script will:
1. Use local `semgrep` if installed
2. Fall back to Docker if available
3. Skip if neither is available

```bash
# If installed locally
semgrep --config .semgrep.yml src/melting/

# Via Docker
docker run --rm -v "$(pwd):/src" returntocorp/semgrep \
    semgrep --config /src/.semgrep.yml /src/src/melting/
```

**Custom Rules in `.semgrep.yml`:**
- SQL injection in f-strings
- Exception swallowing (`except: pass`)
- Exposing original exceptions in error messages

### pip-audit (Dependency CVEs)

```bash
pip-audit --strict
```

Scans installed packages for known vulnerabilities using the PyPI advisory database.

### Trivy (Container Scanning)

```bash
trivy fs --security-checks vuln,config .
```

Requires:
- A `Dockerfile` in the project root
- Trivy installed (`brew install trivy`)

---

## Custom Architecture Checkers

### DAO Usage Checker

```bash
python scripts/lint_dao_usage.py
```

**Purpose:** Enforces that API routes and agent tools never import DAOs directly.

**Rule:** Routes/agents → Managers → DAOs (never skip the manager layer)

**Checked Paths:**
- `src/melting/api/routes/`
- `src/melting/agents/`

### SQL Injection Checker

```bash
python scripts/lint_sql_injection.py
```

**Purpose:** Detects SQL queries built with f-strings or `.format()`.

**Rule:** Use parameterized queries (`$1`, `$2`, etc.) instead of string interpolation.

**Checked Paths:**
- `src/melting/core/dao/`
- `src/melting/connectors/`

### Endpoint Coverage Checker

```bash
python scripts/lint_endpoint_coverage.py
```

**Purpose:** Compares frontend API constants with backend routes.

**Detects:**
- **ERROR:** Frontend endpoint not in backend (phantom endpoint)
- **WARNING:** Backend endpoint not in frontend (potentially unused)

**Files Compared:**
- Frontend: `frontend/src/lib/constants.ts`
- Backend: `src/melting/api/routes/*.py`

### CLAUDE.md Principles Checker

```bash
python scripts/lint_claude_principles.py
```

**Purpose:** Detects anti-patterns documented in CLAUDE.md.

**Patterns Detected:**
- `dict.get(key, default)` - Should use `dict[key]` to fail fast
- `except: pass` - Should raise `SystemOperationException`
- `isinstance/hasattr` with fallback else - Masks type errors

---

## Suppressing Warnings

### Ruff

```python
# Single line
result = risky_operation()  # noqa: S101

# Entire file (add to pyproject.toml)
[tool.ruff.lint.per-file-ignores]
"src/melting/special_file.py" = ["S101"]
```

### Bandit

```python
# Single line
password = "test"  # nosec B105

# Function/class
@bandit_skip  # Or use # nosec at function level
def insecure_function():
    pass
```

### Mypy

```python
# Single line
result = untyped_function()  # type: ignore

# Specific error
result = value  # type: ignore[assignment]
```

---

## CI/CD Integration

Example GitHub Actions workflow:

```yaml
name: Lint & Security

on: [push, pull_request]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          pip install -e ".[dev]"

      - name: Run linters
        run: ./scripts/run_all_linters.sh --quick

  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          pip install -e ".[dev]"

      - name: Run security scanners
        run: |
          ./scripts/lint_bandit.sh
          ./scripts/security_pip_audit.sh
```

---

## Adding New Checkers

1. For simple tool invocations, add directly to `run_all_linters.sh`:
   ```bash
   run_check "Name" "tool-command args"
   ```

2. For tools with complex logic (fallbacks, conditionals), add a function:
   ```bash
   run_my_tool() {
       # conditional logic here
       my-tool src/melting/
   }
   run_check "My Tool" "run_my_tool"
   ```

3. For custom Python checkers, create `scripts/lint_<name>.py` and add:
   ```bash
   run_check "Name" "python scripts/lint_<name>.py"
   ```

4. Update this documentation.

---

## Troubleshooting

### "semgrep not installed"

```bash
# Option 1: Docker (recommended)
docker pull returntocorp/semgrep

# Option 2: Isolated venv (avoids rich conflict)
python -m venv ~/.semgrep-venv
~/.semgrep-venv/bin/pip install semgrep
alias semgrep=~/.semgrep-venv/bin/semgrep
```

### "mypy: No module named 'melting'"

```bash
# Ensure package is installed in editable mode
pip install -e ".[dev]"
```

### High number of Ruff errors

```bash
# Auto-fix what can be fixed
ruff check src/melting/ --fix

# See only unfixable errors
ruff check src/melting/ --diff
```
