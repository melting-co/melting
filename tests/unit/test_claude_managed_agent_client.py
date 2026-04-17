"""Unit tests for ClaudeManagedAgentClient — Anthropic SDK wrapper."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


def _make_event(type_: str, **attrs) -> MagicMock:
    """Build a mock MA SDK event with a given type and attributes."""
    event = MagicMock()
    event.type = type_
    for key, value in attrs.items():
        setattr(event, key, value)
    return event


def _make_idle_event(stop_type: str = "end_turn") -> MagicMock:
    """Build a session.status_idle event with a stop_reason."""
    stop_reason = MagicMock()
    stop_reason.type = stop_type
    return _make_event("session.status_idle", stop_reason=stop_reason)


def _make_async_stream(*events):
    """Build a mock async context-manager stream that yields the given events."""
    stream = MagicMock()

    async def async_iter():
        for e in events:
            yield e

    stream.__aenter__ = AsyncMock(return_value=async_iter())
    stream.__aexit__ = AsyncMock(return_value=False)
    return stream


def _make_client(stream=None, session_id="session-1", agent_id="agent-1", environment_id="env-1"):
    """Build a mock AsyncAnthropic client."""
    client = MagicMock()

    mock_agent = MagicMock()
    mock_agent.id = agent_id
    client.beta.agents.create = AsyncMock(return_value=mock_agent)
    client.beta.agents.update = AsyncMock(return_value=mock_agent)

    mock_env = MagicMock()
    mock_env.id = environment_id
    mock_env.name = "melting-production"
    client.beta.environments.create = AsyncMock(return_value=mock_env)

    # environments.list() returns an async iterator — yield existing env by default
    async def _env_list_iter():
        yield mock_env

    client.beta.environments.list = MagicMock(return_value=_env_list_iter())

    mock_session = MagicMock()
    mock_session.id = session_id
    client.beta.sessions.create = AsyncMock(return_value=mock_session)

    client.beta.sessions.events.send = AsyncMock()

    if stream is not None:
        client.beta.sessions.events.stream = AsyncMock(return_value=stream)

    return client


class TestEnsureStartup:
    @pytest.mark.asyncio
    async def test_calls_ensure_agent_definitions(self):
        client = _make_client()
        mock_definitions = {"chat:claude-sonnet-4-6": "agent-1"}

        import melting.core.agent.claude_managed_agent_client as mod
        with patch(
            "melting.core.agent.claude_managed_agent_client.ensure_agent_definitions",
            new=AsyncMock(return_value=mock_definitions),
        ) as mock_ensure:
            await mod.ensure_startup(client)

        mock_ensure.assert_called_once_with(client)

    @pytest.mark.asyncio
    async def test_caches_agent_definitions_globally(self):
        client = _make_client()
        mock_definitions = {"chat:claude-sonnet-4-6": "agent-abc"}

        import melting.core.agent.claude_managed_agent_client as mod
        with patch(
            "melting.core.agent.claude_managed_agent_client.ensure_agent_definitions",
            new=AsyncMock(return_value=mock_definitions),
        ):
            await mod.ensure_startup(client)

        assert mod._agent_definitions == mock_definitions

    @pytest.mark.asyncio
    async def test_reuses_existing_environment(self):
        client = _make_client(environment_id="env-xyz")
        mock_definitions = {"chat:claude-sonnet-4-6": "agent-1"}

        import melting.core.agent.claude_managed_agent_client as mod
        with patch(
            "melting.core.agent.claude_managed_agent_client.ensure_agent_definitions",
            new=AsyncMock(return_value=mock_definitions),
        ):
            await mod.ensure_startup(client)

        assert mod._environment_id == "env-xyz"
        client.beta.environments.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_environment_when_none_exists(self):
        client = _make_client(environment_id="env-new")

        # Override list to return empty iterator
        async def _empty_iter():
            return
            yield  # noqa: make this an async generator

        client.beta.environments.list = MagicMock(return_value=_empty_iter())
        mock_definitions = {"chat:claude-sonnet-4-6": "agent-1"}

        import melting.core.agent.claude_managed_agent_client as mod
        mod._environment_id = None  # reset cached state from prior test
        with patch(
            "melting.core.agent.claude_managed_agent_client.ensure_agent_definitions",
            new=AsyncMock(return_value=mock_definitions),
        ):
            await mod.ensure_startup(client)

        assert mod._environment_id == "env-new"
        client.beta.environments.create.assert_called_once()


class TestCreateSession:
    @pytest.mark.asyncio
    async def test_creates_session_with_correct_agent_id(self):
        client = _make_client(session_id="session-99")

        import melting.core.agent.claude_managed_agent_client as mod
        mod._agent_definitions = {"chat:claude-sonnet-4-6": "agent-def-id"}
        mod._environment_id = "env-42"

        result = await mod.create_session(client, "chat", "claude-sonnet-4-6")

        assert result == "session-99"
        client.beta.sessions.create.assert_called_once_with(
            agent="agent-def-id",
            environment_id="env-42",
        )

    @pytest.mark.asyncio
    async def test_unknown_key_raises_value_error(self):
        client = _make_client()

        import melting.core.agent.claude_managed_agent_client as mod
        mod._agent_definitions = {}

        with pytest.raises(ValueError, match="No agent definition for key"):
            await mod.create_session(client, "chat", "unknown-model")

    @pytest.mark.asyncio
    async def test_returns_session_id_string(self):
        client = _make_client(session_id="ma-session-abc")

        import melting.core.agent.claude_managed_agent_client as mod
        mod._agent_definitions = {"workflow:claude-haiku-4-5": "agent-h"}
        mod._environment_id = "env-1"

        result = await mod.create_session(client, "workflow", "claude-haiku-4-5")

        assert result == "ma-session-abc"
        assert isinstance(result, str)


class TestRunTurn:
    """Test run_turn (async event stream processing)."""

    async def _run_stream(self, events, tool_result="ok", model="claude-sonnet-4-6"):
        """Helper: run run_turn with given events, return captured SSE publishes."""
        from melting.core.agent import agent_stream as mod

        stream = _make_async_stream(*events)
        client = _make_client(stream=stream)

        sse_calls = []
        on_complete_calls = []
        on_error_calls = []

        async def fake_publish(user_id, event_type, data):
            sse_calls.append((event_type, data))

        async def fake_on_complete(run_id, content, tool_calls, tool_results, usage):
            on_complete_calls.append((run_id, content, tool_calls, tool_results, usage))

        async def fake_on_error(run_id, error):
            on_error_calls.append((run_id, error))

        async def fake_handle_custom_tool(tool_name, tool_input, user_id, email):
            return tool_result

        with patch.object(mod.agent_sse_channel, "publish", side_effect=fake_publish), \
             patch("melting.core.agent.agent_stream.handle_custom_tool",
                   side_effect=fake_handle_custom_tool):
            await mod.run_turn(
                client, "session-1", "hello", "user-1", "user@test.com",
                "run-1", "chat-session-1", model, fake_on_complete, fake_on_error,
            )

        return sse_calls, on_complete_calls, on_error_calls

    @pytest.mark.asyncio
    async def test_agent_message_publishes_text_delta(self):
        block = MagicMock()
        block.text = "Hello world"
        msg_event = _make_event("agent.message", content=[block])
        idle_event = _make_idle_event()

        sse_calls, on_complete_calls, _ = await self._run_stream([msg_event, idle_event])

        text_deltas = [(t, d) for t, d in sse_calls if t == "text_delta"]
        assert len(text_deltas) == 1
        assert text_deltas[0][1]["content"] == "Hello world"
        assert text_deltas[0][1]["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_agent_tool_use_publishes_tool_call_start(self):
        tool_event = _make_event("agent.tool_use", id="tool-1", name="web_search", input={"query": "q"})
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream([tool_event, idle_event])

        tool_starts = [(t, d) for t, d in sse_calls if t == "tool_call_start"]
        assert len(tool_starts) == 1
        assert tool_starts[0][1]["name"] == "web_search"
        assert tool_starts[0][1]["builtin"] is True
        assert tool_starts[0][1]["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_agent_tool_result_publishes_tool_result_with_name(self):
        tool_event = _make_event("agent.tool_use", id="tool-1", name="web_search", input={"query": "q"})
        result_event = _make_event("agent.tool_result", id="r-1", content="result data", tool_use_id="tool-1")
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream([tool_event, result_event, idle_event])

        tool_results = [(t, d) for t, d in sse_calls if t == "tool_result"]
        assert len(tool_results) == 1
        assert tool_results[0][1]["id"] == "tool-1"
        assert tool_results[0][1]["run_id"] == "run-1"
        assert tool_results[0][1]["name"] == "web_search"

    @pytest.mark.asyncio
    async def test_agent_custom_tool_use_dispatches_and_publishes_sse(self):
        custom_event = _make_event(
            "agent.custom_tool_use",
            id="custom-1",
            name="search_companies",
            input={"query": "stripe"},
        )
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream(
            [custom_event, idle_event], tool_result='{"companies": []}'
        )

        tool_starts = [(t, d) for t, d in sse_calls if t == "tool_call_start"]
        tool_results = [(t, d) for t, d in sse_calls if t == "tool_result"]

        assert len(tool_starts) == 1
        assert tool_starts[0][1]["name"] == "search_companies"
        assert tool_starts[0][1]["builtin"] is False

        assert len(tool_results) == 1
        assert tool_results[0][1]["run_id"] == "run-1"
        assert tool_results[0][1]["name"] == "search_companies"
        assert tool_results[0][1]["result"] == '{"companies": []}'

    @pytest.mark.asyncio
    async def test_agent_custom_tool_use_sends_result_back_to_ma(self):
        from melting.core.agent import agent_stream as mod

        custom_event = _make_event(
            "agent.custom_tool_use",
            id="custom-1",
            name="search_companies",
            input={"query": "stripe"},
        )
        idle_event = _make_idle_event()

        stream = _make_async_stream(custom_event, idle_event)
        client = _make_client(stream=stream)

        async def fake_publish(*args):
            pass

        async def fake_on_complete(*args):
            pass

        async def fake_on_error(*args):
            pass

        async def fake_handle_custom_tool(*args):
            return "tool result string"

        with patch.object(mod.agent_sse_channel, "publish", side_effect=fake_publish), \
             patch("melting.core.agent.agent_stream.handle_custom_tool",
                   side_effect=fake_handle_custom_tool):
            await mod.run_turn(
                client, "session-1", "hello", "user-1", "user@test.com",
                "run-1", "chat-session-1", "claude-sonnet-4-6", fake_on_complete, fake_on_error,
            )

        send_calls = client.beta.sessions.events.send.call_args_list
        tool_result_sends = [
            call for call in send_calls
            if any(
                e["type"] == "user.custom_tool_result"
                for e in call.kwargs["events"]
            )
        ]
        assert len(tool_result_sends) == 1
        events_sent = tool_result_sends[0].kwargs["events"]
        assert events_sent[0]["custom_tool_use_id"] == "custom-1"
        assert events_sent[0]["content"][0]["text"] == "tool result string"

    @pytest.mark.asyncio
    async def test_span_model_request_end_publishes_usage(self):
        usage = MagicMock()
        usage.input_tokens = 100
        usage.output_tokens = 50
        span_event = _make_event("span.model_request_end", model_usage=usage)
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream([span_event, idle_event])

        usage_events = [(t, d) for t, d in sse_calls if t == "usage"]
        assert len(usage_events) == 1
        assert usage_events[0][1]["input_tokens"] == 100
        assert usage_events[0][1]["output_tokens"] == 50
        assert usage_events[0][1]["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_span_model_request_end_accumulates_tokens(self):
        usage1 = MagicMock()
        usage1.input_tokens = 100
        usage1.output_tokens = 50
        span1 = _make_event("span.model_request_end", model_usage=usage1)

        usage2 = MagicMock()
        usage2.input_tokens = 200
        usage2.output_tokens = 100
        span2 = _make_event("span.model_request_end", model_usage=usage2)

        idle_event = _make_idle_event()

        sse_calls, on_complete_calls, _ = await self._run_stream([span1, span2, idle_event])

        assert len(on_complete_calls) == 1
        usage_totals = on_complete_calls[0][4]
        assert usage_totals["input_tokens"] == 300
        assert usage_totals["output_tokens"] == 150

    @pytest.mark.asyncio
    async def test_session_status_idle_calls_on_turn_complete(self):
        block = MagicMock()
        block.text = "Done response"
        msg_event = _make_event("agent.message", content=[block])
        idle_event = _make_idle_event()

        _, on_complete_calls, _ = await self._run_stream([msg_event, idle_event])

        assert len(on_complete_calls) == 1
        run_id, content, tool_calls, tool_results, usage = on_complete_calls[0]
        assert run_id == "run-1"
        assert content == "Done response"
        assert tool_calls == []
        assert tool_results == []

    @pytest.mark.asyncio
    async def test_session_status_idle_publishes_done_sse(self):
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream([idle_event])

        done_events = [(t, d) for t, d in sse_calls if t == "done"]
        assert len(done_events) == 1
        assert done_events[0][1]["status"] == "completed"
        assert done_events[0][1]["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_requires_action_idle_continues_loop(self):
        """session.status_idle with requires_action should not break — waits for tool results."""
        block = MagicMock()
        block.text = "Here is your answer"
        requires_action_idle = _make_idle_event("requires_action")
        msg_event = _make_event("agent.message", content=[block])
        end_turn_idle = _make_idle_event("end_turn")

        sse_calls, on_complete_calls, _ = await self._run_stream(
            [requires_action_idle, msg_event, end_turn_idle]
        )

        text_deltas = [(t, d) for t, d in sse_calls if t == "text_delta"]
        assert len(text_deltas) == 1
        assert text_deltas[0][1]["content"] == "Here is your answer"

        assert len(on_complete_calls) == 1
        assert on_complete_calls[0][1] == "Here is your answer"

    @pytest.mark.asyncio
    async def test_session_status_terminated_calls_on_error(self):
        terminated_event = _make_event("session.status_terminated")

        _, _, on_error_calls = await self._run_stream([terminated_event])

        assert len(on_error_calls) == 1
        assert on_error_calls[0][0] == "run-1"
        assert "terminated" in on_error_calls[0][1].lower()

    @pytest.mark.asyncio
    async def test_session_status_terminated_publishes_error_sse(self):
        terminated_event = _make_event("session.status_terminated")

        sse_calls, _, _ = await self._run_stream([terminated_event])

        error_events = [(t, d) for t, d in sse_calls if t == "error"]
        assert len(error_events) == 1
        assert error_events[0][1]["code"] == "terminated"
        assert error_events[0][1]["run_id"] == "run-1"

    @pytest.mark.asyncio
    async def test_session_error_calls_on_error(self):
        error_event = _make_event("session.error", error="something broke")

        _, _, on_error_calls = await self._run_stream([error_event])

        assert len(on_error_calls) == 1
        # Error message is sanitized — should not contain raw exception
        assert "session error" in on_error_calls[0][1].lower()

    @pytest.mark.asyncio
    async def test_session_error_publishes_generic_error_sse(self):
        error_event = _make_event("session.error", error="connection lost")

        sse_calls, _, _ = await self._run_stream([error_event])

        error_events = [(t, d) for t, d in sse_calls if t == "error"]
        assert len(error_events) == 1
        assert error_events[0][1]["code"] == "session_error"
        # Should NOT contain raw error — sanitized
        assert "connection lost" not in error_events[0][1]["message"]

    @pytest.mark.asyncio
    async def test_tool_result_summary_truncated_at_200_chars(self):
        long_result = "x" * 300
        result_event = _make_event(
            "agent.tool_result",
            id="r-1",
            content=long_result,
            tool_use_id="tool-1",
        )
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream([result_event, idle_event])

        tool_results = [(t, d) for t, d in sse_calls if t == "tool_result"]
        assert len(tool_results[0][1]["summary"]) == 200

    @pytest.mark.asyncio
    async def test_custom_tool_result_includes_full_result_in_sse(self):
        long_result = "y" * 300
        custom_event = _make_event(
            "agent.custom_tool_use",
            id="custom-1",
            name="search_companies",
            input={"query": "stripe"},
        )
        idle_event = _make_idle_event()

        sse_calls, _, _ = await self._run_stream(
            [custom_event, idle_event],
            tool_result=long_result,
        )

        tool_results = [(t, d) for t, d in sse_calls if t == "tool_result"]
        assert len(tool_results) == 1
        assert len(tool_results[0][1]["result"]) == 300
        assert tool_results[0][1]["name"] == "search_companies"


class TestSendInterrupt:
    @pytest.mark.asyncio
    async def test_sends_user_interrupt_event(self):
        from melting.core.agent.claude_managed_agent_client import send_interrupt

        client = _make_client()

        await send_interrupt(client, "session-42")

        client.beta.sessions.events.send.assert_called_once_with(
            "session-42",
            events=[{"type": "user.interrupt"}],
        )

    @pytest.mark.asyncio
    async def test_exception_propagates(self):
        """send_interrupt no longer swallows — caller handles."""
        from melting.core.agent.claude_managed_agent_client import send_interrupt

        client = _make_client()
        client.beta.sessions.events.send = AsyncMock(side_effect=RuntimeError("network error"))

        with pytest.raises(RuntimeError, match="network error"):
            await send_interrupt(client, "session-42")
