"""Runtime fitness tests for module boundaries.

These tests verify that modules can actually be imported without errors.
Static analysis (import pattern checking) is handled by lint_module_boundaries.py.
"""

import importlib
from pathlib import Path


class TestOutreachRuntimeImports:
    """Verify outreach modules import without errors."""

    OUTREACH_ROOT = Path("src/melting/core/outreach")

    def test_outreach_package_exists(self):
        """outreach/ is a proper Python package."""
        assert self.OUTREACH_ROOT.exists(), "outreach/ package missing"
        assert (self.OUTREACH_ROOT / "__init__.py").exists()

    def test_channels_package_exists(self):
        """outreach/channels/ is a proper Python package."""
        channels = self.OUTREACH_ROOT / "channels"
        assert channels.exists(), "channels/ sub-package missing"
        assert (channels / "__init__.py").exists()

    def test_outreach_package_importable(self):
        """The outreach package and key singletons can be imported."""
        from melting.core.outreach import outreach_manager
        from melting.core.outreach import sequence_manager
        from melting.core.outreach import channel_registry

        assert outreach_manager is not None
        assert sequence_manager is not None
        assert channel_registry is not None

    def test_all_outreach_modules_import(self):
        """All outreach sub-modules import without ImportError."""
        modules = [
            "melting.core.outreach",
            "melting.core.outreach.outreach_manager",
            "melting.core.outreach.sequence_manager",
            "melting.core.outreach.channels.protocol",
            "melting.core.outreach.channels.registry",
            "melting.core.outreach.channels.email_handler",
        ]
        for mod_name in modules:
            mod = importlib.import_module(mod_name)
            assert mod is not None, f"Failed to import {mod_name}"


class TestNoCircularDependencies:
    """Verify circular dependencies stay fixed via runtime import."""

    def test_crm_and_outreach_import_together(self):
        """Both modules can be freshly imported without ImportError."""
        crm = importlib.import_module("melting.core.contact_tracking_manager")
        om = importlib.import_module("melting.core.outreach.outreach_manager")
        assert crm is not None
        assert om is not None


class TestConnectorIsolation:
    """Verify connectors are importable independently."""

    def test_connectors_import(self):
        """All connectors can be imported."""
        modules = [
            "melting.connectors.apollo_client",
            "melting.connectors.scraper_client",
            "melting.connectors.gmail_client",
            "melting.connectors.gcs_client",
        ]
        for mod_name in modules:
            mod = importlib.import_module(mod_name)
            assert mod is not None, f"Failed to import {mod_name}"


class TestMCPToolsImport:
    """Verify MCP tools are importable."""

    def test_mcp_tools_import(self):
        """MCP tool modules can be imported."""
        modules = [
            "melting.mcp_server.tools.company_tools",
            "melting.mcp_server.tools.contact_tools",
            "melting.mcp_server.tools.job_tools",
            "melting.mcp_server.tools.outreach_tools",
            "melting.mcp_server.tools.sequence_tools",
        ]
        for mod_name in modules:
            mod = importlib.import_module(mod_name)
            assert mod is not None, f"Failed to import {mod_name}"
