# Templates Domain

Cross-cutting text generation for emails and other templated content.

## Structure

```
templates/
├── template_manager.py    # CRUD, user preferences, categories
├── template_renderer.py   # Variable substitution, validation, preview
└── __init__.py
```

## Components

### TemplateManager

Handles template CRUD and user preferences:

- `get_template(template_id)` - Get template by ID
- `get_templates(category)` - Get templates by category
- `list_all_templates(user_id, ...)` - List user + system templates with filters
- `create_user_template(...)` - Create new template
- `update_user_template(...)` - Update template
- `delete_or_hide_template(...)` - Delete user template or hide system template
- `duplicate_template(...)` - Copy template to user's templates
- `toggle_template_favorite(...)` - Toggle favorite status
- `get_template_categories()` - Get allowed categories

### TemplateRenderer

Handles rendering and validation:

- `render_template(template_id, user_id, contact_id, company_id)` - Render with real data
- `preview_template_content(...)` - Preview with real or sample data
- `validate_template_placeholders(subject, body)` - Check for invalid placeholders
- `get_available_placeholders()` - Get placeholder definitions
- `find_invalid_placeholders(text)` - Find invalid placeholder patterns

## Usage

```python
from melting.core.templates.template_manager import template_manager
from melting.core.templates.template_renderer import template_renderer

# Get all templates for a user
templates = await template_manager.list_all_templates(user_id="...")

# Create a new template
template = await template_manager.create_user_template(
    user_id="...",
    name="My Template",
    subject_template="Hello {{contact.first_name}}",
    body_template="...",
    category="outreach"
)

# Render a template with real data
rendered = await template_renderer.render_template(
    template_id="...",
    user_id="...",
    contact_id="...",
    company_id="..."
)
# Returns: {"subject": "Hello Jane", "body": "...", "template_id": "..."}

# Validate placeholders before saving
result = template_renderer.validate_template_placeholders(
    subject_template="Hello {{contact.first_name}}",
    body_template="You work at {{company.name}}"
)
# Returns: {"valid": True, "invalid_placeholders": []}
```

## Available Placeholders

| Placeholder | Description |
|-------------|-------------|
| `{{user.name}}` | User's username |
| `{{user.email}}` | User's email address |
| `{{user.gmail_email}}` | User's connected Gmail |
| `{{contact.first_name}}` | Contact's first name |
| `{{contact.last_name}}` | Contact's last name |
| `{{contact.name}}` | Contact's full name |
| `{{contact.email}}` | Contact's email |
| `{{contact.title}}` | Contact's job title |
| `{{contact.phone}}` | Contact's phone number |
| `{{contact.location}}` | Contact's location |
| `{{contact.linkedin}}` | Contact's LinkedIn URL |
| `{{company.name}}` | Company name |
| `{{company.website}}` | Company website URL |
| `{{company.industry}}` | Company industry |
| `{{company.size}}` | Company size |
| `{{company.location}}` | Company HQ location |
| `{{company.description}}` | Company description (truncated) |
| `{{job.title}}` | Job title |
| `{{job.location}}` | Job location |
| `{{job.seniority}}` | Seniority level |
| `{{job.type}}` | Employment type |

## Template Categories

- `outreach` - Cold outreach emails
- `followup` - Follow-up emails
- `thank_you` - Thank you emails
- `general` - General purpose
