"""Admin module - internal tooling for Melting developers."""

from melting.core.admin.admin_manager import (
    AdminManager,
    admin_manager,
    get_admin_manager,
)

__all__ = ["AdminManager", "admin_manager", "get_admin_manager"]
