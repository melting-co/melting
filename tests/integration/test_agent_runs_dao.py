"""
Tests for AgentRunsDAO

Tests agent run CRUD, status machine transitions, concurrency control,
and user isolation.
"""
import pytest

from melting.core.dao.agent_runs_dao import agent_runs_dao
from melting.core.dao.chat_sessions_dao import chat_sessions_dao
from melting.core.exceptions import ValidationException


class TestAgentRunCreate:
    """Tests for creating agent runs."""

    @pytest.mark.asyncio
    async def test_create_chat_run(self, test_user):
        """Create a basic chat run with required fields."""
        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="chat",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
        )

        assert run.id is not None
        assert run.user_id == test_user.id
        assert run.type == "chat"
        assert run.model == "claude-sonnet-4-6"
        assert run.status == "running"
        assert run.session_id is None
        assert run.company_id is None

    @pytest.mark.asyncio
    async def test_create_run_with_session(self, test_user):
        """Create run linked to a chat session."""
        session = await chat_sessions_dao.create(
            user_id=test_user.id, model="claude-sonnet-4-6"
        )

        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="chat",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
            session_id=session.id,
        )

        assert run.session_id == session.id

    @pytest.mark.asyncio
    async def test_create_workflow_run(self, test_user, test_company):
        """Create a workflow run with params."""
        params = {"target_role": "Engineer", "max_applications": 10}

        run = await agent_runs_dao.create(
            user_id=test_user.id,
            type="workflow",
            model="claude-sonnet-4-6",
            concurrency_limit=5,
            company_id=test_company.id,
            workflow_name="apply_to_jobs",
            workflow_params=params,
        )

        assert run.type == "workflow"
        assert run.company_id == test_company.id
        assert run.workflow_name == "apply_to_jobs"
        assert run.workflow_params == params


class TestAgentRunGetById:
    """Tests for fetching agent runs by ID."""

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_user):
        """Fetch run by ID for the correct user."""
        created = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )

        fetched = await agent_runs_dao.get_by_id(created.id, test_user.id)

        assert fetched is not None
        assert fetched.id == created.id

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, test_user):
        """Non-existent run returns None."""
        result = await agent_runs_dao.get_by_id(
            "00000000-0000-0000-0000-000000000000", test_user.id
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_id_wrong_user_returns_none(self, test_user, second_user):
        """Run owned by another user returns None (user isolation)."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )

        result = await agent_runs_dao.get_by_id(run.id, second_user.id)

        assert result is None


class TestAgentRunUpdateStatus:
    """Tests for status transitions."""

    @pytest.mark.asyncio
    async def test_valid_transition_running_to_completed(self, test_user):
        """Transition from running to completed succeeds."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        updated = await agent_runs_dao.update_status(run.id, "completed")

        assert updated.status == "completed"

    @pytest.mark.asyncio
    async def test_valid_transition_running_to_review_pending(self, test_user):
        """Transition from running to review_pending succeeds."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        updated = await agent_runs_dao.update_status(run.id, "review_pending")

        assert updated.status == "review_pending"

    @pytest.mark.asyncio
    async def test_invalid_transition_completed_to_running_raises(self, test_user):
        """Completed → running is not a valid transition (terminal state)."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "completed")

        with pytest.raises(ValidationException):
            await agent_runs_dao.update_status(run.id, "running")

    @pytest.mark.asyncio
    async def test_invalid_transition_failed_is_terminal(self, test_user):
        """Failed is a terminal state — no transitions out."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "failed")

        with pytest.raises(ValidationException):
            await agent_runs_dao.update_status(run.id, "running")

    @pytest.mark.asyncio
    async def test_update_status_nonexistent_run_raises(self, test_user):
        """Update status of non-existent run raises ValidationException."""
        with pytest.raises(ValidationException):
            await agent_runs_dao.update_status(
                "00000000-0000-0000-0000-000000000000", "running"
            )

    @pytest.mark.asyncio
    async def test_update_status_with_extra_fields(self, test_user):
        """Extra fields like error and ma_session_id are persisted."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        updated = await agent_runs_dao.update_status(
            run.id,
            "failed",
            error="LLM timeout",
            total_input_tokens=500,
            total_output_tokens=1000,
        )

        assert updated.status == "failed"
        assert updated.error == "LLM timeout"
        assert updated.total_input_tokens == 500
        assert updated.total_output_tokens == 1000

    @pytest.mark.asyncio
    async def test_update_status_with_review_items(self, test_user):
        """review_items JSONB field is persisted correctly."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        items = [{"type": "application", "company": "Acme", "action": "approve"}]
        updated = await agent_runs_dao.update_status(
            run.id,
            "review_pending",
            review_items=items,
        )

        assert updated.review_items is not None
        assert len(updated.review_items) == 1
        assert updated.review_items[0]["company"] == "Acme"


class TestAgentRunCountActive:
    """Tests for counting active runs."""

    @pytest.mark.asyncio
    async def test_count_active_includes_running(self, test_user):
        """Running runs are counted as active."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        count = await agent_runs_dao.count_active(test_user.id)

        assert count == 1

    @pytest.mark.asyncio
    async def test_count_active_includes_review_pending(self, test_user):
        """Review_pending runs are counted as active."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")
        await agent_runs_dao.update_status(run.id, "review_pending")

        count = await agent_runs_dao.count_active(test_user.id)

        assert count == 1

    @pytest.mark.asyncio
    async def test_count_active_excludes_completed(self, test_user):
        """Completed runs are not counted as active."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")
        await agent_runs_dao.update_status(run.id, "completed")

        count = await agent_runs_dao.count_active(test_user.id)

        assert count == 0

    @pytest.mark.asyncio
    async def test_count_active_zero_when_none(self, test_user):
        """Returns 0 when no active runs."""
        count = await agent_runs_dao.count_active(test_user.id)

        assert count == 0

    @pytest.mark.asyncio
    async def test_count_active_excludes_other_users(self, test_user, second_user):
        """Active runs from other users are not counted."""
        run = await agent_runs_dao.create(
            user_id=second_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5
        )
        await agent_runs_dao.update_status(run.id, "running")

        count = await agent_runs_dao.count_active(test_user.id)

        assert count == 0


