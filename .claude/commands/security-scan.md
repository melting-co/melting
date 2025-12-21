# Security Scan

Run security checks and analyze findings.

## Setup

```bash
source venv/bin/activate
```

Run from the project root directory.

## Quick Scan (All Tools)

Run all security tools in sequence:

```bash
# 1. Ruff security rules
ruff check src/ --select S

# 2. Bandit (Python security scanner)
bandit -r src/ -ll

# 3. Semgrep (custom rules)
semgrep --config .semgrep.yml src/

# 4. Dependency CVE scan
pip-audit --skip-editable
```

## Custom Project Linters

These enforce Melting-specific security patterns:

```bash
# SQL injection detection
python scripts/linting/lint_sql_injection.py

# CLAUDE.md principles (exception handling, no fallbacks)
python scripts/linting/lint_claude_principles.py

# Architecture enforcement (routes → managers only)
python scripts/linting/lint_dao_usage.py
```

## Tool Details

### Ruff Security Rules (S prefix)
Checks for:
- Hardcoded passwords/secrets
- Use of `exec`, `eval`
- Insecure SSL/TLS
- Shell injection risks

```bash
# Run with verbose output
ruff check src/ --select S --output-format=full
```

### Bandit
Python-specific security scanner:

```bash
# Full scan with all severity levels
bandit -r src/ -ll -ii

# Scan specific file
bandit src/melting/api/routes/auth.py -ll
```

### Semgrep
Custom rules in `.semgrep.yml`:
- SQL injection in f-strings
- Exception swallowing (`except: pass`)
- Exception messages exposing internal details

```bash
# Verbose output
semgrep --config .semgrep.yml src/ --verbose

# JSON output for parsing
semgrep --config .semgrep.yml src/ --json
```

### pip-audit
Dependency vulnerability scanning:

```bash
# Check for CVEs
pip-audit --skip-editable

# With fix suggestions
pip-audit --skip-editable --fix --dry-run
```

## Analyzing Findings

### Priority Order
1. **Critical** - SQL injection, authentication bypass, secrets exposure
2. **High** - Exception swallowing, improper error handling
3. **Medium** - Architecture violations, missing validation
4. **Low** - Code style, minor improvements

### Common Findings & Fixes

| Finding | Tool | Fix |
|---------|------|-----|
| SQL injection in f-string | Semgrep, lint_sql_injection | Use parameterized queries `$1, $2` |
| Exception swallowing | Semgrep, lint_claude_principles | Raise `SystemOperationException` |
| Hardcoded secret | Ruff S, Bandit | Move to environment variable |
| dict.get with default | lint_claude_principles | Use direct key access, let it fail |
| Route accessing DAO | lint_dao_usage | Route → Manager → DAO |

## CI Integration

These checks run automatically on every PR:

| Tool | Blocking | Notes |
|------|----------|-------|
| Ruff | Yes | Includes security rules |
| Bandit | Yes | Medium+ severity |
| Semgrep | Yes | Custom rules |
| pip-audit | No | Non-blocking (advisory) |
| Custom linters | Yes | All custom linters block |

## Full Security Audit

For a comprehensive security review:

```bash
# Run all automated checks
ruff check src/ --select S
bandit -r src/ -ll
semgrep --config .semgrep.yml src/
pip-audit --skip-editable
python scripts/linting/lint_sql_injection.py
python scripts/linting/lint_claude_principles.py
python scripts/linting/lint_dao_usage.py

# Then manually review:
# 1. Authentication flows in src/melting/core/auth/
# 2. API input validation in src/melting/api/routes/
# 3. Database queries in src/melting/core/dao/
# 4. External API calls in src/melting/connectors/
```

## Documentation

For detailed tool configuration and rules:
- `docs/LINTING_AND_SECURITY.md` - Full tool documentation
- `.semgrep.yml` - Custom Semgrep rules
- `pyproject.toml` - Ruff and Bandit configuration
- `scripts/linting/` - Custom linter source code
