"""Tools for the Profile Agent

Each tool wraps user_manager methods and follows the tool response convention:
- Success: {"status": "success", "data": {...}, "message": "..."}
- Failure: {"status": "failed", "message": "..."}

All tools delegate to user_manager - they do NOT access the DAO directly.
This ensures business logic and validation is consistent.
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# Input Schemas
# =============================================================================


class UpdateProfileInput(BaseModel):
    """Input schema for update_profile tool"""
    updates: Dict[str, Any] = Field(
        description="Dictionary of fields to update. Valid fields: "
        "function (engineering, product, design, data, etc.), "
        "seniority (entry, mid, senior, staff, principal, manager, director, vp, c_level), "
        "current_title (string), target_titles (list of strings), "
        "years_experience (int), years_in_function (int), "
        "industries (list of strings), "
        "preferred_stages (list: seed, series_a, series_b, growth, public), "
        "preferred_sizes (list: 1-10, 11-50, 51-200, 201-1000, 1000+), "
        "preferred_industries (list of strings), "
        "min_salary (int), "
        "remote_preference (remote, hybrid, onsite, flexible), "
        "locations (list of strings)"
    )


class AddSkillInput(BaseModel):
    """Input schema for add_skill tool"""
    name: str = Field(description="Skill name (e.g., 'Python', 'System Design', 'Team Leadership')")
    proficiency: str = Field(description="One of: expert, advanced, intermediate, learning")
    description: str = Field(
        description="Detailed description of experience with this skill. "
        "Include concrete examples, scale, and impact."
    )
    years: Optional[int] = Field(default=None, description="Years of experience with this skill")


class UpdateSkillInput(BaseModel):
    """Input schema for update_skill tool"""
    name: str = Field(description="Name of the skill to update")
    updates: Dict[str, Any] = Field(
        description="Fields to update. Can include: "
        "proficiency (expert, advanced, intermediate, learning), "
        "description (text), years (int)"
    )


class RemoveSkillInput(BaseModel):
    """Input schema for remove_skill tool"""
    name: str = Field(description="Name of the skill to remove")


class AddPassionInput(BaseModel):
    """Input schema for add_passion tool"""
    topic: str = Field(description="Short topic name (e.g., 'AI Agents', 'Developer Tooling', 'Open Source')")
    description: str = Field(
        description="Why they care and what they're doing. "
        "Should convey genuine enthusiasm and specific activities."
    )


class RemovePassionInput(BaseModel):
    """Input schema for remove_passion tool"""
    topic: str = Field(description="Topic of the passion to remove")


class AddGoalInput(BaseModel):
    """Input schema for add_goal tool"""
    goal: str = Field(description="Short goal statement (e.g., 'Join an AI-native startup as founding engineer')")
    timeframe: Optional[str] = Field(
        default=None,
        description="One of: short_term, mid_term, long_term"
    )
    description: Optional[str] = Field(default=None, description="Additional context about why or how")


class RemoveGoalInput(BaseModel):
    """Input schema for remove_goal tool"""
    goal: str = Field(description="Goal statement to remove")


class AddValueInput(BaseModel):
    """Input schema for add_value tool"""
    value: str = Field(description="Short value name (e.g., 'Ownership', 'Autonomy', 'Impact', 'Learning')")
    description: str = Field(description="What this value means to them and why it matters")


class RemoveValueInput(BaseModel):
    """Input schema for remove_value tool"""
    value: str = Field(description="Value name to remove")


class UpdateSummaryInput(BaseModel):
    """Input schema for update_summary tool"""
    summary: str = Field(
        description="The new summary text (2-3 paragraphs). "
        "Should cover: background, expertise, what makes them unique, what they're looking for. "
        "Write in first person. Be specific and compelling."
    )


# =============================================================================
# Tools
# =============================================================================


@tool("get_profile")
async def get_profile() -> Dict[str, Any]:
    """
    Get the user's current AI profile.

    Returns the full AI profile including summary, skills, passions, goals, values,
    and all preferences. Use this to understand what the user has before making changes.

    Returns:
        The user's AI profile as a dictionary, or None if no profile exists.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        profile = await user_manager.get_ai_profile(user_id)
        return {"status": "success", "data": {"profile": profile}}
    except Exception as e:
        app_logger.error(f"get_profile failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to get profile"}