class TestAgentRunListByUser:
    """Tests for listing agent runs."""

    @pytest.mark.asyncio
    async def test_list_by_user_returns_own_runs(self, test_user):
        """List returns only the requesting user's runs."""
        await agent_runs_dao.create(user_id=test_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5)
        await agent_runs_dao.create(user_id=test_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5)

        runs = await agent_runs_dao.list_by_user(test_user.id)

        assert len(runs) == 2
        for r in runs:
            assert r.user_id == test_user.id

    @pytest.mark.asyncio
    async def test_list_by_user_excludes_other_users(self, test_user, second_user):
        """Runs from other users are not included."""
        await agent_runs_dao.create(user_id=test_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5)
        await agent_runs_dao.create(
            user_id=second_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5
        )

        runs = await agent_runs_dao.list_by_user(test_user.id)

        assert len(runs) == 1

    @pytest.mark.asyncio
    async def test_list_by_user_filter_by_status(self, test_user):
        """Filter by status returns only matching runs."""
        run1 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        run2 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run2.id, "completed")

        running_runs = await agent_runs_dao.list_by_user(test_user.id, status="running")

        assert len(running_runs) == 1
        assert running_runs[0].id == run1.id

    @pytest.mark.asyncio
    async def test_list_by_user_ordered_desc(self, test_user):
        """Runs are returned newest first."""
        run1 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        run2 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )

        runs = await agent_runs_dao.list_by_user(test_user.id)

        assert runs[0].id == run2.id
        assert runs[1].id == run1.id


class TestMarkInterruptedOnStartup:
    """Tests for marking runs as interrupted on startup."""

    @pytest.mark.asyncio
    async def test_mark_interrupted_running_runs(self, test_user):
        """Running runs are marked as interrupted."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")

        count = await agent_runs_dao.mark_interrupted_on_startup(test_user.id)

        assert count == 1
        updated = await agent_runs_dao.get_by_id(run.id, test_user.id)
        assert updated.status == "interrupted"

    @pytest.mark.asyncio
    async def test_mark_interrupted_review_pending_runs(self, test_user):
        """Review_pending runs are marked as interrupted."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "running")
        await agent_runs_dao.update_status(run.id, "review_pending")

        count = await agent_runs_dao.mark_interrupted_on_startup(test_user.id)

        assert count == 1
        updated = await agent_runs_dao.get_by_id(run.id, test_user.id)
        assert updated.status == "interrupted"

    @pytest.mark.asyncio
    async def test_mark_interrupted_does_not_affect_completed(self, test_user):
        """Completed runs are not interrupted."""
        run = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        await agent_runs_dao.update_status(run.id, "completed")

        count = await agent_runs_dao.mark_interrupted_on_startup(test_user.id)

        assert count == 0

    @pytest.mark.asyncio
    async def test_mark_interrupted_all_users_when_no_user_id(self, test_user, second_user):
        """When user_id is None, all users' active runs are interrupted."""
        run1 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        run2 = await agent_runs_dao.create(
            user_id=second_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5
        )
        await agent_runs_dao.update_status(run1.id, "running")
        await agent_runs_dao.update_status(run2.id, "running")

        count = await agent_runs_dao.mark_interrupted_on_startup()

        assert count == 2

    @pytest.mark.asyncio
    async def test_mark_interrupted_only_own_when_user_id_given(self, test_user, second_user):
        """When user_id is given, only that user's runs are affected."""
        run1 = await agent_runs_dao.create(
            user_id=test_user.id, type="chat", model="claude-sonnet-4-6",
            concurrency_limit=5,
        )
        run2 = await agent_runs_dao.create(
            user_id=second_user.id, type="chat", model="claude-sonnet-4-6", concurrency_limit=5
        )
        await agent_runs_dao.update_status(run1.id, "running")
        await agent_runs_dao.update_status(run2.id, "running")

        count = await agent_runs_dao.mark_interrupted_on_startup(test_user.id)

        assert count == 1
        run2_after = await agent_runs_dao.get_by_id(run2.id, second_user.id)
        assert run2_after.status == "running"
