"""Claude Managed Agent Client — pure Anthropic SDK wrapper.

Handles agent definition management, session creation, and interrupt.
Event stream processing lives in agent_stream.py.
"""

from typing import Any, Dict, Optional

from melting.core.agent.agent_config import ensure_agent_definitions
from melting.infra.logging import app_logger

_agent_definitions: Dict[str, str] = {}
_environment_id: Optional[str] = None


async def ensure_startup(client: Any) -> None:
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


async def send_interrupt(client: Any, ma_session_id: str) -> None:
    await client.beta.sessions.events.send(
        ma_session_id,
        events=[{"type": "user.interrupt"}],
    )
    app_logger.info(f"Sent interrupt to MA session {ma_session_id}")
