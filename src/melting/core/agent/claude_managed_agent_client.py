"""Claude Managed Agent Client — wraps Anthropic's Managed Agents SDK.

This is the Anthropic side of the agent system. It knows about:
- Creating Managed Agents sessions
- Processing event streams
- Dispatching custom tool calls
- Publishing events to SSE

It does NOT know about our database, DAOs, or AgentManager.
Communication back to AgentManager happens via callbacks.
"""

from typing import Any, Callable, Dict, Optional

from melting.core.agent.agent_config import ensure_agent_definitions
from melting.core.agent.tool_handlers import handle_custom_tool
from melting.infra.agent_sse import agent_sse_channel
from melting.infra.logging import app_logger

_agent_definitions: Dict[str, str] = {}
_environment_id: Optional[str] = None
_cancelled_runs: set[str] = set()

# Per-million-token pricing in USD
_MODEL_PRICING: Dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (0.80, 4.0),
}


async def ensure_startup(client: Any) -> None:
    """
    Initialize agent definitions and environment on server startup.

    Called once during FastAPI lifespan. Must run AFTER MCP tools are registered.
    """
    global _agent_definitions, _environment_id

    _agent_definitions = await ensure_agent_definitions(client)

    environment = await client.beta.environments.create(
        name="melting-production",
        config={"type": "cloud", "networking": {"type": "unrestricted"}},
    )
    _environment_id = environment.id

    app_logger.info(
        f"Agent startup complete: {len(_agent_definitions)} definitions, "
        f"environment={_environment_id}"
    )


async def create_session(client: Any, agent_type: str, model: str) -> str:
    """
    Create a new Managed Agents session.

    Args:
        client: AsyncAnthropic client
        agent_type: "chat" or "workflow"
        model: Model ID (e.g., "claude-sonnet-4-6")

    Returns:
        ma_session_id: The Managed Agents session ID
    """
    key = f"{agent_type}:{model}"
    if key not in _agent_definitions:
        raise ValueError(f"No agent definition for key: {key}")

    agent_id = _agent_definitions[key]

    session = await client.beta.sessions.create(
        agent=agent_id,
        environment_id=_environment_id,
    )

    app_logger.info(f"Created MA session {session.id} for {key}")
    return session.id


