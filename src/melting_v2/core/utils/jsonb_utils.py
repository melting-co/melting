"""
Utility functions for handling PostgreSQL JSONB fields with asyncpg.

asyncpg requires JSONB fields to be passed as JSON strings, not Python dicts/lists.
These utilities handle the conversion in both directions.
"""
import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from melting_v2.core.infrastructure.logging import app_logger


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


def to_jsonb(value: Optional[Union[Dict[str, Any], List[Any]]]) -> Optional[str]:
    """
    Convert a Python dict or list to a JSON string for PostgreSQL JSONB field.

    Use this for JSONB fields that can accept either objects or arrays.

    Args:
        value: Python dict, list, or None

    Returns:
        JSON string representation, or None if input is None
    """
    if value is None:
        return None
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


def row_to_dict(row: Any) -> Dict[str, Any]:
    """
    Convert asyncpg Row to dict with UUID objects converted to strings,
    datetime objects converted to ISO strings, and JSONB strings parsed to dicts.

    Args:
        row: asyncpg Row object

    Returns:
        Dict with all UUID objects converted to strings, datetimes to ISO format,
        and JSONB parsed
    """
    if row is None:
        return None

    result = dict(row)
    # Convert UUID objects to strings, datetimes to ISO, and parse JSONB strings
    for key, value in result.items():
        if isinstance(value, UUID):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
        elif isinstance(value, date):
            result[key] = value.isoformat()
        elif isinstance(value, str) and (
            (value.startswith('{') and value.endswith('}')) or
            (value.startswith('[') and value.endswith(']'))
        ):
            # Try to parse as JSON (for JSONB fields - objects or arrays)
            try:
                result[key] = json.loads(value)
            except (json.JSONDecodeError, ValueError) as e:
                # Not valid JSON, keep as string but log warning
                app_logger.warning(
                    f"Failed to parse JSONB field '{key}': {e}. "
                    f"Value starts with: {value[:50] if len(value) > 50 else value}"
                )
    return result
