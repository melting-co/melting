"""ChannelRegistry — maps channel names to ChannelHandler implementations."""

from melting.core.models.outreach import MessageChannel
from melting.core.outreach.channels.email_handler import EmailChannelHandler
from melting.core.outreach.channels.protocol import ChannelHandler


class ChannelRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, ChannelHandler] = {}
        self.register(MessageChannel.EMAIL.value, EmailChannelHandler())

    def register(self, channel: str, handler: ChannelHandler) -> None:
        self._handlers[channel] = handler

    def get(self, channel: str) -> ChannelHandler:
        handler = self._handlers.get(channel)
        if not handler:
            raise ValueError(f"No handler registered for channel: {channel}")
        return handler


channel_registry = ChannelRegistry()
