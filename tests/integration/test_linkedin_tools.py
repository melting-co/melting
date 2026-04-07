"""Tests for LinkedIn MCP tools — verifies tool registration and delegation."""

import pytest


class TestSendLinkedInConnectTool:

    def test_tool_is_registered(self):
        """send_linkedin_connect should be registered on the MCP server."""
        from melting.mcp_server.tools import linkedin_tools  # noqa: F401
        from melting.mcp_server.app import mcp

        tool_names = [t.name for t in mcp._tool_manager._tools.values()]
        assert "send_linkedin_connect" in tool_names

    def test_tool_has_required_parameters(self):
        """Tool should have contact_id, linkedin_url, message parameters."""
        from melting.mcp_server.tools import linkedin_tools  # noqa: F401
        from melting.mcp_server.app import mcp

        tool = mcp._tool_manager._tools["send_linkedin_connect"]
        param_names = list(tool.parameters["properties"].keys())
        assert "contact_id" in param_names
        assert "linkedin_url" in param_names
        assert "message" in param_names
