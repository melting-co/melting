---
name: dao-patterns
description: Data Access Object patterns. Use when creating or modifying DAOs, writing database queries, or handling connections.
---

# DAO Patterns

STARTER_CHARACTER = 📊

## BaseDAO Pattern

All DAOs inherit from `BaseDAO` which provides automatic connection management:

```python
from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict

class CompanyDAO(BaseDAO):
    async def get_by_id(self, company_id: str) -> dict | None:
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE id = $1",
                company_id,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch company")
```

## Two Core Methods

### `_execute_query` - Single operations

```python
async def get_by_id(self, company_id: str) -> dict | None:
    async def query(conn):
        row = await conn.fetchrow(
            "SELECT * FROM companies WHERE id = $1",
            company_id,
        )
        return row_to_dict(row) if row else None

    return await self._execute_query(query, "Failed to fetch company")
```

### `_execute_in_transaction` - Atomic multi-step operations

```python
async def create_with_tracking(self, company_data: dict, user_id: str) -> dict:
    async def transaction(conn):
        company_row = await conn.fetchrow(
            "INSERT INTO companies (domain, name) VALUES ($1, $2) RETURNING *",
            company_data["domain"],
            company_data["name"],
        )

        await conn.execute(
            "INSERT INTO user_tracked_companies (user_id, company_id) VALUES ($1, $2)",
            user_id,
            company_row["id"],
        )

        return row_to_dict(company_row)

    return await self._execute_in_transaction(transaction, "Failed to create company")
```

## Module-Level Singleton

Every DAO ends with a singleton instance:

```python
class CompanyDAO(BaseDAO):
    ...

companies_dao = CompanyDAO()
```

Usage in managers:

```python
from melting.core.dao.companies_dao import companies_dao

class CompanyManager:
    async def get_company(self, company_id: str) -> dict:
        return await companies_dao.get_by_id(company_id)
```

## row_to_dict Utility

`melting/core/utils/jsonb_utils.py` provides `row_to_dict()` for type conversions:
- Converts asyncpg `Record` to dict
- Handles UUID → str conversion
- Handles datetime → ISO string
- Handles JSONB → Python dict/list

## SQL Conventions

- Use parameterized queries (`$1`, `$2`) - never f-strings
- Return dicts via `row_to_dict(row)`
- Use `fetchrow` for single row, `fetch` for multiple

```python
# Multiple rows
rows = await conn.fetch(
    "SELECT * FROM companies WHERE industry = $1 ORDER BY name",
    industry,
)
return [row_to_dict(row) for row in rows]
```

## Dynamic Updates

```python
async def update(self, company_id: str, data: dict) -> dict | None:
    async def query(conn):
        set_clauses = []
        values = []
        for i, (key, value) in enumerate(data.items(), start=1):
            set_clauses.append(f"{key} = ${i}")
            values.append(value)

        if not set_clauses:
            return await self.get_by_id(company_id)

        values.append(company_id)
        row = await conn.fetchrow(
            f"""
            UPDATE companies
            SET {', '.join(set_clauses)}, updated_at = NOW()
            WHERE id = ${len(values)}
            RETURNING *
            """,
            *values,
        )
        return row_to_dict(row) if row else None

    return await self._execute_query(query, "Failed to update company")
```

## Rules

- DAOs contain NO business logic - only CRUD
- DAOs never import from `api/` layer
- All methods are async
- Error messages are generic (logged internally, shown to user)
- DAOs return dicts, not Pydantic models
