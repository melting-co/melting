export interface NewsArticle {
  id: string;
  company_id: string;
  title: string;
  tldr: string;
  source: string;
  url: string;
  published_at: string;
}

export const mockCompanyNews: Record<string, NewsArticle[]> = {
  'comp-1': [
    {
      id: 'news-1',
      company_id: 'comp-1',
      title: 'Stripe launches new developer platform for embedded finance',
      tldr: 'Stripe announced a comprehensive suite of APIs allowing any company to embed financial services directly into their products, including banking, lending, and treasury management.',
      source: 'TechCrunch',
      url: 'https://techcrunch.com/stripe-developer-platform',
      published_at: '2026-01-09T00:00:00Z',
    },
    {
      id: 'news-2',
      company_id: 'comp-1',
      title: 'Stripe expands to 10 new markets in APAC',
      tldr: 'The payments giant is accelerating its Asia-Pacific expansion, adding support for local payment methods and currencies across Southeast Asia and India.',
      source: 'Bloomberg',
      url: 'https://bloomberg.com/stripe-apac-expansion',
      published_at: '2026-01-05T00:00:00Z',
    },
    {
      id: 'news-3',
      company_id: 'comp-1',
      title: 'Inside Stripe\'s engineering culture: How they ship fast at scale',
      tldr: 'A deep dive into Stripe\'s developer-first culture, their approach to API design, and how they maintain velocity with 8,000+ employees.',
      source: 'The Pragmatic Engineer',
      url: 'https://pragmaticengineer.com/stripe-engineering',
      published_at: '2025-12-28T00:00:00Z',
    },
  ],
  'comp-2': [
    {
      id: 'news-4',
      company_id: 'comp-2',
      title: 'Notion AI gets major upgrade with Claude integration',
      tldr: 'Notion announced a partnership with Anthropic to power their AI features, offering improved writing assistance, summarization, and knowledge management capabilities.',
      source: 'The Verge',
      url: 'https://theverge.com/notion-claude-ai',
      published_at: '2026-01-08T00:00:00Z',
    },
    {
      id: 'news-5',
      company_id: 'comp-2',
      title: 'Notion crosses 100 million users milestone',
      tldr: 'The productivity platform reached a significant milestone, with enterprise customers now representing 60% of revenue.',
      source: 'Forbes',
      url: 'https://forbes.com/notion-100m-users',
      published_at: '2026-01-02T00:00:00Z',
    },
  ],
  'comp-3': [
    {
      id: 'news-6',
      company_id: 'comp-3',
      title: 'Vercel raises $250M Series E at $3.25B valuation',
      tldr: 'The frontend cloud platform secured new funding led by Accel to expand its edge computing infrastructure and AI-powered development tools.',
      source: 'TechCrunch',
      url: 'https://techcrunch.com/vercel-series-e',
      published_at: '2026-01-11T00:00:00Z',
    },
    {
      id: 'news-7',
      company_id: 'comp-3',
      title: 'Vercel launches v0 2.0 with full-stack generation',
      tldr: 'The AI-powered UI generation tool now supports complete full-stack applications including backend APIs and database schemas.',
      source: 'Product Hunt',
      url: 'https://producthunt.com/posts/v0-2',
      published_at: '2026-01-06T00:00:00Z',
    },
  ],
  'comp-6': [
    {
      id: 'news-8',
      company_id: 'comp-6',
      title: 'Figma acquires Linear in surprise move',
      tldr: 'Design tool giant Figma acquired project management startup Linear to build an end-to-end product development platform.',
      source: 'Bloomberg',
      url: 'https://bloomberg.com/figma-linear-acquisition',
      published_at: '2026-01-11T00:00:00Z',
    },
  ],
};
