export interface SourceBrandConfig {
  key: string;
  label: string;
  brandColor: string;
  bgColor: string;
  borderColor: string;
}

const SOURCE_CONFIGS: SourceBrandConfig[] = [
  { key: 'linkedin', label: 'LinkedIn', brandColor: 'text-blue-500', bgColor: 'bg-blue-500/10', borderColor: 'border-blue-500/30' },
  { key: 'techcrunch', label: 'TechCrunch', brandColor: 'text-green-500', bgColor: 'bg-green-500/10', borderColor: 'border-green-500/30' },
  { key: 'yc', label: 'Y Combinator', brandColor: 'text-orange-500', bgColor: 'bg-orange-500/10', borderColor: 'border-orange-500/30' },
  { key: 'a16z', label: 'A16Z', brandColor: 'text-red-400', bgColor: 'bg-red-400/10', borderColor: 'border-red-400/30' },
  { key: 'builtin', label: 'BuiltIn', brandColor: 'text-purple-400', bgColor: 'bg-purple-400/10', borderColor: 'border-purple-400/30' },
  { key: 'venturefizz', label: 'VentureFizz', brandColor: 'text-cyan-400', bgColor: 'bg-cyan-400/10', borderColor: 'border-cyan-400/30' },
  { key: 'startups_gallery', label: 'Startups Gallery', brandColor: 'text-teal-400', bgColor: 'bg-teal-400/10', borderColor: 'border-teal-400/30' },
  { key: 'welcometothejungle', label: 'WTTJ', brandColor: 'text-pink-400', bgColor: 'bg-pink-400/10', borderColor: 'border-pink-400/30' },
];

const SOURCE_MAP = new Map(SOURCE_CONFIGS.map((c) => [c.key, c]));

/**
 * Normalize source key — maps all builtin_* variants to "builtin".
 */
export function normalizeSourceKey(key: string): string {
  if (key.startsWith('builtin_')) return 'builtin';
  return key;
}

/**
 * Get brand config for a source key. Handles builtin_* grouping.
 */
export function getSourceConfig(key: string): SourceBrandConfig | undefined {
  return SOURCE_MAP.get(normalizeSourceKey(key));
}

export { SOURCE_CONFIGS };
