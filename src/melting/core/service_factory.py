"""
Generic Service Factory for managing singleton instances.

This factory provides a centralized way to manage singleton instances
of services, DAOs, and managers without knowing their specific types.
"""

import threading
from typing import Any, Callable, Dict, Optional, Type, TypeVar

from melting.core.common.logging import app_logger

T = TypeVar('T')


class ServiceFactory:
    """
    Generic factory for managing singleton service instances.
    
    This factory doesn't know about specific service types - it just
    manages creation and caching of singleton instances.
    """
    
    def __init__(self):
        """Initialize the service factory."""
        self._instances: Dict[Type, Any] = {}
        self._factories: Dict[Type, Callable] = {}
        self._lock = threading.RLock()  # Reentrant lock to allow recursive service creation
    
    def register_factory(self, service_type: Type[T], factory: Callable[..., T]) -> None:
        """
        Register a factory function for a service type.
        
        Args:
            service_type: The type/class to register
            factory: A callable that creates instances of the service type
        """
        with self._lock:
            self._factories[service_type] = factory
            app_logger.debug(f"Registered factory for {service_type.__name__}")
    
    def get(self, service_type: Type[T], **kwargs) -> T:
        """
        Get or create a singleton instance of the service type.
        
        Args:
            service_type: The type/class to get an instance of
            **kwargs: Additional arguments passed to the factory if creating
        
        Returns:
            Singleton instance of the requested type
        
        Raises:
            ValueError: If no factory is registered for the service type
        """
        # Fast path - check if instance exists without lock
        if service_type in self._instances:
            return self._instances[service_type]
        
        # Slow path - need to create instance
        with self._lock:
            # Double-check pattern
            if service_type in self._instances:
                return self._instances[service_type]
            
            # Get the factory
            if service_type not in self._factories:
                # Try default constructor if no factory registered
                try:
                    instance = service_type(**kwargs)
                except Exception as e:
                    # Log the actual error for debugging
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Failed to create {service_type.__name__} instance: {e}")
                    # Raise generic error to avoid exposing internals
                    raise ValueError(
                        f"No factory registered for {service_type.__name__} and default constructor failed"
                    )
            else:
                factory = self._factories[service_type]
                instance = factory(**kwargs)
            
            # Cache the instance
            self._instances[service_type] = instance
            app_logger.debug(f"Created singleton instance of {service_type.__name__}")
            
            return instance
    
    def clear(self, service_type: Optional[Type] = None) -> None:
        """
        Clear cached instances.
        
        Args:
            service_type: If provided, only clear instances of this type
        """
        with self._lock:
            if service_type is None:
                # Clear all instances
                self._instances.clear()
                app_logger.debug("Cleared all service instances")
            elif service_type in self._instances:
                del self._instances[service_type]
                app_logger.debug(f"Cleared instance of {service_type.__name__}")
    
    def has_instance(self, service_type: Type) -> bool:
        """
        Check if an instance exists for the given type.
        
        Args:
            service_type: The type to check
        
        Returns:
            True if instance exists, False otherwise
        """
        return service_type in self._instances
    
    def reset(self) -> None:
        """Reset the factory, clearing all instances and factories."""
        with self._lock:
            self._instances.clear()
            self._factories.clear()
            app_logger.debug("Service factory reset")


# Global singleton instance of the service factory
_service_factory = ServiceFactory()


def get_service(service_type: Type[T], **kwargs) -> T:
    """
    Convenience function to get a service from the global factory.
    
    Args:
        service_type: The type/class to get an instance of
        **kwargs: Additional arguments passed to the factory if creating
    
    Returns:
        Singleton instance of the requested type
    """
    return _service_factory.get(service_type, **kwargs)


def register_service_factory(service_type: Type[T], factory: Callable[..., T]) -> None:
    """
    Convenience function to register a factory with the global factory.
    
    Args:
        service_type: The type/class to register
        factory: A callable that creates instances of the service type
    """
    _service_factory.register_factory(service_type, factory)


def clear_service(service_type: Optional[Type] = None) -> None:
    """
    Convenience function to clear instances from the global factory.
    
    Args:
        service_type: If provided, only clear instances of this type
    """
    _service_factory.clear(service_type)


def reset_service_factory() -> None:
    """Reset the global service factory."""
    _service_factory.reset()