"""Prompt template loader."""

from pathlib import Path


def load_prompt(name: str, **context) -> str:
    """
    Load a prompt template and inject context variables.

    Args:
        name: Template name without extension (e.g., "company_research")
        **context: Variables to inject into the template

    Returns:
        Hydrated prompt string

    Raises:
        FileNotFoundError: Template not found
    """
    prompts_dir = Path(__file__).parent
    template_path = prompts_dir / f"{name}.md"

    if not template_path.exists():
        raise FileNotFoundError(f"Prompt template not found: {name}")

    template = template_path.read_text()

    for key, value in context.items():
        template = template.replace(f"{{{key}}}", str(value))

    return template
