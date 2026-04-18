"""Agent stream processing — event loop for Managed Agent turns.

Processes the Anthropic event stream, dispatches custom tools,
publishes SSE events, and calls lifecycle callbacks on completion.
"""

from typing import Any, Callable, Dict

from melting.core.agent.claude_managed_agent_client import _read_limiter, _write_limiter
from melting.core.agent.tool_handlers import handle_custom_tool
from melting.infra.agent_sse import agent_sse_channel
from melting.infra.logging import app_logger

_cancelled_runs: set[str] = set()

_MODEL_PRICING: Dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (0.80, 4.0),
}


def mark_run_cancelled(run_id: str) -> None:
    _cancelled_runs.add(run_id)


def discard_cancelled_run(run_id: str) -> None:
    """Remove a run from the cancelled set. Called on a 5-min timer as a safety net."""
    _cancelled_runs.discard(run_id)


async def run_turn(
    client: Any,
    ma_session_id: str,
    content: str,
    user_id: str,
    email: str,
    run_id: str,
    session_id: str,
    model: str,
    on_turn_complete: Callable,
    on_error: Callable,
) -> None:
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost_cents = 0.0
    tool_call_count = 0
    collected_content: list[str] = []
    collected_tool_calls: list[dict] = []
    collected_tool_results: list[dict] = []

    try:
        await _read_limiter.acquire()
        stream_cm = await client.beta.sessions.events.stream(ma_session_id)
        async with stream_cm as stream:
            await _write_limiter.acquire()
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
                                    "session_id": session_id,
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
                            "session_id": session_id,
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
                            "session_id": session_id,
                            "id": event.tool_use_id,
                            "name": tool_name_for_result,
                            "summary": summary,
                            "result": None,
                        })

                    case "agent.custom_tool_use":
                        tool_call_count += 1
                        tool_name = event.name
                        tool_input = event.input

                        if run_id in _cancelled_runs:
                            app_logger.info(f"[Agent] Skipped custom tool ({run_id[:8]}): {tool_name} (cancelled)")
                            await _write_limiter.acquire()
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
                            "session_id": session_id,
                            "id": event.id,
                            "name": tool_name,
                            "input": tool_input,
                            "builtin": False,
                        })

                        result = await handle_custom_tool(tool_name, tool_input, user_id, email)

                        app_logger.info(f"[Agent] Custom tool result ({run_id[:8]}): {tool_name}")
                        app_logger.debug(f"[Agent] Custom tool result data ({run_id[:8]}): {result[:150]}")
                        await _write_limiter.acquire()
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
                            "session_id": session_id,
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

                            pricing = _MODEL_PRICING.get(model)
                            if pricing is None:
                                app_logger.error(f"[Agent] Unknown model for pricing: {model}")
                                cost = 0.0
                            else:
                                input_price, output_price = pricing
                                cost = (input_tokens * input_price / 1_000_000) + (output_tokens * output_price / 1_000_000)
                            total_cost_cents += cost * 100

                            await agent_sse_channel.publish(user_id, "usage", {
                                "run_id": run_id,
                                "session_id": session_id,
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

                        # Skip SSE if cancel_run already published a done event
                        if run_id not in _cancelled_runs:
                            await agent_sse_channel.publish(user_id, "done", {
                                "run_id": run_id,
                                "session_id": session_id,
                                "status": "completed",
                            })
                        _cancelled_runs.discard(run_id)
                        break

                    case "session.status_terminated":
                        if run_id not in _cancelled_runs:
                            await agent_sse_channel.publish(user_id, "error", {
                                "run_id": run_id,
                                "session_id": session_id,
                                "code": "terminated",
                                "message": "Agent session terminated unexpectedly",
                            })
                        await on_error(run_id, "Agent session terminated")
                        _cancelled_runs.discard(run_id)
                        break

                    case "session.error":
                        app_logger.error(f"[Agent] Session error ({run_id[:8]}): {event.error}")
                        if run_id not in _cancelled_runs:
                            await agent_sse_channel.publish(user_id, "error", {
                                "run_id": run_id,
                                "session_id": session_id,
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
        if run_id not in _cancelled_runs:
            await agent_sse_channel.publish(user_id, "error", {
                "run_id": run_id,
                "session_id": session_id,
                "code": "stream_error",
                "message": "An unexpected error occurred",
            })
        await on_error(run_id, "Stream processing failed")
        _cancelled_runs.discard(run_id)
