# API Response Conventions

> All APIs return `{"status": "success|failed", ...}`. No exceptions.

---

## Success Response

```python
return {
    "status": "success",           # REQUIRED
    "message": "Job created",      # Recommended
    "data": {...}                  # The payload
}
```

## Error Response

Handled automatically by `@handle_exceptions()`:

```json
{
    "error": "Validation Error",
    "message": "Title is required"
}
```

---

## Status Field Rules

| Value | Meaning |
|-------|---------|
| `"success"` | Operation completed |
| `"failed"` | Operation failed |

**Never use:** `"error"`, `"ok"`, `true/false`, or any other values.

```python
# WRONG
{"status": "error", ...}
{"success": true, ...}
{"valid": false, ...}

# CORRECT
{"status": "success", ...}
{"status": "failed", ...}
```

---

## Route Examples

### Single Item

```python
@handle_exceptions()
@router.get("/{id}")
async def get_job(id: str):
    job = await manager.get_job(id)
    return {"status": "success", "data": job}
```

### List

```python
@handle_exceptions()
@router.get("")
async def list_jobs(limit: int = 100):
    jobs = await manager.list_jobs(limit=limit)
    return {"status": "success", "data": {"jobs": jobs, "count": len(jobs)}}
```

### Create

```python
@handle_exceptions()
@router.post("")
async def create_job(request: CreateJobRequest):
    job = await manager.create_job(**request.model_dump())
    return {"status": "success", "message": "Job created", "data": job}
```

### Delete

```python
@handle_exceptions()
@router.delete("/{id}")
async def delete_job(id: str):
    await manager.delete_job(id)
    return {"status": "success", "message": "Job deleted"}
```

### Action

```python
@handle_exceptions()
@router.post("/{id}/scrape")
async def scrape_jobs(id: str):
    result = await manager.scrape_jobs(id)
    return {
        "status": "success",
        "message": f"Scraped {result['new_jobs']} new jobs",
        "data": result
    }
```

---

## Agent Tool Responses

Same convention, but tools handle their own errors:

```python
# Success
return {
    "status": "success",
    "data": {...},
    "message": "Found 5 contacts"
}

# Failure
return {
    "status": "failed",
    "message": "Company not found"
}
```

---

## HTTP Status Codes

| Code | Exception | When |
|------|-----------|------|
| 200 | - | Success |
| 400 | `ValidationException` | Bad input |
| 401 | `AuthenticationException` | Not logged in |
| 403 | `AuthorizationException` | Not permitted |
| 404 | `ResourceNotFoundException` | Not found |
| 429 | `RateLimitException` | Too many requests |
| 500 | `SystemOperationException` | Internal error |

---

## Anti-Patterns

```python
# WRONG: Missing status wrapper
return job  # Must wrap in {"status": "success", "data": job}

# WRONG: Non-standard status
return {"status": "error", "message": "..."}  # Use "failed"

# WRONG: Boolean status
return {"success": False, "message": "..."}  # Use "status" string

# WRONG: Catching and returning errors manually
try:
    job = await manager.get_job(id)
except Exception as e:
    return {"status": "failed", "message": str(e)}  # Let decorator handle it
```

---

## Checklist

- [ ] Returns `{"status": "success", ...}` on success
- [ ] Uses `@handle_exceptions()` for error handling
- [ ] Includes `"message"` for create/update/delete
- [ ] Lists wrapped in `{"data": {"items": [...], "count": N}}`
- [ ] Status is exactly `"success"` or `"failed"`
