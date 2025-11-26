"""Conversation Manager for Agent Conversations

Handles:
- Load/save messages to database
- Token-based trimming (keep within context window)
- In-memory caching with TTL
- Convert between DB format and LangChain message format
- Save tool_calls and tool results to DB
"""
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import ulid
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from melting.core.common.logging import app_logger
from melting.core.dao import agent_conversations_dao


class MessageRole(str, Enum):
    """Message roles for agent conversations"""
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    SYSTEM = "system"


@dataclass
class ConversationMessage:
    """A single message in a conversation"""
    role: MessageRole
    content: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tool_calls: Optional[List[Dict[str, Any]]] = None  # For assistant messages with tool calls
    tool_call_id: Optional[str] = None  # For tool result messages
    metadata: Optional[Dict[str, Any]] = None

    def to_db_format(self) -> Dict[str, Any]:
        """Convert to database storage format"""
        db_metadata = {}
        if self.tool_calls:
            db_metadata["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            db_metadata["tool_call_id"] = self.tool_call_id
        if self.metadata:
            db_metadata.update(self.metadata)

        return {
            "role": self.role.value,
            "content": self.content,
            "metadata": db_metadata if db_metadata else None
        }

    @classmethod
    def from_db_format(cls, row: Dict[str, Any]) -> "ConversationMessage":
        """Create from database row"""
        metadata = row.get("metadata") or {}
        if isinstance(metadata, str):
            metadata = json.loads(metadata)

        return cls(
            role=MessageRole(row["role"]),
            content=row["content"],
            timestamp=row.get("created_at", datetime.now(timezone.utc)),
            tool_calls=metadata.get("tool_calls"),
            tool_call_id=metadata.get("tool_call_id"),
            metadata={k: v for k, v in metadata.items() if k not in ("tool_calls", "tool_call_id")} or None
        )

    def to_langchain_message(self):
        """Convert to LangChain message format"""
        if self.role == MessageRole.SYSTEM:
            return SystemMessage(content=self.content)
        elif self.role == MessageRole.USER:
            return HumanMessage(content=self.content)
        elif self.role == MessageRole.ASSISTANT:
            if self.tool_calls:
                # LangChain expects tool_calls as list of dicts with 'id', 'name', 'args'
                # Convert from OpenAI format if needed
                formatted_calls = []
                for tc in self.tool_calls:
                    if isinstance(tc, dict):
                        # Handle both formats
                        if "function" in tc:
                            # OpenAI format: {id, type, function: {name, arguments}}
                            formatted_calls.append({
                                "id": tc.get("id", ""),
                                "name": tc["function"]["name"],
                                "args": json.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"]
                            })
                        else:
                            # LangChain format: {id, name, args}
                            formatted_calls.append(tc)
                    else:
                        formatted_calls.append(tc)
                return AIMessage(content=self.content or "", tool_calls=formatted_calls)
            return AIMessage(content=self.content)
        elif self.role == MessageRole.TOOL:
            return ToolMessage(
                content=self.content,
                tool_call_id=self.tool_call_id or ""
            )
        raise ValueError(f"Unknown role: {self.role}")


@dataclass
class CachedConversation:
    """Cached conversation with messages"""
    conversation_id: str
    messages: List[ConversationMessage]
    last_accessed: float
    total_tokens_estimate: int = 0


class ConversationCache:
    """In-memory cache for conversations with TTL"""

    def __init__(self, ttl_seconds: int = 300, max_conversations: int = 100):
        self._cache: Dict[str, CachedConversation] = {}
        self._ttl_seconds = ttl_seconds
        self._max_conversations = max_conversations

    def get(self, conversation_id: str) -> Optional[CachedConversation]:
        """Get conversation from cache if not expired"""
        cached = self._cache.get(conversation_id)
        if cached and (time.time() - cached.last_accessed) < self._ttl_seconds:
            cached.last_accessed = time.time()
            return cached
        elif cached:
            del self._cache[conversation_id]
        return None

    def set(self, conversation_id: str, messages: List[ConversationMessage], tokens: int = 0):
        """Cache conversation messages"""
        # Evict oldest if at capacity
        if len(self._cache) >= self._max_conversations:
            oldest_key = min(self._cache.keys(), key=lambda k: self._cache[k].last_accessed)
            del self._cache[oldest_key]

        self._cache[conversation_id] = CachedConversation(
            conversation_id=conversation_id,
            messages=messages,
            last_accessed=time.time(),
            total_tokens_estimate=tokens
        )

    def invalidate(self, conversation_id: str):
        """Remove conversation from cache"""
        self._cache.pop(conversation_id, None)


class ConversationManager:
    """Manages conversation persistence and retrieval"""

    def __init__(
        self,
        agent_type: str,
        max_tokens: int = 8000,
        cache_ttl_seconds: int = 300
    ):
        self.agent_type = agent_type
        self.max_tokens = max_tokens
        self._cache = ConversationCache(ttl_seconds=cache_ttl_seconds)

    def _generate_conversation_id(self) -> str:
        """Generate a ULID-based conversation ID"""
        return f"cnv_{ulid.new().str}"

    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimation (4 chars per token)"""
        return len(text) // 4

    async def get_or_create_conversation(
        self,
        user_id: str,
        conversation_id: Optional[str] = None,
        company_id: Optional[str] = None,
        title: Optional[str] = None
    ) -> str:
        """
        Get existing conversation or create new one.

        Args:
            user_id: User ID
            conversation_id: Optional existing conversation ID
            company_id: Optional company context
            title: Optional conversation title

        Returns:
            Conversation ID
        """
        # If conversation_id provided, verify it exists and user owns it
        if conversation_id:
            existing = await agent_conversations_dao.get_conversation(
                conversation_id=conversation_id,
                user_id=user_id
            )
            if existing:
                return conversation_id
            # If not found, create new

        # Check for recent conversation to resume
        recent = await agent_conversations_dao.get_recent_conversation(
            user_id=user_id,
            agent_type=self.agent_type,
            company_id=company_id
        )
        if recent:
            return recent

        # Create new conversation
        new_id = self._generate_conversation_id()
        await agent_conversations_dao.create_conversation(
            conversation_id=new_id,
            user_id=user_id,
            agent_type=self.agent_type,
            company_id=company_id,
            title=title
        )
        return new_id

    async def load_conversation(
        self,
        conversation_id: str,
        user_id: str,
        limit: int = 50
    ) -> List[ConversationMessage]:
        """
        Load conversation messages with token trimming.

        Args:
            conversation_id: Conversation ID
            user_id: User ID (for security validation)
            limit: Max messages to load

        Returns:
            List of messages (oldest first, trimmed to fit max_tokens)
        """
        # Check cache
        cached = self._cache.get(conversation_id)
        if cached:
            return cached.messages

        # Load from DB (returns DESC order)
        rows = await agent_conversations_dao.get_messages_for_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
            limit=limit
        )

        # Convert to messages and reverse to get chronological order
        messages = [ConversationMessage.from_db_format(row) for row in reversed(rows)]

        # Token trimming - keep most recent messages within limit
        trimmed_messages = []
        total_tokens = 0

        for msg in reversed(messages):
            msg_tokens = self._estimate_tokens(msg.content)
            if total_tokens + msg_tokens > self.max_tokens:
                break
            trimmed_messages.insert(0, msg)
            total_tokens += msg_tokens

        # Cache the result
        self._cache.set(conversation_id, trimmed_messages, total_tokens)

        return trimmed_messages

    def load_as_langchain_messages(
        self,
        messages: List[ConversationMessage]
    ) -> List:
        """Convert conversation messages to LangChain format"""
        return [msg.to_langchain_message() for msg in messages]

    async def append_message(
        self,
        conversation_id: str,
        message: ConversationMessage
    ) -> int:
        """
        Save a message to the database.

        Args:
            conversation_id: Conversation ID
            message: Message to save

        Returns:
            Message ID
        """
        # Get next sequence number
        seq_num = await agent_conversations_dao.get_next_sequence_number(conversation_id)

        # Save to DB
        db_data = message.to_db_format()
        message_id = await agent_conversations_dao.add_message(
            conversation_id=conversation_id,
            sequence_number=seq_num,
            role=db_data["role"],
            content=db_data["content"],
            metadata=db_data["metadata"]
        )

        # Invalidate cache
        self._cache.invalidate(conversation_id)

        return message_id

    async def clear_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> None:
        """Clear all messages from a conversation"""
        await agent_conversations_dao.delete_messages(
            conversation_id=conversation_id,
            user_id=user_id
        )
        self._cache.invalidate(conversation_id)

    async def get_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get conversation metadata by ID.

        Args:
            conversation_id: Conversation ID
            user_id: User ID (for security validation)

        Returns:
            Conversation dict or None if not found
        """
        return await agent_conversations_dao.get_conversation(
            conversation_id=conversation_id,
            user_id=user_id
        )

    async def delete_conversation(
        self,
        conversation_id: str,
        user_id: str
    ) -> bool:
        """
        Delete conversation and all messages.

        Args:
            conversation_id: Conversation ID
            user_id: User ID (for security validation)

        Returns:
            True if deleted, False if not found
        """
        self._cache.invalidate(conversation_id)
        return await agent_conversations_dao.delete_conversation(
            conversation_id=conversation_id,
            user_id=user_id
        )


# Singleton instance for company expert agent
company_expert_conversation_manager = ConversationManager(
    agent_type="company_expert",
    max_tokens=8000
)
