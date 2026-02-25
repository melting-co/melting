"""
Prompt Registry

Central registry of all MCP workflow prompts. Both the MCP server (@mcp.prompt)
and the REST API (/api/prompts) import from here.
"""

from dataclasses import dataclass, field


@dataclass
class PromptParam:
    """A parameter for a prompt template."""

    name: str
    type: str  # "string" | "number"
    required: bool
    description: str
    default: str | None = None


@dataclass
class PromptDefinition:
    """Metadata for a registered prompt."""

    name: str  # URL-safe slug: "review_applications"
    display_name: str  # Human readable: "Review Applications"
    description: str  # 1-2 sentence description
    template_file: str  # Markdown filename: "review_applications.md"
    assistant_prefill: str  # Assistant response prefix to prime the model
    prompt_example: str  # Natural language trigger: "Review my applications"
    parameters: list[PromptParam] = field(default_factory=list)
    hydration_keys: list[str] = field(default_factory=list)
    category: str = "batch_workflow"  # "batch_workflow" | "single_target" | "onboarding"


PROMPT_REGISTRY: dict[str, PromptDefinition] = {
    "review_applications": PromptDefinition(
        name="review_applications",
        display_name="Review Applications",
        description="Sweep all saved jobs, fill applications via Chrome extension, and submit autonomously.",
        template_file="review_applications.md",
        assistant_prefill="I'll review and submit all your saved job applications. Let me gather your profile and saved jobs...",
        prompt_example="Review my applications",
        parameters=[],
        hydration_keys=["target_roles", "first_name", "seniority", "function"],
        category="batch_workflow",
    ),
    "review_outreach": PromptDefinition(
        name="review_outreach",
        display_name="Review Outreach",
        description="Review and refine all pending outreach drafts, draft responses to new replies. Saves drafts only — does not send.",
        template_file="review_outreach.md",
        assistant_prefill="I'll review your outreach inbox and refine all drafts. Let me check what's pending...",
        prompt_example="Review my outreach",
        parameters=[],
        hydration_keys=["first_name", "tone", "pitch"],
        category="batch_workflow",
    ),
    "discover_new_jobs": PromptDefinition(
        name="discover_new_jobs",
        display_name="Discover New Jobs",
        description="Sweep all tracked companies for new job listings, batch discovery 4 at a time, and track matching jobs.",
        template_file="discover_new_jobs.md",
        assistant_prefill="I'll sweep your tracked companies for new jobs. Let me check which companies need refreshing...",
        prompt_example="Discover new jobs",
        parameters=[],
        hydration_keys=["target_roles", "locations", "remote_preference", "seniority"],
        category="batch_workflow",
    ),
    "hunt_company": PromptDefinition(
        name="hunt_company",
        display_name="Hunt Company",
        description="Full company pursuit: research, discover jobs and contacts, auto-apply, and set up outreach sequences.",
        template_file="hunt_company.md",
        assistant_prefill="I'll help you hunt {company_name}. Let me start by searching for the company...",
        prompt_example="Hunt [company] for me",
        parameters=[
            PromptParam(
                name="company_name",
                type="string",
                required=True,
                description="Name of the company to pursue",
            ),
            PromptParam(
                name="target_roles",
                type="string",
                required=False,
                description="Comma-separated job titles to target (uses profile defaults if omitted)",
                default=None,
            ),
            PromptParam(
                name="interest_level",
                type="string",
                required=False,
                description="Tracking priority: priority, interested, or paused",
                default="priority",
            ),
        ],
        hydration_keys=["target_roles", "first_name", "seniority"],
        category="single_target",
    ),
    "review_signals": PromptDefinition(
        name="review_signals",
        display_name="Review Signals",
        description="Analyze recent funding, hiring, and news signals to discover and track recommended companies and jobs.",
        template_file="review_signals.md",
        assistant_prefill="I'll scan recent signals from the last {days} days and find companies that match your profile...",
        prompt_example="Review signals",
        parameters=[
            PromptParam(
                name="days",
                type="number",
                required=False,
                description="Number of days to look back for signals",
                default="14",
            ),
        ],
        hydration_keys=["target_roles", "locations", "company_stages", "industries", "seniority"],
        category="batch_workflow",
    ),
    "build_profile": PromptDefinition(
        name="build_profile",
        display_name="Build Profile",
        description="Interactive onboarding: build your job search profile through a guided conversation.",
        template_file="build_profile.md",
        assistant_prefill="I'll help you set up your job search profile. Let me first check what we already have...",
        prompt_example="Help me build my Melting profile",
        parameters=[],
        hydration_keys=[],
        category="onboarding",
    ),
}


def get_prompt(name: str) -> PromptDefinition | None:
    """Get a prompt definition by name. Returns None if not found."""
    return PROMPT_REGISTRY.get(name)


def list_prompts() -> list[PromptDefinition]:
    """List all registered prompt definitions."""
    return list(PROMPT_REGISTRY.values())


def hydrate_prompt(name: str, template_content: str, profile: dict) -> str:
    """
    Inject a '## Your Profile' section at the top of a prompt template.

    Takes the raw template content and a user profile dict, builds a profile
    section from the prompt's hydration_keys, and prepends it after the title.

    Args:
        name: Prompt name (to look up hydration_keys)
        template_content: Raw markdown template content
        profile: User profile dict with fields like target_roles, locations, etc.

    Returns:
        Hydrated markdown string with profile section injected
    """
    definition = PROMPT_REGISTRY.get(name)
    if not definition or not definition.hydration_keys:
        return template_content

    # Build profile section lines
    profile_lines = []
    for key in definition.hydration_keys:
        value = profile.get(key)
        if value is None:
            continue

        # Format the key as a readable label
        label = key.replace("_", " ").title()

        formatted = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value)
        profile_lines.append(f"- **{label}:** {formatted}")

    if not profile_lines:
        return template_content

    profile_section = "## Your Profile\n\n" + "\n".join(profile_lines)

    # Insert after the first title line (# Title) and any blank lines
    lines = template_content.split("\n")
    insert_idx = 0

    # Find end of title block (title + blank lines after it)
    for i, line in enumerate(lines):
        if line.startswith("# "):
            insert_idx = i + 1
            # Skip blank lines after title
            while insert_idx < len(lines) and lines[insert_idx].strip() == "":
                insert_idx += 1
            break

    # Insert profile section
    lines.insert(insert_idx, "")
    lines.insert(insert_idx + 1, profile_section)
    lines.insert(insert_idx + 2, "")

    return "\n".join(lines)