async def run_turn(
    client: Any,
    ma_session_id: str,
    content: str,
    user_id: str,
    email: str,
    run_id: str,
    model: str,
    on_turn_complete: Callable,
    on_error: Callable,
) -> None:
    """
    Send a message and process the full event stream for one turn.

    This runs in a background task. It:
    1. Opens the event stream
    2. Sends the user message
    3. Processes all events (text, tool calls, usage)
    4. Calls on_turn_complete or on_error when done
    """
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost_cents = 0.0
    tool_call_count = 0
    collected_content: list[str] = []
    collected_tool_calls: list[dict] = []
    collected_tool_results: list[dict] = []

    try:
        stream_cm = await client.beta.sessions.events.stream(ma_session_id)
        async with stream_cm as stream:
            await client.beta.sessions.events.send(
                ma_session_id,
                events=[{
                    "type": "user.message",
                    "content": [{"type": "text", "text": content}],
                }],
            )

            async for event in stream:
                match event.type:
                    case "agent.message":
                        for block in event.content:
                            if hasattr(block, "text"):
                                collected_content.append(block.text)
                                await agent_sse_channel.publish(user_id, "text_delta", {
                                    "run_id": run_id,
                                    "content": block.text,
                                })

                    case "agent.tool_use":
                        tool_call_count += 1
                        tool_input = event.input
                        app_logger.info(f"[Agent] Builtin tool call ({run_id[:8]}): {event.name}")
                        app_logger.debug(f"[Agent] Builtin tool input ({run_id[:8]}): {str(tool_input)[:200]}")
                        collected_tool_calls.append({
                            "id": event.id,
                            "name": event.name,
                            "input": tool_input,
                            "builtin": True,
                        })
                        await agent_sse_channel.publish(user_id, "tool_call_start", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": event.name,
                            "input": tool_input,
                            "builtin": True,
                        })

                    case "agent.tool_result":
                        result_content = str(event.content)
                        summary = result_content[:200] if len(result_content) > 200 else result_content
                        tool_name_for_result = next(
                            (tc["name"] for tc in collected_tool_calls if tc["id"] == event.tool_use_id),
                            None,
                        )
                        app_logger.info(f"[Agent] Builtin tool result ({run_id[:8]}): {tool_name_for_result}")
                        app_logger.debug(f"[Agent] Builtin tool result data ({run_id[:8]}): {summary[:150]}")
                        collected_tool_results.append({
                            "id": event.tool_use_id,
                            "name": tool_name_for_result,
                            "summary": summary,
                        })
                        await agent_sse_channel.publish(user_id, "tool_result", {
                            "run_id": run_id,
                            "id": event.tool_use_id,
                            "name": tool_name_for_result,
                            "summary": summary,
                            "result": None,
                        })

                    case "agent.custom_tool_use":
                        tool_call_count += 1
                        tool_name = event.name
                        tool_input = event.input

                        # Short-circuit if run was cancelled — skip real work
                        if run_id in _cancelled_runs:
                            app_logger.info(f"[Agent] Skipped custom tool ({run_id[:8]}): {tool_name} (cancelled)")
                            await client.beta.sessions.events.send(
                                ma_session_id,
                                events=[{
                                    "type": "user.custom_tool_result",
                                    "custom_tool_use_id": event.id,
                                    "content": [{"type": "text", "text": "Run cancelled by user"}],
                                }],
                            )
                            continue

                        app_logger.info(f"[Agent] Custom tool call ({run_id[:8]}): {tool_name}")
                        app_logger.debug(f"[Agent] Custom tool input ({run_id[:8]}): {str(tool_input)[:200]}")
                        collected_tool_calls.append({
                            "id": event.id,
                            "name": tool_name,
                            "input": tool_input,
                            "builtin": False,
                        })
                        await agent_sse_channel.publish(user_id, "tool_call_start", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": tool_name,
                            "input": tool_input,
                            "builtin": False,
                        })

                        result = await handle_custom_tool(tool_name, tool_input, user_id, email)

                        app_logger.info(f"[Agent] Custom tool result ({run_id[:8]}): {tool_name}")
                        app_logger.debug(f"[Agent] Custom tool result data ({run_id[:8]}): {result[:150]}")
                        await client.beta.sessions.events.send(
                            ma_session_id,
                            events=[{
                                "type": "user.custom_tool_result",
                                "custom_tool_use_id": event.id,
                                "content": [{"type": "text", "text": result}],
                            }],
                        )

                        summary = result[:200] if len(result) > 200 else result
                        collected_tool_results.append({
                            "id": event.id,
                            "name": tool_name,
                            "summary": summary,
                            "result": result,
                        })
                        await agent_sse_channel.publish(user_id, "tool_result", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": tool_name,
                            "summary": summary,
                            "result": result,
                        })

                    case "span.model_request_end":
                        usage = event.model_usage
                        if usage:
                            input_tokens = usage.input_tokens
                            output_tokens = usage.output_tokens
                            total_input_tokens += input_tokens
                            total_output_tokens += output_tokens

                            input_price, output_price = _MODEL_PRICING[model]
                            cost = (input_tokens * input_price / 1_000_000) + (output_tokens * output_price / 1_000_000)
                            total_cost_cents += cost * 100

                            await agent_sse_channel.publish(user_id, "usage", {
                                "run_id": run_id,
                                "input_tokens": input_tokens,
                                "output_tokens": output_tokens,
                                "cost_cents": round(cost * 100, 4),
                            })

                    case "session.status_idle":
                        stop_reason = getattr(event, "stop_reason", None)
                        stop_type = getattr(stop_reason, "type", "end_turn") if stop_reason else "end_turn"

                        if stop_type == "requires_action":
                            app_logger.debug(f"Session idle (requires_action) for run {run_id}")
                            continue

                        app_logger.info(
                            f"[Agent] Turn complete ({run_id[:8]}): "
                            f"{tool_call_count} tools, {total_input_tokens}in/{total_output_tokens}out tokens"
                        )
                        full_content = "".join(collected_content)

                        # Persist to DB before notifying frontend — prevents race
                        # where a quick follow-up message sees the run still "running".
                        await on_turn_complete(
                            run_id,
                            full_content,
                            collected_tool_calls,
                            collected_tool_results,
                            {
                                "input_tokens": total_input_tokens,
                                "output_tokens": total_output_tokens,
                                "cost_cents": round(total_cost_cents, 4),
                                "tool_call_count": tool_call_count,
                            },
                        )

                        await agent_sse_channel.publish(user_id, "done", {
                            "run_id": run_id,
                            "status": "completed",
                        })
                        _cancelled_runs.discard(run_id)
                        break

                    case "session.status_terminated":
                        await agent_sse_channel.publish(user_id, "error", {
                            "run_id": run_id,
                            "code": "terminated",
                            "message": "Agent session terminated unexpectedly",
                        })
                        await on_error(run_id, "Agent session terminated")
                        _cancelled_runs.discard(run_id)
                        break

                    case "session.error":
                        app_logger.error(f"[Agent] Session error ({run_id[:8]}): {event.error}")
                        await agent_sse_channel.publish(user_id, "error", {
                            "run_id": run_id,
                            "code": "session_error",
                            "message": "Agent session encountered an error",
                        })
                        await on_error(run_id, "Agent session error")
                        _cancelled_runs.discard(run_id)
                        break

                    case _:
                        app_logger.debug(
                            f"[Agent] Unhandled event ({run_id[:8]}): {event.type}"
                        )

    except Exception as e:
        app_logger.exception(f"Event stream error for run {run_id}: {e}")
        await agent_sse_channel.publish(user_id, "error", {
            "run_id": run_id,
            "code": "stream_error",
            "message": "An unexpected error occurred",
        })
        await on_error(run_id, "Stream processing failed")
        _cancelled_runs.discard(run_id)


def mark_run_cancelled(run_id: str) -> None:
    """Mark a run as cancelled so run_turn short-circuits custom tools."""
    _cancelled_runs.add(run_id)


async def send_interrupt(client: Any, ma_session_id: str) -> None:
    """Send interrupt to cancel a running session."""
    await client.beta.sessions.events.send(
        ma_session_id,
        events=[{"type": "user.interrupt"}],
    )
    app_logger.info(f"Sent interrupt to MA session {ma_session_id}")
