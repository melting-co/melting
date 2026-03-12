"""
Tests for ChannelRegistry.

Tests register/get behavior using isolated registry instances.
"""

import pytest
from unittest.mock import MagicMock

from melting.core.outreach.channels.registry import ChannelRegistry


class TestChannelRegistry:

    def _empty_registry(self):
        """Create a ChannelRegistry without default handlers."""
        registry = ChannelRegistry.__new__(ChannelRegistry)
        registry._handlers = {}
        return registry

    def test_get_registered_handler(self):
        registry = self._empty_registry()
        handler = MagicMock()
        registry.register("email", handler)
        assert registry.get("email") is handler

    def test_get_unregistered_channel_raises_value_error(self):
        registry = self._empty_registry()
        with pytest.raises(ValueError, match="No handler registered for channel: linkedin"):
            registry.get("linkedin")

    def test_register_custom_handler(self):
        registry = self._empty_registry()
        custom_handler = MagicMock()
        registry.register("linkedin", custom_handler)
        assert registry.get("linkedin") is custom_handler

    def test_register_overwrites_existing_handler(self):
        registry = self._empty_registry()
        first = MagicMock()
        second = MagicMock()
        registry.register("email", first)
        registry.register("email", second)
        assert registry.get("email") is second

    def test_default_registry_has_email_handler(self):
        from melting.core.outreach.channels.registry import channel_registry
        from melting.core.outreach.channels.email_handler import EmailChannelHandler
        assert isinstance(channel_registry.get("email"), EmailChannelHandler)

    def test_module_singleton_is_channel_registry(self):
        from melting.core.outreach.channels.registry import channel_registry
        assert isinstance(channel_registry, ChannelRegistry)
