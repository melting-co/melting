"""Claude Managed Agent Client — wraps Anthropic's Managed Agents SDK.

This is the Anthropic side of the agent system. It knows about:
- Creating Managed Agents sessions
- Processing event streams
- Dispatching custom tool calls
- Publishing events to SSE

It does NOT know about our database, DAOs, or AgentManager.
Communication back to AgentManager happens via callbacks.
"""

import asyncio
from typing import Any, Callable, Dict, Optional

from melting.core.agent.agent_config import ensure_agent_definitions
from melting.core.agent.tool_handlers import handle_custom_tool
from melting.infra.agent_sse import agent_sse_channel
from melting.infra.logging import app_logger

_agent_definitions: Dict[str, str] = {}
_environment_id: Optional[str] = None


async def ensure_startup(client: Any) -> None:
    """
    Initialize agent definitions and environment on server startup.

    Called once during FastAPI lifespan. Must run AFTER MCP tools are registered.
    """
    global _agent_definitions, _environment_id

    _agent_definitions = await ensure_agent_definitions(client)

    environment = client.beta.environments.create(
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
        client: Anthropic client
        agent_type: "chat" or "workflow"
        model: Model ID (e.g., "claude-sonnet-4-6")

    Returns:
        ma_session_id: The Managed Agents session ID
    """
    key = f"{agent_type}:{model}"
    if key not in _agent_definitions:
        raise ValueError(f"No agent definition for key: {key}")

    agent_id = _agent_definitions[key]

    session = client.beta.sessions.create(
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

    IMPORTANT: The MA SDK's stream is synchronous. We wrap it in
    asyncio.to_thread() to avoid blocking the event loop.
    """
    loop = asyncio.get_running_loop()
    try:
        await asyncio.to_thread(
            _process_event_stream,
            client, ma_session_id, content, user_id, email, run_id,
            on_turn_complete, on_error, loop,
        )
    except Exception as e:
        app_logger.exception(f"run_turn failed for run {run_id}: {e}")
        await on_error(run_id, str(e))


def _process_event_stream(
    client: Any,
    ma_session_id: str,
    content: str,
    user_id: str,
    email: str,
    run_id: str,
    on_turn_complete: Callable,
    on_error: Callable,
    loop: asyncio.AbstractEventLoop,
) -> None:
    """
    Synchronous event stream processing (runs in thread via asyncio.to_thread).

    Publishes SSE events by scheduling them on the main event loop.
    """

    total_input_tokens = 0
    total_output_tokens = 0
    total_cost_cents = 0.0
    tool_call_count = 0
    collected_content = []
    collected_tool_calls = []
    collected_tool_results = []

    def publish_sse(event_type: str, data: dict) -> None:
        asyncio.run_coroutine_threadsafe(
            agent_sse_channel.publish(user_id, event_type, data),
            loop,
        )

    def call_async(coro) -> Any:
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=120)

    try:
        with client.beta.sessions.events.stream(ma_session_id) as stream:
            client.beta.sessions.events.send(
                ma_session_id,
                events=[{
                    "type": "user.message",
                    "content": [{"type": "text", "text": content}],
                }],
            )

            for event in stream:
                match event.type:
                    case "agent.message":
                        for block in event.content:
                            if hasattr(block, "text"):
                                collected_content.append(block.text)
                                publish_sse("text_delta", {
                                    "run_id": run_id,
                                    "content": block.text,
                                })

                    case "agent.tool_use":
                        tool_call_count += 1
                        tool_input = event.input
                        app_logger.info(
                            f"[Agent] Builtin tool call ({run_id[:8]}): {event.name} "
                            f"input={str(tool_input)[:200]}"
                        )
                        collected_tool_calls.append({
                            "id": event.id,
                            "name": event.name,
                            "input": tool_input,
                            "builtin": True,
                        })
                        publish_sse("tool_call_start", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": event.name,
                            "input": tool_input,
                            "builtin": True,
                        })

                    case "agent.tool_result":
                        result_content = str(event.content)
                        summary = result_content[:200] if len(result_content) > 200 else result_content
                        # Look up tool name from collected_tool_calls
                        tool_name_for_result = next(
                            (tc["name"] for tc in collected_tool_calls if tc["id"] == event.tool_use_id),
                            None,
                        )
                        app_logger.info(
                            f"[Agent] Builtin tool result ({run_id[:8]}): {tool_name_for_result} "
                            f"result={summary[:150]}"
                        )
                        collected_tool_results.append({
                            "id": event.tool_use_id,
                            "name": tool_name_for_result,
                            "summary": summary,
                        })
                        publish_sse("tool_result", {
                            "run_id": run_id,
                            "id": event.tool_use_id,
                            "name": tool_name_for_result,
                            "summary": summary,
                        })

                    case "agent.custom_tool_use":
                        tool_call_count += 1
                        tool_name = event.name
                        tool_input = event.input

                        app_logger.info(
                            f"[Agent] Custom tool call ({run_id[:8]}): {tool_name} "
                            f"input={str(tool_input)[:200]}"
                        )
                        collected_tool_calls.append({
                            "id": event.id,
                            "name": tool_name,
                            "input": tool_input,
                            "builtin": False,
                        })
                        publish_sse("tool_call_start", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": tool_name,
                            "input": tool_input,
                            "builtin": False,
                        })

                        result = call_async(
                            handle_custom_tool(tool_name, tool_input, user_id, email)
                        )

                        app_logger.info(
                            f"[Agent] Custom tool result ({run_id[:8]}): {tool_name} "
                            f"result={result[:150]}"
                        )
                        client.beta.sessions.events.send(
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
                        publish_sse("tool_result", {
                            "run_id": run_id,
                            "id": event.id,
                            "name": tool_name,
                            "result": result,
                        })

                    case "span.model_request_end":
                        usage = event.model_usage
                        if usage:
                            input_tokens = usage.input_tokens
                            output_tokens = usage.output_tokens
                            total_input_tokens += input_tokens
                            total_output_tokens += output_tokens

                            cost = (input_tokens * 3.0 / 1_000_000) + (output_tokens * 15.0 / 1_000_000)
                            total_cost_cents += cost * 100

                            publish_sse("usage", {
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
                        publish_sse("done", {
                            "run_id": run_id,
                            "status": "completed",
                        })

                        call_async(on_turn_complete(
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
                        ))
                        break

                    case "session.status_terminated":
                        publish_sse("error", {
                            "run_id": run_id,
                            "code": "terminated",
                            "message": "Agent session terminated unexpectedly",
                        })
                        call_async(on_error(run_id, "Agent session terminated"))
                        break

                    case "session.error":
                        error_msg = str(event.error)
                        publish_sse("error", {
                            "run_id": run_id,
                            "code": "session_error",
                            "message": error_msg,
                        })
                        call_async(on_error(run_id, error_msg))
                        break

                    case _:
                        app_logger.debug(
                            f"[Agent] Unhandled event ({run_id[:8]}): {event.type}"
                        )

    except Exception as e:
        app_logger.exception(f"Event stream error for run {run_id}: {e}")
        publish_sse("error", {
            "run_id": run_id,
            "code": "stream_error",
            "message": str(e),
        })
        call_async(on_error(run_id, str(e)))


async def send_interrupt(client: Any, ma_session_id: str) -> None:
    """Send interrupt to cancel a running session."""
    try:
        client.beta.sessions.events.send(
            ma_session_id,
            events=[{"type": "user.interrupt"}],
        )
        app_logger.info(f"Sent interrupt to MA session {ma_session_id}")
    except Exception as e:
        app_logger.warning(f"Failed to send interrupt to {ma_session_id}: {e}")
