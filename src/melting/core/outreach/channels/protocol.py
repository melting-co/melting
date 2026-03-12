"""
ChannelHandler protocol and shared data types.

Defines the contract that all channel implementations (email, LinkedIn, SMS)
must satisfy.
"""

from dataclasses import dataclass
from typing import Optional, Protocol


@dataclass
class SendResult:
    """Result from sending a message through a channel."""
    external_message_id: str
    external_thread_id: str


@dataclass
class InboundMessage:
    """A message received through a channel."""
    external_message_id: str
    external_thread_id: str
    from_address: str
    subject: Optional[str]
    body: str


@dataclass
class Attachment:
    """File attachment for outbound messages."""
    filename: str
    data: bytes
    content_type: str


class ChannelHandler(Protocol):
    """Protocol for channel-specific message operations."""

    async def check_auth(self, user_id: str) -> bool:
        """Check if user has valid credentials for this channel."""
        ...

    async def send(
        self,
        user_id: str,
        to: str,
        subject: Optional[str],
        body: str,
        thread_id: Optional[str] = None,
        attachments: Optional[list[Attachment]] = None,
    ) -> SendResult:
        """Send a message. Returns external IDs."""
        ...

    async def poll_inbox(
        self,
        user_id: str,
        thread_ids: list[str],
    ) -> list[InboundMessage]:
        """Poll for new messages in given threads."""
        ...
