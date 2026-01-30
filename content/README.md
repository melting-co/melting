# Content System

This directory contains content files for the changelog and blog. These files are served from a dedicated public GCS bucket (`melting-io-content`).

## Directory Structure

```
content/
├── changelog.json          # Changelog entries
├── cors.json               # CORS configuration for the bucket
└── blog/
    ├── index.json          # Blog post metadata
    └── posts/
        └── <slug>.md       # Individual blog post content
```

## GCS Setup

Content is served from a dedicated public bucket (`gs://melting-io-content`) separate from user data (`gs://melting-io-user-data`).

### Upload Content to GCS

```bash
# Sync all content (recommended - mirrors local to GCS)
gsutil -m rsync -r -x "cors\.json$|README\.md$|drafts/.*" content/ gs://melting-io-content/

# Or upload specific files
gsutil -m cp content/changelog.json gs://melting-io-content/
gsutil -m cp -r content/blog gs://melting-io-content/
```

**Note:** The `rsync` command excludes `cors.json`, `README.md`, and `drafts/` from upload. Add `-d` flag to delete files in GCS that no longer exist locally (use with caution).

### Initial Bucket Setup (already done)

The bucket was created with:

```bash
# Create bucket
gsutil mb gs://melting-io-content

# Set public read access
gsutil iam ch allUsers:objectViewer gs://melting-io-content

# Configure CORS
gsutil cors set content/cors.json gs://melting-io-content
```

## Adding Content

### Adding a Changelog Entry

Edit `changelog.json` and add a new entry to the `entries` array:

```json
{
  "id": "2026-02-01-new-feature",
  "date": "2026-02-01",
  "version": "1.4.0",
  "title": "New Feature Title",
  "subtitle": "Optional subtitle",
  "type": "feature",
  "tags": ["category"],
  "summary": "Brief description shown in list view.",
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

### Adding a Blog Post

1. Add metadata to `blog/index.json`:

```json
{
  "slug": "my-new-post",
  "title": "My New Post",
  "date": "2026-02-01",
  "author": "Your Name",
  "description": "Brief description",
  "tags": ["category"]
}
```

2. Create `blog/posts/my-new-post.md` with the post content (markdown).

3. Upload to GCS:

```bash
gsutil cp content/blog/index.json gs://melting-io-content/blog/
gsutil cp content/blog/posts/my-new-post.md gs://melting-io-content/blog/posts/
```

## Content Block Types

Changelog entries support these content block types:

| Type | Purpose | Required Fields |
|------|---------|-----------------|
| `text` | Rich paragraph | `body` (markdown) |
| `image` | Screenshot | `src`, `alt`, optional `caption` |
| `before-after` | UI comparison | `before: {src, label}`, `after: {src, label}` |
| `video` | Demo video | `src`, `thumbnail`, `duration` |
| `tip` | Pro tip callout | `body` |
| `steps` | How-to list | `title`, `items[]` |
| `code` | Code snippet | `language`, `body` |
| `callout` | Important notice | `body`, `variant` (info/warning/success) |

## Frontend Configuration

The frontend fetches content from GCS at runtime. The base URL is configured in `frontend/src/lib/content.ts`:

```typescript
const CONTENT_BASE_URL =
  import.meta.env.VITE_CONTENT_URL ||
  'https://storage.googleapis.com/melting-io-content';
```

To override in development, set `VITE_CONTENT_URL` in `frontend/.env.local`.
