# Discover News for {company_name}

**Company ID:** {company_id}

## Steps

1. **Check existing news** with `get_company_news(company_id="{company_id}")` to avoid duplicates

2. **Find the blog/news page** - look for:
   - /blog, /news, /insights, /resources on company domain
   - Press releases or announcements section

3. **Fetch 5-10 recent articles** and for each:
   - Read the article content
   - Write a 2-3 sentence TLDR (key points only)
   - Save with `save_news_tldr`

## TLDR Format

Keep summaries factual and concise:
- What happened or was announced
- Why it matters (if clear)
- No fluff or marketing language

## Save Each Article

```
save_news_tldr(
  company_id="{company_id}",
  article_url="...",
  headline="...",
  tldr="...",
  published_date="YYYY-MM-DD"  # if available
)
```

Skip articles already in existing news list.
