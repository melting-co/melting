"""Module tests for Profile Agent Tools

Tests all agent tools in isolation with mocked modules.
Each tool should return {"status": "success"} or {"status": "failed"}.

NOTE: The tools use local imports inside function bodies, so we patch
the full module path (e.g., 'melting.core.users.user_manager.user_manager')
"""
import pytest
from unittest.mock import AsyncMock, patch

from melting.agents.profile_agent_tools import (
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
    get_profile_agent_tools,
)
from melting.core.exceptions import ValidationException
from melting.core.users.profile_models import UserProfile


# =============================================================================
# get_profile Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_profile_success():
    """Test get_profile returns profile on success"""
    mock_profile = {
        "summary": "Experienced engineer",
        "function": "engineering",
        "seniority": "senior",
        "skills": [{"name": "Python", "proficiency": "expert"}],
        "passions": [],
        "goals": [],
        "values": []
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.get_ai_profile', new_callable=AsyncMock) as mock_get:
            mock_uid.return_value = "user-123"
            mock_get.return_value = mock_profile

            result = await get_profile.ainvoke({})

            assert result["status"] == "success"
            assert result["data"]["profile"]["summary"] == "Experienced engineer"
            mock_get.assert_called_once_with("user-123")


@pytest.mark.asyncio
async def test_get_profile_none():
    """Test get_profile returns None when no profile exists"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.get_ai_profile', new_callable=AsyncMock) as mock_get:
            mock_uid.return_value = "user-123"
            mock_get.return_value = None

            result = await get_profile.ainvoke({})

            assert result["status"] == "success"
            assert result["data"]["profile"] is None


@pytest.mark.asyncio
async def test_get_profile_error():
    """Test get_profile returns failed on error"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.get_ai_profile', new_callable=AsyncMock) as mock_get:
            mock_uid.return_value = "user-123"
            mock_get.side_effect = Exception("Database error")

            result = await get_profile.ainvoke({})

            assert result["status"] == "failed"
            assert "Failed to get profile" in result["message"]


# =============================================================================
# update_profile Tests
# =============================================================================

@pytest.mark.asyncio
async def test_update_profile_success():
    """Test update_profile updates fields on success"""
    mock_profile = UserProfile(
        summary="I am a senior software engineer with 8 years experience.",
        function="engineering",
        seniority="senior",
        years_experience=8,
        years_in_function=6,
        remote_preference="hybrid"
    )

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_ai_profile', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.return_value = mock_profile

            result = await update_profile.ainvoke({
                "updates": {"function": "engineering", "seniority": "senior"}
            })

            assert result["status"] == "success"
            assert "function" in result["message"]
            assert "seniority" in result["message"]


@pytest.mark.asyncio
async def test_update_profile_validation_error():
    """Test update_profile returns failed on validation error"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_ai_profile', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.side_effect = ValidationException("No profile exists")

            result = await update_profile.ainvoke({
                "updates": {"function": "engineering"}
            })

            assert result["status"] == "failed"
            assert "No profile exists" in result["message"]


# =============================================================================
# add_skill Tests
# =============================================================================

@pytest.mark.asyncio
async def test_add_skill_success():
    """Test add_skill adds skill on success"""
    mock_result = {
        "skill": {
            "name": "Python",
            "proficiency": "expert",
            "description": "Built distributed systems",
            "years": 8
        }
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_skill', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_skill.ainvoke({
                "name": "Python",
                "proficiency": "expert",
                "description": "Built distributed systems",
                "years": 8
            })

            assert result["status"] == "success"
            assert "Python" in result["message"]
            assert "expert" in result["message"]
            mock_add.assert_called_once_with(
                "user-123", "Python", "expert", "Built distributed systems", 8
            )


@pytest.mark.asyncio
async def test_add_skill_without_years():
    """Test add_skill works without years parameter"""
    mock_result = {"skill": {"name": "Go", "proficiency": "intermediate"}}

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_skill', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_skill.ainvoke({
                "name": "Go",
                "proficiency": "intermediate",
                "description": "Learning Go for backend services"
            })

            assert result["status"] == "success"
            mock_add.assert_called_once_with(
                "user-123", "Go", "intermediate", "Learning Go for backend services", None
            )


@pytest.mark.asyncio
async def test_add_skill_validation_error():
    """Test add_skill returns failed on validation error"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_skill', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.side_effect = ValidationException("Skill already exists")

            result = await add_skill.ainvoke({
                "name": "Python",
                "proficiency": "expert",
                "description": "Duplicate skill"
            })

            assert result["status"] == "failed"
            assert "already exists" in result["message"]


# =============================================================================
# update_skill Tests
# =============================================================================

@pytest.mark.asyncio
async def test_update_skill_success():
    """Test update_skill updates skill on success"""
    mock_result = {
        "skill": {"name": "Python", "proficiency": "expert", "years": 10}
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_skill', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.return_value = mock_result

            result = await update_skill.ainvoke({
                "name": "Python",
                "updates": {"proficiency": "expert", "years": 10}
            })

            assert result["status"] == "success"
            assert "Python" in result["message"]


@pytest.mark.asyncio
async def test_update_skill_not_found():
    """Test update_skill returns failed when skill not found"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_skill', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.side_effect = ValidationException("Skill 'Rust' not found")

            result = await update_skill.ainvoke({
                "name": "Rust",
                "updates": {"proficiency": "intermediate"}
            })

            assert result["status"] == "failed"
            assert "not found" in result["message"]


# =============================================================================
# remove_skill Tests
# =============================================================================

@pytest.mark.asyncio
async def test_remove_skill_success():
    """Test remove_skill removes skill on success"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.remove_skill', new_callable=AsyncMock) as mock_remove:
            mock_uid.return_value = "user-123"
            mock_remove.return_value = None

            result = await remove_skill.ainvoke({"name": "Python"})

            assert result["status"] == "success"
            assert "Python" in result["message"]
            mock_remove.assert_called_once_with("user-123", "Python")


@pytest.mark.asyncio
async def test_remove_skill_not_found():
    """Test remove_skill returns failed when skill not found"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.remove_skill', new_callable=AsyncMock) as mock_remove:
            mock_uid.return_value = "user-123"
            mock_remove.side_effect = ValidationException("Skill not found")

            result = await remove_skill.ainvoke({"name": "NonexistentSkill"})

            assert result["status"] == "failed"


# =============================================================================
# add_passion Tests
# =============================================================================

@pytest.mark.asyncio
async def test_add_passion_success():
    """Test add_passion adds passion on success"""
    mock_result = {
        "passion": {
            "topic": "AI Agents",
            "description": "Building autonomous AI systems"
        }
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_passion', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_passion.ainvoke({
                "topic": "AI Agents",
                "description": "Building autonomous AI systems"
            })

            assert result["status"] == "success"
            assert "AI Agents" in result["message"]


@pytest.mark.asyncio
async def test_add_passion_validation_error():
    """Test add_passion returns failed on validation error"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_passion', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.side_effect = ValidationException("No profile exists")

            result = await add_passion.ainvoke({
                "topic": "AI",
                "description": "AI research"
            })

            assert result["status"] == "failed"


# =============================================================================
# remove_passion Tests
# =============================================================================

@pytest.mark.asyncio
async def test_remove_passion_success():
    """Test remove_passion removes passion on success"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.remove_passion', new_callable=AsyncMock) as mock_remove:
            mock_uid.return_value = "user-123"
            mock_remove.return_value = None

            result = await remove_passion.ainvoke({"topic": "AI Agents"})

            assert result["status"] == "success"
            assert "AI Agents" in result["message"]


# =============================================================================
# add_goal Tests
# =============================================================================

@pytest.mark.asyncio
async def test_add_goal_success():
    """Test add_goal adds goal on success"""
    mock_result = {
        "goal": {
            "goal": "Join an AI startup",
            "timeframe": "short_term",
            "description": "Looking for founding engineer role"
        }
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_goal', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_goal.ainvoke({
                "goal": "Join an AI startup",
                "timeframe": "short_term",
                "description": "Looking for founding engineer role"
            })

            assert result["status"] == "success"
            assert "Join an AI startup" in result["message"]


@pytest.mark.asyncio
async def test_add_goal_without_optional_fields():
    """Test add_goal works without timeframe and description"""
    mock_result = {"goal": {"goal": "Become a tech lead"}}

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_goal', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_goal.ainvoke({"goal": "Become a tech lead"})

            assert result["status"] == "success"
            mock_add.assert_called_once_with("user-123", "Become a tech lead", None, None)


# =============================================================================
# remove_goal Tests
# =============================================================================

@pytest.mark.asyncio
async def test_remove_goal_success():
    """Test remove_goal removes goal on success"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.remove_goal', new_callable=AsyncMock) as mock_remove:
            mock_uid.return_value = "user-123"
            mock_remove.return_value = None

            result = await remove_goal.ainvoke({"goal": "Join an AI startup"})

            assert result["status"] == "success"


# =============================================================================
# add_value Tests
# =============================================================================

@pytest.mark.asyncio
async def test_add_value_success():
    """Test add_value adds value on success"""
    mock_result = {
        "value": {
            "value": "Ownership",
            "description": "I want to own problems end-to-end"
        }
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.add_value', new_callable=AsyncMock) as mock_add:
            mock_uid.return_value = "user-123"
            mock_add.return_value = mock_result

            result = await add_value.ainvoke({
                "value": "Ownership",
                "description": "I want to own problems end-to-end"
            })

            assert result["status"] == "success"
            assert "Ownership" in result["message"]


# =============================================================================
# remove_value Tests
# =============================================================================

@pytest.mark.asyncio
async def test_remove_value_success():
    """Test remove_value removes value on success"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.remove_value', new_callable=AsyncMock) as mock_remove:
            mock_uid.return_value = "user-123"
            mock_remove.return_value = None

            result = await remove_value.ainvoke({"value": "Ownership"})

            assert result["status"] == "success"


# =============================================================================
# update_summary Tests
# =============================================================================

@pytest.mark.asyncio
async def test_update_summary_success():
    """Test update_summary updates summary on success"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_summary', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.return_value = None

            summary = "I'm a backend engineer who loves distributed systems."
            result = await update_summary.ainvoke({"summary": summary})

            assert result["status"] == "success"
            assert result["data"]["summary"] == summary
            mock_update.assert_called_once_with("user-123", summary)


@pytest.mark.asyncio
async def test_update_summary_validation_error():
    """Test update_summary returns failed when no profile exists"""
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.users.user_manager.user_manager.update_summary', new_callable=AsyncMock) as mock_update:
            mock_uid.return_value = "user-123"
            mock_update.side_effect = ValidationException("No profile exists")

            result = await update_summary.ainvoke({"summary": "New summary"})

            assert result["status"] == "failed"


# =============================================================================
# Tool Registry Tests
# =============================================================================

def test_get_profile_agent_tools():
    """Test that tool list is returned correctly"""
    tools = get_profile_agent_tools()

    assert len(tools) == 12

    tool_names = [t.name for t in tools]
    assert "get_profile" in tool_names
    assert "update_profile" in tool_names
    assert "add_skill" in tool_names
    assert "update_skill" in tool_names
    assert "remove_skill" in tool_names
    assert "add_passion" in tool_names
    assert "remove_passion" in tool_names
    assert "add_goal" in tool_names
    assert "remove_goal" in tool_names
    assert "add_value" in tool_names
    assert "remove_value" in tool_names
    assert "update_summary" in tool_names
