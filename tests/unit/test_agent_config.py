"""Tests for agent config — tool schema extraction and agent definitions."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit


class TestExcludedTools:
    def test_admin_tools_excluded(self):
        from melting.core.agent.agent_config import EXCLUDED_TOOLS

        assert "save_raw_signal" in EXCLUDED_TOOLS
        assert "resolve_pending_signal" in EXCLUDED_TOOLS
        assert "get_pending_signals" in EXCLUDED_TOOLS
        assert "create_signal" in EXCLUDED_TOOLS

    def test_normal_tools_not_excluded(self):
        from melting.core.agent.agent_config import EXCLUDED_TOOLS

        assert "search_companies" not in EXCLUDED_TOOLS
        assert "get_company" not in EXCLUDED_TOOLS
        assert "get_user_profile" not in EXCLUDED_TOOLS


class TestGetSystemPrompt:
    def test_returns_string(self):
        from melting.core.agent.agent_config import get_system_prompt

        prompt = get_system_prompt()

        assert isinstance(prompt, str)
        assert len(prompt) > 50

    def test_contains_persona(self):
        from melting.core.agent.agent_config import get_system_prompt

        prompt = get_system_prompt()

        assert "Melting" in prompt

    def test_mentions_tools(self):
        from melting.core.agent.agent_config import get_system_prompt

        prompt = get_system_prompt()

        assert "tool" in prompt.lower()

    def test_mentions_user_profile(self):
        from melting.core.agent.agent_config import get_system_prompt

        prompt = get_system_prompt()

        assert "get_user_profile" in prompt


class TestGetBuiltinToolsConfig:
    def test_structure(self):
        from melting.core.agent.agent_config import get_builtin_tools_config

        config = get_builtin_tools_config()

        assert config["type"] == "agent_toolset_20260401"
        assert config["default_config"]["enabled"] is False

    def test_web_search_and_fetch_present(self):
        from melting.core.agent.agent_config import get_builtin_tools_config

        config = get_builtin_tools_config()

        names = {c["name"] for c in config["configs"]}
        assert "web_search" in names
        assert "web_fetch" in names

    def test_all_configs_enabled(self):
        from melting.core.agent.agent_config import get_builtin_tools_config

        config = get_builtin_tools_config()

        for c in config["configs"]:
            assert c["enabled"] is True


class TestResolveRefs:
    def test_no_defs_returns_unchanged(self):
        from melting.core.agent.agent_config import _resolve_refs

        schema = {"type": "object", "properties": {"x": {"type": "string"}}}
        result = _resolve_refs(schema)
        assert result == schema

    def test_inlines_ref(self):
        from melting.core.agent.agent_config import _resolve_refs

        schema = {
            "type": "object",
            "properties": {
                "fields": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/FormField"},
                },
            },
            "$defs": {
                "FormField": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                },
            },
        }
        result = _resolve_refs(schema)

        assert "$defs" not in result
        assert "$ref" not in str(result)
        assert result["properties"]["fields"]["items"] == {
            "type": "object",
            "properties": {"name": {"type": "string"}},
        }

    def test_nested_refs(self):
        from melting.core.agent.agent_config import _resolve_refs

        schema = {
            "type": "object",
            "properties": {"inner": {"$ref": "#/$defs/Inner"}},
            "$defs": {
                "Inner": {
                    "type": "object",
                    "properties": {"nested": {"$ref": "#/$defs/Nested"}},
                },
                "Nested": {"type": "string"},
            },
        }
        result = _resolve_refs(schema)

        assert "$ref" not in str(result)
        assert result["properties"]["inner"]["properties"]["nested"] == {"type": "string"}


class TestGetCustomTools:
    @pytest.mark.asyncio
    async def test_extracts_tool_schema(self):
        mock_tool = MagicMock()
        mock_tool.name = "search_companies"
        mock_tool.description = "Search for companies"
        mock_tool.parameters = {
            "properties": {
                "query": {"type": "string", "description": "Search query"},
            },
            "required": ["query"],
        }

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"search_companies": mock_tool})

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            tools = await agent_config_mod.get_custom_tools()
        finally:
            agent_config_mod.mcp = original_mcp

        assert len(tools) == 1
        assert tools[0]["name"] == "search_companies"
        assert tools[0]["type"] == "custom"
        assert tools[0]["description"] == "Search for companies"
        assert tools[0]["input_schema"]["type"] == "object"
        assert tools[0]["input_schema"]["properties"]["query"]["type"] == "string"
        assert tools[0]["input_schema"]["required"] == ["query"]

    @pytest.mark.asyncio
    async def test_excludes_admin_tools(self):
        mock_normal = MagicMock()
        mock_normal.name = "search_companies"
        mock_normal.description = "Search"
        mock_normal.parameters = {"properties": {}}

        mock_admin = MagicMock()
        mock_admin.name = "save_raw_signal"
        mock_admin.description = "Admin only"
        mock_admin.parameters = {"properties": {}}

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={
            "search_companies": mock_normal,
            "save_raw_signal": mock_admin,
        })

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            tools = await agent_config_mod.get_custom_tools()
        finally:
            agent_config_mod.mcp = original_mcp

        tool_names = {t["name"] for t in tools}
        assert "search_companies" in tool_names
        assert "save_raw_signal" not in tool_names

    @pytest.mark.asyncio
    async def test_omits_required_when_not_in_parameters(self):
        """Tool with no required fields should not have required key in input_schema."""
        mock_tool = MagicMock()
        mock_tool.name = "search_companies"
        mock_tool.description = "Search"
        mock_tool.parameters = {
            "properties": {"query": {"type": "string"}},
            # no "required" key
        }

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"search_companies": mock_tool})

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            tools = await agent_config_mod.get_custom_tools()
        finally:
            agent_config_mod.mcp = original_mcp

        assert "required" not in tools[0]["input_schema"]

    @pytest.mark.asyncio
    async def test_resolves_refs_in_schema(self):
        """Tool schemas with $ref/$defs are resolved to inline definitions."""
        mock_tool = MagicMock()
        mock_tool.name = "fill_form_fields"
        mock_tool.description = "Fill form fields"
        mock_tool.parameters = {
            "properties": {
                "fields": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/FormFieldValue"},
                },
            },
            "required": ["fields"],
            "$defs": {
                "FormFieldValue": {
                    "type": "object",
                    "properties": {"selector": {"type": "string"}},
                },
            },
        }

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"fill_form_fields": mock_tool})

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            tools = await agent_config_mod.get_custom_tools()
        finally:
            agent_config_mod.mcp = original_mcp

        schema = tools[0]["input_schema"]
        assert "$ref" not in str(schema)
        assert "$defs" not in schema
        assert schema["properties"]["fields"]["items"] == {
            "type": "object",
            "properties": {"selector": {"type": "string"}},
        }

    @pytest.mark.asyncio
    async def test_handles_none_description(self):
        """Tool with None description should produce empty string."""
        mock_tool = MagicMock()
        mock_tool.name = "search_companies"
        mock_tool.description = None
        mock_tool.parameters = {"properties": {}}

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"search_companies": mock_tool})

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            tools = await agent_config_mod.get_custom_tools()
        finally:
            agent_config_mod.mcp = original_mcp

        assert tools[0]["description"] == ""


class TestEnsureAgentDefinitions:
    @pytest.mark.asyncio
    async def test_creates_four_definitions(self):
        mock_tool = MagicMock()
        mock_tool.name = "search_companies"
        mock_tool.description = "Search"
        mock_tool.parameters = {"properties": {}}

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"search_companies": mock_tool})

        mock_agent = MagicMock()
        mock_agent.id = "agent_test_123"

        mock_client = MagicMock()
        mock_client.beta.agents.create = AsyncMock(return_value=mock_agent)

        # agents.list returns empty async iterator (no existing agents → all created)
        async def empty_list():
            return
            yield  # noqa: make it an async generator

        mock_client.beta.agents.list.return_value = empty_list()

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            with patch.object(agent_config_mod, "_sync_skills", new=AsyncMock(return_value=[])):
                result = await agent_config_mod.ensure_agent_definitions(mock_client)
        finally:
            agent_config_mod.mcp = original_mcp

        assert len(result) == 4
        assert mock_client.beta.agents.create.call_count == 4

    @pytest.mark.asyncio
    async def test_returns_agent_id_map(self):
        mock_tool = MagicMock()
        mock_tool.name = "search_companies"
        mock_tool.description = "Search"
        mock_tool.parameters = {"properties": {}}

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value={"search_companies": mock_tool})

        mock_agent = MagicMock()
        mock_agent.id = "agent_test_123"

        mock_client = MagicMock()
        mock_client.beta.agents.create = AsyncMock(return_value=mock_agent)

        async def empty_list():
            return
            yield  # noqa: make it an async generator

        mock_client.beta.agents.list.return_value = empty_list()

        import melting.core.agent.agent_config as agent_config_mod
        original_mcp = agent_config_mod.mcp
        agent_config_mod.mcp = mock_mcp
        try:
            with patch.object(agent_config_mod, "_sync_skills", new=AsyncMock(return_value=[])):
                result = await agent_config_mod.ensure_agent_definitions(mock_client)
        finally:
            agent_config_mod.mcp = original_mcp

        assert all(v == "agent_test_123" for v in result.values())
        assert "chat:claude-sonnet-4-6" in result
        assert "chat:claude-haiku-4-5" in result
        assert "workflow:claude-sonnet-4-6" in result
        assert "workflow:claude-haiku-4-5" in result
