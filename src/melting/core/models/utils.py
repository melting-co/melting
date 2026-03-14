"""
Model Utilities

Shared utilities for model serialization and validation.
"""

from typing import Any
from uuid import UUID

from melting.core.utils.jsonb_utils import jsonb_to_dict

__all__ = ["convert_uuid", "jsonb_to_dict"]


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v
