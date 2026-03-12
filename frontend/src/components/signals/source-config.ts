export interface SourceBrandConfig {
  key: string;
  label: string;
  brandColor: string;
  bgColor: string;
  borderColor: string;
}

const SOURCE_CONFIGS: SourceBrandConfig[] = [
  { key: 'linkedin', label: 'LinkedIn', brandColor: 'text-blue-500', bgColor: 'bg-blue-500/20', borderColor: 'border-blue-500/40' },
  { key: 'techcrunch', label: 'TechCrunch', brandColor: 'text-green-500', bgColor: 'bg-green-500/20', borderColor: 'border-green-500/40' },
  { key: 'yc', label: 'Y Combinator', brandColor: 'text-orange-500', bgColor: 'bg-orange-500/20', borderColor: 'border-orange-500/40' },
  { key: 'a16z', label: 'A16Z', brandColor: 'text-red-500', bgColor: 'bg-red-500/20', borderColor: 'border-red-500/40' },
  { key: 'builtin', label: 'BuiltIn', brandColor: 'text-purple-500', bgColor: 'bg-purple-500/20', borderColor: 'border-purple-500/40' },
  { key: 'venturefizz', label: 'VentureFizz', brandColor: 'text-cyan-500', bgColor: 'bg-cyan-500/20', borderColor: 'border-cyan-500/40' },
  { key: 'startups_gallery', label: 'Startups Gallery', brandColor: 'text-teal-500', bgColor: 'bg-teal-500/20', borderColor: 'border-teal-500/40' },
  { key: 'welcometothejungle', label: 'WTTJ', brandColor: 'text-pink-500', bgColor: 'bg-pink-500/20', borderColor: 'border-pink-500/40' },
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
