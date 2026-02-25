"""Tests for the prompt registry."""

from pathlib import Path

import pytest

from melting.mcp_server.prompts.prompt_registry import (
    PROMPT_REGISTRY,
    PromptDefinition,
    get_prompt,
    hydrate_prompt,
    list_prompts,
)

PROMPTS_DIR = Path(__file__).parent.parent.parent / "src" / "melting" / "mcp_server" / "prompts"


class TestPromptRegistry:
    """Test the prompt registry contains all expected prompts."""

    def test_registry_has_all_six_prompts(self):
        expected = {
            "review_applications",
            "review_outreach",
            "discover_new_jobs",
            "hunt_company",
            "review_signals",
            "build_profile",
        }
        assert set(PROMPT_REGISTRY.keys()) == expected

    def test_all_entries_are_prompt_definitions(self):
        for name, definition in PROMPT_REGISTRY.items():
            assert isinstance(definition, PromptDefinition), f"{name} is not a PromptDefinition"

    def test_all_template_files_exist_on_disk(self):
        for name, definition in PROMPT_REGISTRY.items():
            template_path = PROMPTS_DIR / definition.template_file
            assert template_path.exists(), (
                f"Template file missing for '{name}': {definition.template_file}"
            )

    def test_all_entries_have_required_fields(self):
        for name, definition in PROMPT_REGISTRY.items():
            assert definition.name == name, f"Name mismatch for '{name}'"
            assert definition.display_name, f"Missing display_name for '{name}'"
            assert definition.description, f"Missing description for '{name}'"
            assert definition.template_file, f"Missing template_file for '{name}'"
            assert definition.category in (
                "batch_workflow",
                "single_target",
                "onboarding",
            ), f"Invalid category for '{name}': {definition.category}"

    def test_hunt_company_has_required_company_name_param(self):
        hunt = PROMPT_REGISTRY["hunt_company"]
        required_params = [p for p in hunt.parameters if p.required]
        assert len(required_params) == 1
        assert required_params[0].name == "company_name"

    def test_review_signals_has_optional_days_param(self):
        signals = PROMPT_REGISTRY["review_signals"]
        assert len(signals.parameters) == 1
        assert signals.parameters[0].name == "days"
        assert not signals.parameters[0].required
        assert signals.parameters[0].default == "14"

    def test_build_profile_has_no_params_or_hydration(self):
        profile = PROMPT_REGISTRY["build_profile"]
        assert profile.parameters == []
        assert profile.hydration_keys == []
        assert profile.category == "onboarding"


class TestGetPrompt:
    def test_returns_definition_for_known_prompt(self):
        result = get_prompt("review_applications")
        assert result is not None
        assert result.name == "review_applications"

    def test_returns_none_for_unknown_prompt(self):
        result = get_prompt("nonexistent_prompt")
        assert result is None


class TestListPrompts:
    def test_returns_all_prompts(self):
        result = list_prompts()
        assert len(result) == 6

    def test_returns_prompt_definitions(self):
        result = list_prompts()
        for definition in result:
            assert isinstance(definition, PromptDefinition)


class TestHydratePrompt:
    SAMPLE_TEMPLATE = "# Review Applications\n\nSweep all saved jobs and apply.\n\n---\n\n## Phase 1"

    def test_injects_profile_section(self):
        profile = {
            "target_roles": ["Senior Engineer", "Staff Engineer"],
            "first_name": "Davis",
            "seniority": "senior",
            "function": "engineering",
        }
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)

        assert "## Your Profile" in result
        assert "**Target Roles:** Senior Engineer, Staff Engineer" in result
        assert "**First Name:** Davis" in result
        assert "**Seniority:** senior" in result
        assert "**Function:** engineering" in result

    def test_profile_section_inserted_after_title(self):
        profile = {"first_name": "Davis"}
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)

        lines = result.split("\n")
        title_idx = next(i for i, l in enumerate(lines) if l.startswith("# "))
        profile_idx = next(i for i, l in enumerate(lines) if "## Your Profile" in l)
        phase_idx = next(i for i, l in enumerate(lines) if "## Phase 1" in l)

        assert profile_idx > title_idx
        assert profile_idx < phase_idx

    def test_omits_missing_profile_fields(self):
        profile = {"first_name": "Davis"}  # only first_name, no target_roles etc.
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)

        assert "**First Name:** Davis" in result
        assert "Target Roles" not in result

    def test_returns_unchanged_for_empty_profile(self):
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, {})
        assert result == self.SAMPLE_TEMPLATE

    def test_returns_unchanged_for_unknown_prompt(self):
        result = hydrate_prompt("nonexistent", self.SAMPLE_TEMPLATE, {"first_name": "Davis"})
        assert result == self.SAMPLE_TEMPLATE

    def test_returns_unchanged_for_no_hydration_keys(self):
        result = hydrate_prompt("build_profile", self.SAMPLE_TEMPLATE, {"first_name": "Davis"})
        assert result == self.SAMPLE_TEMPLATE

    def test_formats_list_values_as_comma_separated(self):
        profile = {"target_roles": ["Engineer", "Manager", "Director"]}
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)
        assert "Engineer, Manager, Director" in result

    def test_formats_string_values_directly(self):
        profile = {"seniority": "senior"}
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)
        assert "**Seniority:** senior" in result

    def test_formats_unexpected_value_type_with_str(self):
        profile = {"first_name": {"nested": "dict"}}
        result = hydrate_prompt("review_applications", self.SAMPLE_TEMPLATE, profile)
        assert "**First Name:**" in result
