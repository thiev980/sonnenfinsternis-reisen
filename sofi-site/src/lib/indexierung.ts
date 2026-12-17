// Plan B: Welche Ortsseiten dürfen in den Google-Index?
// Gepflegt in src/data/index_freigabe.json (Freigabeliste, alles andere = noindex).
import freigabe from '../data/index_freigabe.json';

export type Sektion = 'sonnenfinsternis' | 'nordlicht';

/** true, wenn die Ortsseite indexiert werden darf (oder Plan B nicht aktiv ist). */
export function ortIndexierbar(sektion: Sektion, slug: string): boolean {
  if (!freigabe.aktiv) return true;
  return (freigabe[sektion] as string[]).includes(slug);
}

/** robots-Wert für Base.astro: undefined = Standard (index, follow). */
export function ortRobots(sektion: Sektion, slug: string): string | undefined {
  // "follow", damit Links von gesperrten Seiten auf die freigegebenen weiter zählen
  return ortIndexierbar(sektion, slug) ? undefined : 'noindex, follow';
}
