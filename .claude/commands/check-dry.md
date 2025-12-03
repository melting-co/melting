# Check DRY - Find Similar Code

Before implementing new code, search for existing implementations that could be reused.

## Input

**What are you about to implement?** $ARGUMENTS

---

## Instructions

Search the codebase for similar existing code to avoid duplication. Follow these steps:

### Step 1: Parse the Intent

Analyze what the user wants to implement. Extract:
- **Function/method name** they might create
- **Domain** (jobs, users, companies, auth, etc.)
- **Operation type** (CRUD, validation, transformation, API call, etc.)
- **Key concepts** (what data/entities are involved)

### Step 2: Search for Similar Names

Search for functions/classes with similar names using Grep:

```
Patterns to search:
- Exact match: "def {function_name}"
- Partial match: "def .*{key_word}"
- Class match: "class {ClassName}"
- Similar operations: "def get_", "def create_", "def update_", "def delete_", "def validate_"
```

Search in these locations:
- `src/melting/core/` - Managers and business logic
- `src/melting/core/dao/` - Data access patterns
- `src/melting/core/utils/` - Utility functions
- `src/melting/connectors/` - External API clients
- `src/melting/api/routes/` - Existing endpoints

### Step 3: Search for Similar Patterns

Look for code that does similar operations:

**For CRUD operations:**
- Search: `async def get_`, `async def create_`, `async def update_`, `async def delete_`
- In the relevant domain's manager and DAO

**For validation:**
- Search: `def validate_`, `ValidationException`, `if not .* raise`
- In `src/melting/core/` and relevant domain

**For API integrations:**
- Search: `httpx`, `async with`, `client.get`, `client.post`
- In `src/melting/connectors/`

**For transformations:**
- Search: `def transform_`, `def convert_`, `def parse_`, `def format_`
- In utils and relevant domain

### Step 4: Report Findings

Present findings in this format:

```
## DRY Analysis for: {what user wants to implement}

### Potentially Reusable Code Found:

1. **{file_path}:{line_number}** - `{function_name}`
   - What it does: {brief description}
   - Similarity: {why it's similar}
   - Recommendation: {Reuse as-is | Extend | Use as reference | Not applicable}

2. ...

### Similar Patterns in Codebase:

- {pattern description} found in {file} - consider following this pattern

### Recommendation:

{One of:}
- ✅ **Reuse existing**: {function_name} in {file} does exactly what you need
- 🔄 **Extend existing**: {function_name} in {file} can be extended to support this
- 📋 **Follow pattern**: No exact match, but follow the pattern in {file}
- ✨ **New implementation needed**: No similar code found, proceed with new implementation
```

### Step 5: If Reusable Code Found

If you find code that could be reused:
1. Read the relevant file to understand the full implementation
2. Explain how it can be reused or extended
3. Show example usage

---

## Examples

**User input:** "function to validate email addresses"

**Search:**
1. `grep "def validate_email"` → Found in `utils/validators.py`
2. `grep "email.*validation"` → Found validation pattern
3. Report: Reuse `validate_email()` from validators.py

**User input:** "get company by domain"

**Search:**
1. `grep "def get_company"` in managers/DAOs
2. `grep "by_domain"` → Found `get_by_domain` in companies_dao.py
3. Report: Method already exists, show usage

**User input:** "retry logic for API calls"

**Search:**
1. `grep "retry"` in connectors/
2. `grep "tenacity"` or `grep "@retry"` → Found retry decorator
3. Report: Follow existing pattern with tenacity

---

## Quick Searches by Category

| Category | Search Patterns |
|----------|-----------------|
| User operations | `grep "user" src/melting/core/` |
| Job operations | `grep "job" src/melting/core/jobs/` |
| Company operations | `grep "company" src/melting/core/companies/` |
| Validation | `grep "validate_\|ValidationException" src/` |
| Database ops | `grep "async def" src/melting/core/dao/` |
| API clients | `grep "async def" src/melting/connectors/` |
| Auth | `grep -r "auth\|token\|session" src/melting/core/auth/` |
