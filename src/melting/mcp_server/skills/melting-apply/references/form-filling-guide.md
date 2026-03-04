# Form Filling Guide

Detailed reference for mapping user profile data to application form fields, handling special field types, and generating cover letters.

## Field Mapping

| Profile Field | Common Form Labels | How to Fill |
|---|---|---|
| `first_name` | First name, Given name | `value=` profile first_name |
| `last_name` | Last name, Surname, Family name | `value=` profile last_name |
| `email` | Email, Email address | `value=` profile email |
| `phone_number` | Phone, Phone number, Mobile | `value=` profile phone_number |
| `current_location` | Location, City, Where are you located | `value=` profile current_location |
| `linkedin_url` | LinkedIn, LinkedIn URL, LinkedIn profile | `value=` profile linkedin_url |
| `github_username` | GitHub, GitHub URL, Portfolio | `value=` "https://github.com/" + profile github_username |
| Resume / CV | Resume, CV, Upload resume | `file_key="resume"` (auto-attaches tailored resume if dynamic mode, otherwise static upload) |
| Cover Letter | Cover letter, Upload cover letter | `file_key="cover_letter"` (file upload) or `value="<text>"` (textarea) — see Cover Letter section below |
| `work_authorization` | Work authorization, Are you authorized | Map to closest option value |
| `requires_sponsorship` | Sponsorship, Do you require sponsorship | "Yes"/"No" based on profile |
| `gender` | Gender | Map to closest option value |
| `race_ethnicity` | Race, Ethnicity, Race/Ethnicity | Map to closest option value |
| `veteran_status` | Veteran, Veteran status | Map to closest option value |
| `disability_status` | Disability, Disability status | Map to closest option value |
| `over_18` | Are you 18 or older, Over 18 | "Yes" if profile over_18 is true |

## Special Field Types

### Select Fields

Use the exact `value` from the options returned by `get_form_structure`, NOT the display text. Match the user's profile value to the closest available option.

Example: If options are `[{"value": "1", "text": "Yes"}, {"value": "0", "text": "No"}]`, use `value="1"` not `value="Yes"`.

### Radio Buttons

**IMPORTANT: The `label` field is critical for radio matching.**

The extension uses the field's `label` to find the correct radio option. This is especially important for Ashby forms where all radio options have `value="on"`.

- Always set `label` to the exact text of the option you want to select
- The extension matches by `label` when values aren't unique

Example: If options are `[{"value": "on", "text": "5-8 years"}, {"value": "on", "text": "9-14 years"}]`:
```json
{"selector": "#experience", "value": "on", "label": "5-8 years"}
```
The `label="5-8 years"` tells the extension which option to select.

### Button Group Fields

Include `type="button_group"` in the field entry and use the button text as the value.

Example: `{"selector": "div.btn-group", "value": "Yes", "type": "button_group", "label": "Visa sponsorship"}`

### Checkbox Fields

**Single checkbox** (standalone agreement, terms, etc.):
- Use `value="true"` or `value="false"` (or `"yes"`/`"no"`)
- Example: `{"selector": "#agree_terms", "value": "true", "label": "I agree to the terms"}`

**Multi-select checkbox group** (multiple options can be selected):
- Use an **array** of label texts to check: `value=["US", "UK", "Canada"]`
- Use the `text` field from options (e.g., "US"), NOT the `value` field (which may be numeric IDs like "283743727")
- The extension matches by label text, case-insensitively
- Example: If options are `[{"value": "283743727", "text": "US"}, {"value": "283743726", "text": "UK"}]`:
  ```json
  {"selector": "#countries", "value": ["US", "UK"], "label": "Select countries"}
  ```

**How to identify multi-select checkbox groups**: The field has `type: "checkbox"` AND an `options` array with multiple entries. This is different from single checkboxes which have no options or just one.

### Combobox Fields

Include `type="combobox"` in the field entry. Comboboxes now return pre-extracted options from `get_form_structure` (e.g., Gender, Race/Ethnicity dropdowns).

**If options are returned**: Use the exact option text. For example, if options are `[{"value": "Female", "text": "Female"}, ...]`, use `value="Female"` exactly.

**If no options** (dynamic search fields like Location): Use a reasonable search term.

Example with options: `{"selector": "[role='combobox']", "value": "Female", "type": "combobox", "label": "Gender"}`
Example without options: `{"selector": "[role='combobox']", "value": "San Francisco, CA", "type": "combobox", "label": "Location"}`

### File Upload Fields

- Resume: `{"selector": "#resume", "file_key": "resume", "label": "Resume"}`
- Cover letter: `{"selector": "#cover_letter", "file_key": "cover_letter", "label": "Cover letter"}`

## Labels

Always include the `label` field from `get_form_structure` in each field entry. Labels are used for draft restoration when the user returns to a partially filled form.

## Cover Letter Generation

When the form contains a cover letter field (file upload or textarea), generate a tailored cover letter:

1. Call `get_cover_letter_context(job_id)` — returns user profile, job details, and any previously saved cover letter
2. If `cached_cover_letter` is present, reuse it — do not regenerate
3. Otherwise, write a tailored cover letter:
   - Open with genuine interest in the company and specific role
   - Connect the user's experience to the job requirements
   - Highlight 2-3 relevant accomplishments from the user's background
   - Keep it concise — 3-4 paragraphs
   - Match the user's preferred tone from their profile
4. Call `save_cover_letter(job_id, text)` to save it
5. Fill the form field:
   - **File upload** (type="file"): `{"selector": "...", "file_key": "cover_letter", "label": "..."}`
   - **Textarea** (type="textarea"): `{"selector": "...", "value": "<the saved text>", "label": "..."}`

## Conditional Fields

After calling `fill_form_fields`, check `new_fields` in the response. These are fields that appeared after filling — for example, an "Other" text box after selecting "Other" from a dropdown, or a visa type field after selecting "Yes" for sponsorship.

1. Map new fields using the same profile data and field mapping above
2. Call `fill_form_fields` again with the new field values
3. Check for more `new_fields` in the response
4. Repeat up to **3 rounds maximum** (to handle nested conditionals)
5. If fields still appear after 3 rounds, note it in the job's status and continue
