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

### Select / Radio Fields

Use the exact `value` from the options returned by `get_form_structure`, NOT the display text. Match the user's profile value to the closest available option.

Example: If options are `[{"value": "1", "text": "Yes"}, {"value": "0", "text": "No"}]`, use `value="1"` not `value="Yes"`.

### Button Group Fields

Include `type="button_group"` in the field entry and use the button text as the value.

Example: `{"selector": "div.btn-group", "value": "Yes", "type": "button_group", "label": "Visa sponsorship"}`

### Combobox Fields

Include `type="combobox"` in the field entry and use the text to search/select.

Example: `{"selector": "[role='combobox']", "value": "San Francisco, CA", "type": "combobox", "label": "Location"}`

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
