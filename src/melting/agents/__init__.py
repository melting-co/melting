"""
Melting.io Agents Module

Contains AI agents built with LangGraph for various tasks:
- Company Expert Agent: Research companies, find jobs, contacts, and create outreach strategies
"""

from .conversation_manager import (
    ConversationManager,
    ConversationMessage,
    MessageRole,
    company_expert_conversation_manager,
)

__all__ = [
    "ConversationManager",
    "ConversationMessage",
    "MessageRole",
    "company_expert_conversation_manager",
]
