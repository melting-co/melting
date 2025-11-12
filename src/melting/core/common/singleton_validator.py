"""
Singleton service validation to prevent caching user/workspace context.

This module provides validation to ensure singleton services don't cache
user-specific context that should be read dynamically.
"""

from typing import Any, Set
from datalinx_demo.core.exceptions import SystemConfigurationException


# Attribute names that should NEVER be cached as instance variables in singletons
FORBIDDEN_CACHED_ATTRIBUTES: Set[str] = {
    "workspace_name",
    "user_id",
    "tenant_id",
    "organization_id",
    "selected_workspace",
    "current_user",
    "workspace_id",
}


def validate_singleton_state(instance: Any, service_name: str = None) -> None:
    """Validate that a singleton service doesn't cache forbidden user context.

    This validator checks if a service instance has cached any attributes that
    should be read dynamically from user context (like workspace_name, user_id, etc.).

    To exempt legitimate caches, add a class attribute _validator_exempt_attrs:
        class MyManager:
            _validator_exempt_attrs = {'_cte_cache', '_schema_cache'}

    Args:
        instance: The service instance to validate
        service_name: Optional service name for error messages

    Raises:
        SystemConfigurationException: If forbidden cached attributes are found

    Example:
        class MyManager:
            # Exempt legitimate caches
            _validator_exempt_attrs = {'_internal_cache'}

            def __init__(self):
                # This will pass validation
                self.file_dao = WorkspaceFileDAO.get()
                self._internal_cache = {}  # Exempt - won't be checked

                # This will FAIL validation - workspace_name is forbidden
                # self.workspace_name = get_current_user().selected_workspace

                validate_singleton_state(self, "MyManager")
    """
    service_name = service_name or instance.__class__.__name__

    # Get exempt attributes from class
    exempt_attrs = getattr(instance.__class__, '_validator_exempt_attrs', set())

    # Get all instance attributes (excluding methods and properties)
    instance_attrs = set()
    for attr_name in dir(instance):
        # Skip private/dunder attributes
        if attr_name.startswith('_'):
            continue

        # Skip methods
        if callable(getattr(instance, attr_name)):
            continue

        # datalinx:allow-fallback - isinstance needed for Python introspection to distinguish properties from regular attributes
        # Check if it's a property (these are OK - they read dynamically)
        if isinstance(getattr(type(instance), attr_name, None), property):
            continue

        # Skip exempt attributes
        if attr_name in exempt_attrs:
            continue

        instance_attrs.add(attr_name)

    # Check for forbidden cached attributes
    violations = instance_attrs & FORBIDDEN_CACHED_ATTRIBUTES

    if violations:
        raise SystemConfigurationException(
            f"Singleton service '{service_name}' has forbidden cached attributes: {violations}. "
            f"These must be @property methods that read from user context dynamically, "
            f"not cached instance variables. See DataSourceManager for correct pattern. "
            f"To exempt legitimate caches, add _validator_exempt_attrs = {{{', '.join(repr(v) for v in violations)}}} to the class."
        )


def singleton_validator(cls):
    """Decorator to automatically validate singleton services.

    Apply this decorator to singleton service classes to ensure they don't
    cache forbidden user context attributes.

    Example:
        @singleton_validator
        class MyManager:
            @classmethod
            def get(cls):
                if not hasattr(cls, '_instance'):
                    cls._instance = cls()
                return cls._instance

            def __init__(self):
                self.file_dao = WorkspaceFileDAO.get()
                # workspace_name is a property, not cached - this is correct

            @property
            def workspace_name(self) -> str:
                return get_current_user().selected_workspace
    """
    original_init = cls.__init__

    def validated_init(self, *args, **kwargs):
        # Call original __init__
        original_init(self, *args, **kwargs)

        # Validate after initialization
        validate_singleton_state(self, cls.__name__)

    cls.__init__ = validated_init
    return cls
