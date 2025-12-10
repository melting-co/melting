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

from melting.core.dao import agent_conversations_dao
from melting.core.infrastructure.logging import app_logger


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
    sequence_number: Optional[int] = None  # For tracking message order and checkpoint sync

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
            timestamp=row["created_at"],  # DB DEFAULT NOW()
            tool_calls=metadata.get("tool_calls"),
            tool_call_id=metadata.get("tool_call_id"),
            metadata={k: v for k, v in metadata.items() if k not in ("tool_calls", "tool_call_id")} or None,
            sequence_number=row.get("sequence_number")
        )

    def to_langchain_message(self):
        """Convert to LangChain message format with sequence_number in metadata for checkpoint tracking"""
        # Include sequence_number in metadata for checkpoint-based message removal
        msg_metadata = {"seq": self.sequence_number} if self.sequence_number is not None else {}

        if self.role == MessageRole.SYSTEM:
            return SystemMessage(content=self.content, metadata=msg_metadata)
        elif self.role == MessageRole.USER:
            return HumanMessage(content=self.content, metadata=msg_metadata)
        elif self.role == MessageRole.ASSISTANT:
            if self.tool_calls:
                # LangChain expects tool_calls as list of dicts with 'id', 'name', 'args'
                # Convert from OpenAI format if needed
                formatted_calls = []
                for tc in self.tool_calls:
                    if isinstance(tc, dict):  # noqa: ignore principle linter  # handling OpenAI vs LangChain formats
                        # Handle both formats
                        if "function" in tc:
                            # OpenAI format: {id, type, function: {name, arguments}}
                            formatted_calls.append({
                                "id": tc["id"],  # Required in OpenAI format
                                "name": tc["function"]["name"],
                                "args": json.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"]
                            })
                        else:
                            # LangChain format: {id, name, args}
                            formatted_calls.append(tc)
                    else:
                        formatted_calls.append(tc)
                return AIMessage(content=self.content or "", tool_calls=formatted_calls, metadata=msg_metadata)
            return AIMessage(content=self.content, metadata=msg_metadata)
        elif self.role == MessageRole.TOOL:
            return ToolMessage(
                content=self.content,
                tool_call_id=self.tool_call_id or "",
                metadata=msg_metadata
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
        title: Optional[str] = None,
        force_new: bool = False
    ) -> tuple[str, bool]:
        """
        Get existing conversation or create new one.

        Args:
            user_id: User ID
            conversation_id: Optional existing conversation ID
            company_id: Optional company context
            title: Optional conversation title
            force_new: If True, always create a new conversation

        Returns:
            Tuple of (conversation_id, is_new) where is_new indicates if conversation was created
        """
        # If force_new, skip all checks and create new
        if force_new:
            new_id = self._generate_conversation_id()
            await agent_conversations_dao.create_conversation(
                conversation_id=new_id,
                user_id=user_id,
                agent_type=self.agent_type,
                company_id=company_id,
                title=title
            )
            return new_id, True

        # If conversation_id provided, verify it exists and user owns it
        if conversation_id:
            existing = await agent_conversations_dao.get_conversation(
                conversation_id=conversation_id,
                user_id=user_id
            )
            if existing:
                return conversation_id, False
            # If not found, create new

        # Check for recent conversation to resume
        recent = await agent_conversations_dao.get_recent_conversation(
            user_id=user_id,
            agent_type=self.agent_type,
            company_id=company_id
        )
        if recent:
            return recent, False

        # Create new conversation
        new_id = self._generate_conversation_id()
        await agent_conversations_dao.create_conversation(
            conversation_id=new_id,
            user_id=user_id,
            agent_type=self.agent_type,
            company_id=company_id,
            title=title
        )
        return new_id, True

    async def load_conversation(
        self,
        conversation_id: str,
        user_id: str,
        limit: int = 50,
        return_trim_info: bool = False
    ):
        """
        Load conversation messages with token trimming.

        Args:
            conversation_id: Conversation ID
            user_id: User ID (for security validation)
            limit: Max messages to load
            return_trim_info: If True, returns (messages, trim_info) tuple

        Returns:
            If return_trim_info is False: List of messages
            If return_trim_info is True: (messages, trim_info) where trim_info contains:
                - trimmed: bool - whether any messages were trimmed
                - total_messages: int - total messages before trimming
                - kept_messages: int - messages kept after trimming
                - cache_hit: bool - whether this was loaded from cache
        """
        # Check cache
        cached = self._cache.get(conversation_id)
        if cached:
            if return_trim_info:
                return cached.messages, {
                    "trimmed": False,
                    "total_messages": len(cached.messages),
                    "kept_messages": len(cached.messages),
                    "cache_hit": True
                }
            return cached.messages

        # Load from DB (returns DESC order - newest first)
        rows = await agent_conversations_dao.get_messages_for_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
            limit=limit
        )

        if not rows:
            if return_trim_info:
                return [], {"trimmed": False, "total_messages": 0, "kept_messages": 0, "cache_hit": False}
            return []

        # Convert to messages (keep DESC order for now - newest first)
        all_messages = [ConversationMessage.from_db_format(row) for row in rows]
        total_count = len(all_messages)

        # Token trimming - scan from newest to oldest, keeping within budget
        total_tokens = 0
        keep_count = 0

        for i, msg in enumerate(all_messages):
            msg_tokens = self._estimate_tokens(msg.content)
            if msg.metadata:
                msg_tokens += self._estimate_tokens(json.dumps(msg.metadata))

            if total_tokens + msg_tokens > self.max_tokens:
                keep_count = i
                break

            total_tokens += msg_tokens
            keep_count = i + 1

        # Apply tool call/response pairing to avoid orphaned messages
        # If the oldest kept message is a tool response, include its assistant message
        if keep_count < total_count and keep_count > 0:
            first_keeping = all_messages[keep_count - 1]  # Oldest message we're keeping (0 = newest)

            # Check if we're about to start keeping at a tool response
            if first_keeping.role == MessageRole.TOOL and first_keeping.tool_call_id:
                # Find the assistant message that made this tool call
                for j in range(keep_count, total_count):
                    candidate = all_messages[j]
                    if candidate.role == MessageRole.ASSISTANT and candidate.tool_calls:
                        tool_call_ids = [tc.get("id") for tc in candidate.tool_calls if tc.get("id")]
                        if first_keeping.tool_call_id in tool_call_ids:
                            # Include this assistant message
                            keep_count = j + 1
                            app_logger.debug(
                                f"Including assistant message (seq {candidate.sequence_number}) "
                                f"to avoid orphaning tool response (seq {first_keeping.sequence_number})"
                            )
                            break

        # Get the messages to keep (reverse to chronological order - oldest first)
        kept_messages = list(reversed(all_messages[:keep_count]))

        # Cache the result
        self._cache.set(conversation_id, kept_messages, total_tokens)

        if return_trim_info:
            return kept_messages, {
                "trimmed": keep_count < total_count,
                "total_messages": total_count,
                "kept_messages": len(kept_messages),
                "cache_hit": False
            }

        return kept_messages

    def load_as_langchain_messages(
        self,
        messages: List[ConversationMessage]
    ) -> List:
        """Convert conversation messages to LangChain format"""
        return [msg.to_langchain_message() for msg in messages]

    def convert_to_remove_messages(
        self,
        trimmed_messages: List[ConversationMessage],
        checkpoint_messages: List
    ) -> List:
        """
        Convert trimmed ConversationMessage objects to LangChain RemoveMessage objects
        by finding their IDs in the checkpoint using sequence number metadata.

        Args:
            trimmed_messages: List of ConversationMessage objects that were trimmed
            checkpoint_messages: List of LangChain messages from the checkpoint

        Returns:
            List of RemoveMessage objects to pass to graph invocation
        """
        from langchain_core.messages import RemoveMessage

        # Get sequence numbers of trimmed messages
        trimmed_seq_nums = {
            msg.sequence_number for msg in trimmed_messages
            if msg.sequence_number is not None
        }

        if not trimmed_seq_nums:
            return []

        app_logger.debug(f"Looking for {len(trimmed_seq_nums)} sequence numbers in checkpoint: {sorted(trimmed_seq_nums)}")

        # Find matching messages in checkpoint by sequence number
        remove_messages = []
        for ckpt_msg in checkpoint_messages:
            if hasattr(ckpt_msg, 'metadata') and ckpt_msg.metadata:
                seq = ckpt_msg.metadata.get('seq')
                if seq in trimmed_seq_nums:
                    remove_messages.append(RemoveMessage(id=ckpt_msg.id))
                    app_logger.debug(f"Created RemoveMessage for seq {seq} (id: {ckpt_msg.id})")

        if len(remove_messages) != len(trimmed_seq_nums):
            app_logger.warning(
                f"Mismatch: wanted to remove {len(trimmed_seq_nums)} messages "
                f"but only found {len(remove_messages)} in checkpoint"
            )

        return remove_messages

    async def append_message(
        self,
        conversation_id: str,
        message: ConversationMessage
    ) -> Optional[List[ConversationMessage]]:
        """
        Save a message to the database and update cache with trimming.

        Args:
            conversation_id: Conversation ID
            message: Message to save

        Returns:
            None if no trimming occurred, or list of trimmed ConversationMessage objects
        """
        # Get next sequence number and assign to message
        seq_num = await agent_conversations_dao.get_next_sequence_number(conversation_id)
        message.sequence_number = seq_num

        # Save to DB
        db_data = message.to_db_format()
        await agent_conversations_dao.add_message(
            conversation_id=conversation_id,
            sequence_number=seq_num,
            role=db_data["role"],
            content=db_data["content"],
            metadata=db_data["metadata"]
        )

        # Update cache with trimming instead of invalidating
        cached = self._cache.get(conversation_id)

        if cached is None:
            # No cache - just invalidate and let next load handle trimming
            self._cache.invalidate(conversation_id)
            return None

        # We have cached messages - append new message and check for trimming
        cached_messages = list(cached.messages)
        cached_messages.append(message)

        # Scan from newest to oldest to find trim point
        total_tokens = 0
        keep_from = 0  # Index to start keeping from (0 = keep all)

        for i in range(len(cached_messages) - 1, -1, -1):
            msg = cached_messages[i]
            msg_tokens = self._estimate_tokens(msg.content)
            if msg.metadata:
                msg_tokens += self._estimate_tokens(json.dumps(msg.metadata))

            if total_tokens + msg_tokens > self.max_tokens:
                keep_from = i + 1
                break

            total_tokens += msg_tokens

        # Apply tool call/response pairing
        if keep_from > 0 and keep_from < len(cached_messages):
            first_keeping = cached_messages[keep_from]

            # If first kept message is a tool response, include its assistant
            if first_keeping.role == MessageRole.TOOL and first_keeping.tool_call_id:
                for j in range(keep_from - 1, -1, -1):
                    candidate = cached_messages[j]
                    if candidate.role == MessageRole.ASSISTANT and candidate.tool_calls:
                        tool_call_ids = [tc.get("id") for tc in candidate.tool_calls if tc.get("id")]
                        if first_keeping.tool_call_id in tool_call_ids:
                            keep_from = j
                            app_logger.debug(
                                f"Including assistant message (seq {candidate.sequence_number}) "
                                f"to avoid orphaning tool response"
                            )
                            break

            # If last trimmed message is assistant with tool calls, check if responses are kept
            if keep_from > 0:
                last_trimming = cached_messages[keep_from - 1]
                if last_trimming.role == MessageRole.ASSISTANT and last_trimming.tool_calls:
                    tool_call_ids = [tc.get("id") for tc in last_trimming.tool_calls if tc.get("id")]
                    responses_in_keeping = any(
                        msg.role == MessageRole.TOOL and msg.tool_call_id in tool_call_ids
                        for msg in cached_messages[keep_from:]
                    )
                    if responses_in_keeping:
                        keep_from -= 1
                        app_logger.debug(
                            f"Keeping assistant with tool calls (seq {last_trimming.sequence_number}) "
                            f"because its responses are still in conversation"
                        )

        # Get trimmed messages if any
        trimmed_messages = None
        if keep_from > 0:
            trimmed_messages = cached_messages[:keep_from]
            trimmed_seq_nums = [m.sequence_number for m in trimmed_messages if m.sequence_number]
            app_logger.info(f"Trimmed {len(trimmed_messages)} messages from conversation: {trimmed_seq_nums}")

        # Update cache with kept messages
        kept_messages = cached_messages[keep_from:]
        self._cache.set(conversation_id, kept_messages, total_tokens)

        return trimmed_messages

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

    async def list_conversations(
        self,
        user_id: str,
        company_id: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        List conversations for user, optionally filtered by company.

        Args:
            user_id: User ID
            company_id: Optional company ID to filter by
            limit: Max conversations to return

        Returns:
            List of conversation dicts with metadata
        """
        return await agent_conversations_dao.list_conversations(
            user_id=user_id,
            agent_type=self.agent_type,
            company_id=company_id,
            limit=limit
        )

    async def update_title(
        self,
        conversation_id: str,
        user_id: str,
        title: str
    ) -> bool:
        """
        Update conversation title.

        Args:
            conversation_id: Conversation ID
            user_id: User ID (for security validation)
            title: New title

        Returns:
            True if updated, False if not found
        """
        self._cache.invalidate(conversation_id)
        return await agent_conversations_dao.update_title(
            conversation_id=conversation_id,
            user_id=user_id,
            title=title
        )


# Singleton instance for company expert agent
company_expert_conversation_manager = ConversationManager(
    agent_type="company_expert",
    max_tokens=8000
)
