# DAO Guide

> Data Access Objects handle all database operations. They inherit from `BaseDAO` and contain NO business logic.

---

## Layer Position

```
Manager → DAO → PostgreSQL
```

**Key Rules:** Inherit from `BaseDAO` | Return domain models | All methods async | Never import in routes

---

## BaseDAO Methods

| Method | Use Case |
|--------|----------|
| `_execute_query(query_func, error_msg)` | Single query operations |
| `_execute_in_transaction(tx_func, error_msg)` | Multiple operations that must succeed/fail together |

---

## Common Patterns

### Single Query

```python
async def get_by_id(self, job_id: str) -> Optional[Job]:
    async def query(conn):
        row = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
        return Job(**dict(row)) if row else None
    return await self._execute_query(query, "Failed to fetch job")
```

### Transaction

```python
async def transfer_ownership(self, from_id: str, to_id: str) -> bool:
    async def transaction(conn):
        await conn.execute("UPDATE jobs SET company_id = $2 WHERE company_id = $1", from_id, to_id)
        await conn.execute("UPDATE companies SET is_active = FALSE WHERE id = $1", from_id)
        return True
    return await self._execute_in_transaction(transaction, "Failed to transfer")
```

### Dynamic Search

```python
async def search(self, title: Optional[str] = None, limit: int = 100) -> List[Job]:
    async def query(conn):
        conditions, params, n = [], [], 1
        if title:
            conditions.append(f"title ILIKE ${n}")
            params.append(f"%{title}%")
            n += 1
        where = " AND ".join(conditions) if conditions else "TRUE"
        rows = await conn.fetch(f"SELECT * FROM jobs WHERE {where} LIMIT ${n}", *params, limit)
        return [Job(**dict(row)) for row in rows]
    return await self._execute_query(query, "Failed to search")
```

### JSONB Fields

```python
from melting.core.utils.jsonb_utils import dict_to_jsonb

row = await conn.fetchrow(
    "INSERT INTO jobs (title, metadata) VALUES ($1, $2) RETURNING *",
    data["title"],
    dict_to_jsonb(data.get("metadata"))  # Convert dict to JSONB
)
```

---

## Creating a New DAO

**Location:** `src/melting/core/dao/{table}_dao.py`

```python
from melting.core.dao.base_dao import BaseDAO
from melting.core.models.{domain} import MyModel  # e.g., companies, jobs, contacts

class MyDAO(BaseDAO):
    async def get_by_id(self, id: str) -> Optional[MyModel]:
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM my_table WHERE id = $1", id)
            return MyModel(**dict(row)) if row else None
        return await self._execute_query(query, "Failed to fetch record")

# Singleton
my_dao = MyDAO()
```

**Then:** Add model to appropriate `core/models/{domain}.py` file

---

## Anti-Patterns

```python
# WRONG: Business logic in DAO
if not data.get("title"):
    raise ValidationException("Title required")  # Belongs in manager

# WRONG: DAO called from route
return await jobs_dao.get_by_id(id)  # Use manager

# WRONG: Manual connection
conn = await asyncpg.connect(...)  # Use BaseDAO methods
```

---

## Checklist

- [ ] Inherits from `BaseDAO`
- [ ] Uses `_execute_query` or `_execute_in_transaction`
- [ ] Returns domain models (not raw rows)
- [ ] Error messages are generic
- [ ] Singleton instance at bottom
- [ ] Exported in `__init__.py`
