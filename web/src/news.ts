import type { Fact } from './facts'

/** New headlines for the panel on Home, read by the browser from Hacker News. Nothing about the visitor or their program is sent.
 *  Nobody here has checked them, so each one says so. Without a connection the panel shows the checked list alone. */
export type News = { incidents: Fact[]; updates: Fact[] }
type Story = { title?: string | null; url?: string | null; created_at?: string }

const KEEP = 5
const search = (query: string, points: number) =>
  `https://hn.algolia.com/api/v1/search_by_date?tags=story&hitsPerPage=40&restrictSearchableAttributes=title&typoTolerance=false&query=${query}&numericFilters=${encodeURIComponent(`points>${points}`)}`

/** The stories whose title really has the word, newest first, each with a link to the page it came from. */
export function headlines(hits: Story[], word: RegExp): Fact[] {
  const seen = new Set<string>()
  return hits.flatMap((h): Fact[] => {
    const title = h.title?.trim() ?? ''
    const day = new Date(h.created_at ?? '')
    if (!word.test(title) || title.length > 110 || seen.has(title) || !h.url?.startsWith('https://') || !URL.canParse(h.url) || isNaN(+day)) return []
    seen.add(title)
    return [{ title, url: h.url, text: 'New headline, not checked by LegacyGuard.', source: new URL(h.url).hostname.replace(/^www\./, ''),
      year: day.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) }]
  }).slice(0, KEEP)
}

/** Checked items and new headlines in turn, starting with a checked one. */
export function mix(checked: Fact[], fresh: Fact[]): Fact[] {
  return Array.from({ length: Math.max(checked.length, fresh.length) }, (_, i) => [checked[i], fresh[i]]).flat().filter(Boolean)
}

export async function loadNews(signal: AbortSignal): Promise<News> {
  const hits = async (url: string): Promise<Story[]> => {
    const r = await fetch(url, { signal, credentials: 'omit', referrerPolicy: 'no-referrer' })
    if (!r.ok) throw new Error(`Hacker News answered ${r.status}`)
    return (await r.json()).hits
  }
  const [outages, cobol, mainframe] = await Promise.all([hits(search('outage', 100)), hits(search('cobol', 5)), hits(search('mainframe', 5))])
  const newest = [...cobol, ...mainframe].sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''))
  return { incidents: headlines(outages, /\boutages?\b/i), updates: headlines(newest, /\b(cobol|mainframes?)\b/i) }
}
