"""Company Expert Agent - LangGraph Implementation

A LangGraph agent that helps users research companies, find jobs,
contacts, and create outreach strategies.

Architecture:
    START → agent_node (ChatOpenAI) → tools_condition → tools_node → agent_node → END

The tools_node supports human-in-the-loop approval for sensitive operations
(like enriching contacts which costs Apollo credits).
"""
import json
from typing import (
    Annotated,
    Any,
    AsyncGenerator,
    Dict,
    List,
    Optional,
    Sequence,
    TypedDict,
)

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import interrupt

from melting.agents.agent_base import (
    execute_agent_node,
)
from melting.agents.agent_base import (
    generate_welcome_message_sse as shared_welcome_sse,
)
from melting.agents.agent_prompt import execute_agent_prompt
from melting.agents.company_expert_tools import get_company_expert_tools
from melting.agents.conversation_manager import (
    ConversationManager,
    company_expert_conversation_manager,
)
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# State Definition
# =============================================================================

class CompanyExpertState(TypedDict):
    """State for the company expert agent"""
    messages: Annotated[Sequence[BaseMessage], add_messages]  # Messages accumulate with add_messages reducer
    company_context: Optional[Dict[str, Any]]
    conversation_id: Optional[str]  # For tool approval tracking


# =============================================================================
# Agent Node
# =============================================================================

def create_agent_node(
    tools: List,
    company_context: Optional[Dict[str, Any]] = None
):
    """
    Create the agent node that uses shared execute_agent_node.

    Args:
        tools: List of tools to bind to LLM
        company_context: Optional company context to inject into prompt

    Returns:
        Async agent node function for LangGraph
    """
    async def agent_node(state: CompanyExpertState) -> CompanyExpertState:
        return await execute_agent_node(
            state=state,
            tools=tools,
            system_prompt_filename="company_expert_system_prompt.md",
            context_label="COMPANY_EXPERT",
            calling_module_file=__file__,
            context=company_context
        )

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================

def create_company_expert_graph(
    tools: List[BaseTool],
    company_context: Optional[Dict[str, Any]] = None
) -> StateGraph:
    """
    Create the LangGraph graph for the company expert agent.

    Uses manual graph construction to support human-in-the-loop approval
    for sensitive tools (like enrich_contacts which costs credits).

    Args:
        tools: List of tools to use (passed from execute_agent_prompt)
        company_context: Optional company context to inject into system prompt

    Returns:
        Uncompiled StateGraph (execute_agent_prompt will compile with checkpointer)
    """
    from melting.agents.tool_approval import get_tool_approval_guard

    # Create graph
    graph = StateGraph(CompanyExpertState)

    # Get approval guard
    approval_guard = get_tool_approval_guard()

    # Create base tool node
    base_tool_node = ToolNode(tools)

    async def tool_node(state: CompanyExpertState):
        """
        Approval-aware tool execution node.

        Checks if any tools require approval before execution.
        If approval is required, interrupts execution and waits for user response.
        """
        # Check if any pending tool calls require approval
        messages = state.get("messages", [])  # noqa: ignore principle linter - LangGraph state
        if not messages:
            return await base_tool_node.ainvoke(state)

        last_message = messages[-1]

        # Only check for approval if the last message has tool_calls
        if not isinstance(last_message, AIMessage) or not last_message.tool_calls:
            return await base_tool_node.ainvoke(state)

        # Check each tool call for approval requirements
        for tool_call in last_message.tool_calls:
            tool_name = tool_call.get("name")
            if not tool_name:
                continue

            # Check if this tool requires approval
            if not approval_guard.requires_approval(tool_name):
                continue

            tool_args = tool_call.get("args", {})  # noqa: ignore principle linter - LangChain tool call
            app_logger.info(f"Tool '{tool_name}' requires human approval")

            # Need approval - create interrupt request
            conversation_id = state.get("conversation_id")

            approval_request = approval_guard.create_approval_request(
                tool_name=tool_name,
                tool_args=tool_args,
                conversation_id=conversation_id
            )

            app_logger.info(
                f"Created approval request {approval_request['interrupt_id']} "
                f"for tool '{tool_name}' in conversation {conversation_id}"
            )

            # Interrupt execution and wait for user response
            # On first call: This pauses the graph and sends approval_request to UI
            # On resume with Command(resume=approval_result): interrupt() returns approval_result
            app_logger.info(f"Interrupting for approval: {approval_request['interrupt_id']}")
            approval_response = interrupt(approval_request)

            # This code only runs AFTER resume - approval_response contains the user's decision
            approved = approval_response.get("approved", False)  # noqa: ignore principle linter - safe default (missing = rejected)
            app_logger.info(f"Received approval response: approved={approved}")

            if not approved:
                # User rejected - return rejection message instead of executing
                tool_id = tool_call.get("id", "unknown")  # noqa: ignore principle linter - LangChain tool call
                user_comment = approval_response.get("user_comment")

                rejection_message = (
                    f"OPERATION REJECTED: The user rejected the {tool_name} operation. "
                    f"Do NOT retry this operation. Accept the user's decision and ask what they would like to do instead."
                )

                if user_comment:
                    rejection_message += f"\n\nUser's reason: {user_comment}"

                rejection_msg = ToolMessage(
                    content=json.dumps({
                        "status": "failed",
                        "reason": "user_rejected",
                        "message": rejection_message,
                        "user_comment": user_comment
                    }),
                    tool_call_id=tool_id
                )

                new_state = dict(state)
                new_state["messages"] = list(messages) + [rejection_msg]

                app_logger.info(f"Tool '{tool_name}' rejected by user")
                return new_state

            # Approved - proceed with tool execution
            app_logger.info(f"Tool '{tool_name}' approved by user - proceeding with execution")

        # No approval needed or all approvals granted - execute tools
        return await base_tool_node.ainvoke(state)

    # Add nodes
    agent_node = create_agent_node(tools, company_context)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)

    # Add edges
    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            END: END
        }
    )
    graph.add_edge("tools", "agent")

    return graph  # Return uncompiled - execute_agent_prompt will compile with checkpointer


