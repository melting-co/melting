"""Unit tests for agent tool_handlers dispatch layer."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytestmark = pytest.mark.unit


class TestFramework:
    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error_when_not_in_mcp_registry(self):
        from melting.core.agent.tool_handlers import handle_custom_tool

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={},
        ):
            result = await handle_custom_tool("no_such_tool", {}, "user-1", "u@test.com")

        assert "Error: Unknown tool: no_such_tool" in result

    @pytest.mark.asyncio
    async def test_handler_exception_returns_error_string_not_raised(self):
        from melting.core.agent import tool_handlers

        async def _boom(tool_input, user_id, email):
            raise ValueError("something went wrong")

        with patch.dict(tool_handlers.TOOL_DISPATCH, {"boom_tool": _boom}):
            result = await tool_handlers.handle_custom_tool(
                "boom_tool", {}, "user-1", "u@test.com"
            )

        assert "Error: ValueError: something went wrong" == result

    @pytest.mark.asyncio
    async def test_result_over_50kb_is_truncated(self):
        from melting.core.agent import tool_handlers

        big = "x" * (50 * 1024 + 1)

        async def _big_handler(tool_input, user_id, email):
            return big

        with patch.dict(tool_handlers.TOOL_DISPATCH, {"big_tool": _big_handler}):
            result = await tool_handlers.handle_custom_tool(
                "big_tool", {}, "user-1", "u@test.com"
            )

        assert len(result) <= 50 * 1024 + len("\n\n[Result truncated — exceeded 50KB limit]")
        assert "[Result truncated" in result

    @pytest.mark.asyncio
    async def test_result_exactly_50kb_is_not_truncated(self):
        from melting.core.agent import tool_handlers

        exact = "y" * (50 * 1024)

        async def _exact_handler(tool_input, user_id, email):
            return exact

        with patch.dict(tool_handlers.TOOL_DISPATCH, {"exact_tool": _exact_handler}):
            result = await tool_handlers.handle_custom_tool(
                "exact_tool", {}, "user-1", "u@test.com"
            )

        assert result == exact
        assert "[Result truncated" not in result

    @pytest.mark.asyncio
    async def test_user_context_set_before_tool_call(self):
        from melting.core.agent import tool_handlers

        async def _ctx_handler(tool_input, user_id, email):
            return "ok"

        with patch.dict(tool_handlers.TOOL_DISPATCH, {"ctx_tool": _ctx_handler}):
            with patch(
                "melting.core.agent.tool_handlers.set_current_user_context"
            ) as mock_set:
                await tool_handlers.handle_custom_tool(
                    "ctx_tool", {}, "user-42", "me@test.com"
                )
                mock_set.assert_called_once_with("user-42", "me@test.com")

    @pytest.mark.asyncio
    async def test_explicit_dispatch_takes_priority_over_mcp_fallback(self):
        from melting.core.agent import tool_handlers

        async def _explicit(tool_input, user_id, email):
            return '{"source": "explicit"}'

        with patch.dict(tool_handlers.TOOL_DISPATCH, {"my_tool": _explicit}):
            result = await tool_handlers.handle_custom_tool(
                "my_tool", {}, "user-1", "u@test.com"
            )

        assert json.loads(result)["source"] == "explicit"


class TestMCPFallback:
    @pytest.mark.asyncio
    async def test_calls_mcp_tool_fn_for_unknown_dispatch_tool(self):
        from melting.core.agent import tool_handlers

        async def _mock_fn(query: str):
            return {"results": [query], "count": 1}

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"some_mcp_tool": mock_tool},
        ):
            result = await tool_handlers.handle_custom_tool(
                "some_mcp_tool",
                {"query": "test"},
                "user-1",
                "u@test.com",
            )

        parsed = json.loads(result)
        assert parsed["count"] == 1
        assert parsed["results"] == ["test"]

    @pytest.mark.asyncio
    async def test_injects_user_id_when_function_expects_it(self):
        from melting.core.agent import tool_handlers

        captured_user_id = {}

        async def _mock_fn(company_id: str, user_id: str = "default"):
            captured_user_id["value"] = user_id
            return {"company_id": company_id}

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"get_pursuit": mock_tool},
        ):
            await tool_handlers.handle_custom_tool(
                "get_pursuit",
                {"company_id": "c-123"},
                "user-42",
                "u@test.com",
            )

        assert captured_user_id["value"] == "user-42"

    @pytest.mark.asyncio
    async def test_does_not_inject_user_id_when_function_doesnt_expect_it(self):
        from melting.core.agent import tool_handlers

        async def _mock_fn(company_id: str):
            return {"id": company_id}

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"get_company": mock_tool},
        ):
            result = await tool_handlers.handle_custom_tool(
                "get_company",
                {"company_id": "c-1"},
                "user-1",
                "u@test.com",
            )

        parsed = json.loads(result)
        assert parsed["id"] == "c-1"

    @pytest.mark.asyncio
    async def test_mcp_tool_string_result_returned_as_is(self):
        from melting.core.agent import tool_handlers

        async def _mock_fn():
            return "plain string result"

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"string_tool": mock_tool},
        ):
            result = await tool_handlers.handle_custom_tool(
                "string_tool", {}, "user-1", "u@test.com"
            )

        assert result == "plain string result"

    @pytest.mark.asyncio
    async def test_mcp_tool_exception_returns_error_string(self):
        from melting.core.agent import tool_handlers

        async def _mock_fn():
            raise RuntimeError("db connection lost")

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"failing_tool": mock_tool},
        ):
            result = await tool_handlers.handle_custom_tool(
                "failing_tool", {}, "user-1", "u@test.com"
            )

        assert "Error: RuntimeError: db connection lost" == result

    @pytest.mark.asyncio
    async def test_mcp_fallback_result_truncated_over_50kb(self):
        from melting.core.agent import tool_handlers

        big_data = {"data": "x" * (50 * 1024 + 100)}

        async def _mock_fn():
            return big_data

        mock_tool = MagicMock()
        mock_tool.fn = _mock_fn

        with patch(
            "melting.core.agent.tool_handlers._get_mcp_tools",
            new_callable=AsyncMock,
            return_value={"big_mcp_tool": mock_tool},
        ):
            result = await tool_handlers.handle_custom_tool(
                "big_mcp_tool", {}, "user-1", "u@test.com"
            )

        assert "[Result truncated" in result