@tool("update_profile", args_schema=UpdateProfileInput)
async def update_profile(updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Update specific fields in the user's AI profile.

    Use this for updating simple fields like function, seniority, remote_preference, etc.
    For adding skills, passions, goals, or values, use the specific add_* tools instead.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        profile = await user_manager.update_ai_profile(user_id, updates)
        return {
            "status": "success",
            "message": f"Updated fields: {', '.join(updates.keys())}",
            "data": {"profile": profile.model_dump()},
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"update_profile failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to update profile"}


@tool("add_skill", args_schema=AddSkillInput)
async def add_skill(
    name: str,
    proficiency: str,
    description: str,
    years: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Add a new skill to the user's profile.

    Write detailed descriptions that include:
    - Concrete examples of projects or systems built
    - Scale and impact where relevant (users, requests, revenue)
    - Specific technologies and patterns used
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        result = await user_manager.add_skill(user_id, name, proficiency, description, years)
        return {
            "status": "success",
            "message": f"Added skill: {name} ({proficiency})",
            "data": result,
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"add_skill failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to add skill"}


@tool("update_skill", args_schema=UpdateSkillInput)
async def update_skill(
    name: str,
    updates: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Update an existing skill in the user's profile.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        result = await user_manager.update_skill(user_id, name, updates)
        return {
            "status": "success",
            "message": f"Updated skill: {name}",
            "data": result,
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"update_skill failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to update skill"}


@tool("remove_skill", args_schema=RemoveSkillInput)
async def remove_skill(name: str) -> Dict[str, Any]:
    """
    Remove a skill from the user's profile.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        await user_manager.remove_skill(user_id, name)
        return {"status": "success", "message": f"Removed skill: {name}"}
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"remove_skill failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to remove skill"}


@tool("add_passion", args_schema=AddPassionInput)
async def add_passion(
    topic: str,
    description: str,
) -> Dict[str, Any]:
    """
    Add a new passion/obsession to the user's profile.

    Passions are things the user is deeply invested in and spends significant
    time working on outside of their day job.

    Write descriptions that convey genuine enthusiasm and specific activities.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        result = await user_manager.add_passion(user_id, topic, description)
        return {
            "status": "success",
            "message": f"Added passion: {topic}",
            "data": result,
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"add_passion failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to add passion"}


@tool("remove_passion", args_schema=RemovePassionInput)
async def remove_passion(topic: str) -> Dict[str, Any]:
    """
    Remove a passion from the user's profile.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        await user_manager.remove_passion(user_id, topic)
        return {"status": "success", "message": f"Removed passion: {topic}"}
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"remove_passion failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to remove passion"}


@tool("add_goal", args_schema=AddGoalInput)
async def add_goal(
    goal: str,
    timeframe: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Add a new career goal to the user's profile.

    Goals should be specific and actionable. Include timeframe when relevant.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        result = await user_manager.add_goal(user_id, goal, timeframe, description)
        return {
            "status": "success",
            "message": f"Added goal: {goal}",
            "data": result,
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"add_goal failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to add goal"}


@tool("remove_goal", args_schema=RemoveGoalInput)
async def remove_goal(goal: str) -> Dict[str, Any]:
    """
    Remove a goal from the user's profile.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        await user_manager.remove_goal(user_id, goal)
        return {"status": "success", "message": f"Removed goal: {goal}"}
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"remove_goal failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to remove goal"}


@tool("add_value", args_schema=AddValueInput)
async def add_value(
    value: str,
    description: str,
) -> Dict[str, Any]:
    """
    Add a new work value to the user's profile.

    Values are what matters to the user in their work environment and culture.
    Write descriptions that explain what this value means to them personally.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        result = await user_manager.add_value(user_id, value, description)
        return {
            "status": "success",
            "message": f"Added value: {value}",
            "data": result,
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"add_value failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to add value"}


@tool("remove_value", args_schema=RemoveValueInput)
async def remove_value(value: str) -> Dict[str, Any]:
    """
    Remove a value from the user's profile.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        await user_manager.remove_value(user_id, value)
        return {"status": "success", "message": f"Removed value: {value}"}
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"remove_value failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to remove value"}


@tool("update_summary", args_schema=UpdateSummaryInput)
async def update_summary(summary: str) -> Dict[str, Any]:
    """
    Update the user's professional summary.

    The summary should be 2-3 paragraphs covering:
    - Their background and career journey
    - Key expertise and what makes them unique
    - What they're looking for in their next role
    - Their working style and what environments they thrive in

    Write in first person. Be specific and compelling.
    """
    from melting.core.auth.user_context import get_current_user_id
    from melting.core.users.user_manager import user_manager

    try:
        user_id = get_current_user_id()
        await user_manager.update_summary(user_id, summary)
        return {
            "status": "success",
            "message": "Updated professional summary",
            "data": {"summary": summary},
        }
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"update_summary failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Failed to update summary"}


# =============================================================================
# Tool Registry
# =============================================================================


def get_profile_agent_tools() -> List:
    """Get all tools for the Profile Agent."""
    return [
        get_profile,
        update_profile,
        add_skill,
        update_skill,
        remove_skill,
        add_passion,
        remove_passion,
        add_goal,
        remove_goal,
        add_value,
        remove_value,
        update_summary,
    ]
