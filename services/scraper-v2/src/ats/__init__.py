"""ATS client integrations."""

from .base import AtsMatch
from .registry import close_all, detect, get_by_type

__all__ = ["AtsMatch", "detect", "get_by_type", "close_all"]
