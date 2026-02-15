---
name: content-cms
description: Work on changelog and blog content. Use when adding or editing content in content/.
---

# Content CMS

STARTER_CHARACTER = 📝

## Overview

Content is stored in `content/` and served from GCS bucket `melting-io-content`.

```
content/
├── changelog.json      # Changelog entries
├── cors.json           # CORS config (don't upload)
├── README.md           # Documentation (don't upload)
└── blog/
    ├── index.json      # Blog post metadata
    └── posts/
        └── {slug}.md   # Individual posts
```

## Adding Changelog Entry

### Step 1: Edit changelog.json

Add new entry to the `entries` array (newest first):

```json
{
  "id": "2026-02-15-new-feature",
  "date": "2026-02-15",
  "version": "1.5.0",
  "title": "Feature Title",
  "subtitle": "Optional subtitle",
  "type": "feature",
  "tags": ["category"],
  "summary": "Brief description for list view.",
  "highlights": [
    "Bullet point 1",
    "Bullet point 2"
  ],
  "content": [
    {
      "type": "text",
      "body": "Detailed description with **markdown** support."
    }
  ],
  "cta": {
    "label": "Try It",
    "route": "/feature-path"
  }
}
```

### Step 2: Upload to GCS

```bash
gsutil cp content/changelog.json gs://melting-io-content/
```

## Adding Blog Post

### Step 1: Add Metadata

Edit `blog/index.json`, add to posts array:

```json
{
  "slug": "my-new-post",
  "title": "My New Post",
  "date": "2026-02-15",
  "author": "Author Name",
  "description": "Brief description",
  "tags": ["category"]
}
```

### Step 2: Create Post Content

Create `blog/posts/my-new-post.md`:

```markdown
# My New Post

Introduction paragraph...

## Section 1

Content here...
```

### Step 3: Upload to GCS

```bash
gsutil cp content/blog/index.json gs://melting-io-content/blog/
gsutil cp content/blog/posts/my-new-post.md gs://melting-io-content/blog/posts/
```

## Content Block Types

For changelog entries:

| Type | Purpose | Fields |
|------|---------|--------|
| `text` | Rich paragraph | `body` (markdown) |
| `image` | Screenshot | `src`, `alt`, `caption` |
| `before-after` | UI comparison | `before`, `after` |
| `video` | Demo video | `src`, `thumbnail`, `duration` |
| `tip` | Pro tip callout | `body` |
| `steps` | How-to list | `title`, `items[]` |
| `code` | Code snippet | `language`, `body` |
| `callout` | Notice box | `body`, `variant` |

## Entry Types

| Type | Color | Use For |
|------|-------|---------|
| `feature` | Blue | New features |
| `improvement` | Green | Enhancements |
| `fix` | Orange | Bug fixes |
| `announcement` | Purple | News, updates |

## Sync All Content

```bash
# Mirror local to GCS (excludes cors.json, README.md, drafts/)
gsutil -m rsync -r -x "cors\.json$|README\.md$|drafts/.*" content/ gs://melting-io-content/
```

**Warning:** Add `-d` flag to delete GCS files not in local (use carefully).

## Local Development

Set in `frontend/.env.local`:

```
VITE_CONTENT_URL=http://localhost:8080
```

Then serve content locally:

```bash
cd content && python -m http.server 8080
```

## Checklist

- [ ] Content added/edited in `content/`
- [ ] JSON is valid (test with `jq . content/changelog.json`)
- [ ] Uploaded to GCS
- [ ] Verified in production UI
