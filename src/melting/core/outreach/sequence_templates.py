"""Default sequence template for outreach campaigns.

Single template: Standard Outreach with 3 steps (initial + 2 follow-ups).
No auto-personalization - users edit drafts manually if desired.
"""

from typing import Any, Dict, List

from melting.core.dao.models import (
    PersonalizationLevel,
    SequenceTemplateType,
)

# =============================================================================
# Email Templates
# =============================================================================

INITIAL_TEMPLATE = """Hi {{contact_first_name}},

I came across {{company_name}} and was impressed by what you're building. I'm currently exploring opportunities and would love to learn more about the team.

Would you have 15 minutes for a quick chat?

Thanks,
{{user_first_name}}"""

FOLLOWUP_1_TEMPLATE = """Hi {{contact_first_name}},

Just floating this back up - I know things get busy!

Would still love to connect if you have a few minutes. Happy to work around your schedule.

Thanks,
{{user_first_name}}"""

FINAL_TEMPLATE = """Hi {{contact_first_name}},

I'll keep this brief - I know you're busy.

Just wanted to express my continued interest in connecting. If now isn't a good time, no worries at all. Feel free to reach out if things open up on your end.

Thanks for your time,
{{user_first_name}}"""


# =============================================================================
# Template Definition (Single Template)
# =============================================================================

DEFAULT_TEMPLATE_TYPE = SequenceTemplateType.STANDARD_OUTREACH

SEQUENCE_TEMPLATE: Dict[str, Any] = {
    "name": "Outreach Sequence",
    "description": "3-step outreach: initial email + 2 follow-ups",
    "steps": [
        {
            "step_number": 1,
            "delay_days": 0,
            "email_type": "initial",
            "use_personalization": False,
            "subject_template": "Quick question about {{company_name}}",
            "body_template": INITIAL_TEMPLATE,
        },
        {
            "step_number": 2,
            "delay_days": 4,
            "email_type": "followup_1",
            "use_personalization": False,
            "subject_template": "Re: {{original_subject}}",
            "body_template": FOLLOWUP_1_TEMPLATE,
        },
        {
            "step_number": 3,
            "delay_days": 6,  # Day 10 total
            "email_type": "final",
            "use_personalization": False,
            "subject_template": "Re: {{original_subject}}",
            "body_template": FINAL_TEMPLATE,
        },
    ],
}

# Keep SEQUENCE_TEMPLATES dict for backward compatibility
SEQUENCE_TEMPLATES: Dict[str, Dict[str, Any]] = {
    SequenceTemplateType.STANDARD_OUTREACH: SEQUENCE_TEMPLATE,
}


# =============================================================================
# Helper Functions
# =============================================================================


def get_default_template() -> Dict[str, Any]:
    """Get the default (and only) sequence template."""
    return SEQUENCE_TEMPLATE


def get_default_steps() -> List[Dict[str, Any]]:
    """Get steps for the default template."""
    return [step.copy() for step in SEQUENCE_TEMPLATE["steps"]]


def get_template(template_type: str) -> Dict[str, Any]:
    """Get a template by type. Returns default template for any type."""
    # Always return the single template (backward compatibility)
    return SEQUENCE_TEMPLATE


def get_template_steps(template_type: str) -> List[Dict[str, Any]]:
    """Get steps for a template. Returns default steps for any type."""
    return get_default_steps()
