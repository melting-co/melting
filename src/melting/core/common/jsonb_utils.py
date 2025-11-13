"""
Utility functions for handling PostgreSQL JSONB fields with asyncpg.

asyncpg requires JSONB fields to be passed as JSON strings, not Python dicts.
These utilities handle the conversion in both directions.
"""
import json
from typing import Any, Dict, Optional


def dict_to_jsonb(value: Optional[Dict[str, Any]]) -> str:
    """
    Convert a Python dict to a JSON string for PostgreSQL JSONB field.

    Args:
        value: Python dict or None

    Returns:
        JSON string representation (empty object '{}' if None)
    """
    if value is None:
        return '{}'
    return json.dumps(value)


def jsonb_to_dict(value: Any) -> Dict[str, Any]:
    """
    Convert a PostgreSQL JSONB field (returned as string) to a Python dict.

    Args:
        value: JSON string from database, dict, or None

    Returns:
        Python dict (empty dict {} if None or empty string)
    """
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return json.loads(value) if value else {}
    return {}