# =============================================================================
# Execution with Streaming
# =============================================================================

async def execute_company_expert_prompt(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None,
    company_id: Optional[str] = None,
    manager: Optional[ConversationManager] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute a prompt with the company expert agent with SSE streaming.

    Uses the shared execute_agent_prompt for checkpointing and session management.
    Fetches company and user context internally.

    Args:
        prompt: User's prompt
        user_id: User ID
        conversation_id: Optional existing conversation ID
        company_id: Optional company ID to load context for
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events:
        - {"event": "token", "data": {"content": "..."}}
        - {"event": "tool_calls", "data": {"tool_calls": [...]}}
        - {"event": "tool_result", "data": {"tool": "...", "content": "...", "status": "..."}}
        - {"event": "complete", "data": {"conversation_id": "...", "content": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    from melting.core.companies.company_manager import company_manager
    from melting.core.users.user_manager import user_manager

    if manager is None:
        manager = company_expert_conversation_manager

    # Fetch company context if company_id provided
    company_context = None
    if company_id:
        company_context = await company_manager.get_company(company_id)

    # Fetch user context (resume, preferences)
    user_context = await user_manager.get_user_context(user_id)

    # Get or create conversation
    conv_id, _ = await manager.get_or_create_conversation(
        user_id=user_id,
        conversation_id=conversation_id,
        company_id=company_id
    )

    # Get tools
    tools = get_company_expert_tools()

    # Build combined context for prompt injection
    combined_context = {
        "company": company_context,
        "user": user_context
    }

    # Create graph factory that captures context
    def create_graph(tools_param: List[BaseTool]) -> StateGraph:
        return create_company_expert_graph(tools_param, combined_context)

    # Use shared execute_agent_prompt with checkpointing
    async for event in execute_agent_prompt(
        prompt=prompt,
        tools=tools,
        conversation_manager=manager,
        create_graph_func=create_graph,
        agent_type="company_expert",
        conversation_id=conv_id,
        user_id=user_id,
        context=combined_context,
    ):
        yield event


# =============================================================================
# Welcome Message Generation
# =============================================================================

def _get_welcome_prompt(company_context: Optional[Dict[str, Any]] = None) -> str:
    """
    Get the welcome message prompt for company expert.

    Args:
        company_context: Optional company context to personalize welcome

    Returns:
        System prompt string for generating welcome message
    """
    base_prompt = """Generate a brief, friendly welcome message for the Company Expert Agent on melting.io.

The message should:
- Be warm and welcoming
- Briefly mention you can help find jobs, contacts, and research companies
- Be 2-3 sentences maximum
- End with an invitation to ask about a company

Guidelines:
- NO markdown formatting, headers, or bullet points
- NO detailed capability lists
- NO emojis

Example output: "Welcome! I'm the Company Expert and I can help you research companies, find job opportunities, and discover key contacts. What company would you like to explore today?" """

    if company_context:
        company_name = company_context.get('name', 'a company')  # noqa: ignore principle linter - prompt fallback
        base_prompt += f"""

The user is researching {company_name}.
Acknowledge this and offer to help with that specific company."""

    return base_prompt


async def generate_welcome_message_sse(
    conversation_id: str,
    user_id: str,
    company_context: Optional[Dict[str, Any]] = None,
    manager: Optional[ConversationManager] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Generate welcome message via direct LLM call (NOT the agent).

    This bypasses the LangGraph agent because:
    1. Welcome messages don't need tools
    2. Agent would route to END immediately with no user prompt

    Args:
        conversation_id: The conversation to save the welcome to
        user_id: User ID for context
        company_context: Optional company being researched
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events: token, final_message, complete, error
    """
    if manager is None:
        manager = company_expert_conversation_manager

    # Get the welcome prompt
    system_prompt = _get_welcome_prompt(company_context)

    # Use shared welcome message generator
    async for event in shared_welcome_sse(
        conversation_id,
        "company_expert",
        manager,
        system_prompt,
        "COMPANY_EXPERT_WELCOME"
    ):
        yield event
