import { useEffect, useState } from 'react'
import { FACTS, INCIDENTS, UPDATES, type Fact } from './facts'
import { loadNews, mix, type News } from './news'

const SECONDS = 4
const REFRESH_MINUTES = 30

/** Which item each row shows. One step changes one row, from the top down, and the others stay as they are. */
export function rowsAt(step: number, counts: number[]): number[] {
  return counts.map((n, row) => ((Math.floor((step + counts.length - 1 - row) / counts.length) % n) + n) % n)
}

/** One incident, one update and one fact, each with its source. Every few seconds one of them changes. */
export default function FactsPanel() {
  const [step, setStep] = useState(0)
  const [news, setNews] = useState<News | null>(null)
  const [paused, setPaused] = useState(() => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [held, setHeld] = useState(false) // the mouse or the keyboard is in the panel: somebody is reading
  useEffect(() => {
    if (paused || held) return
    const t = setTimeout(() => setStep(step + 1), SECONDS * 1000)
    return () => clearTimeout(t)
  }, [step, paused, held])
  useEffect(() => {
    const stop = new AbortController()
    const load = () => { loadNews(stop.signal).then(setNews, () => { /* offline: what is shown stays */ }) }
    load()
    const t = setInterval(load, REFRESH_MINUTES * 60_000)
    return () => { stop.abort(); clearInterval(t) }
  }, [])
  const rows = [
    { name: 'Incident', items: mix(INCIDENTS, news?.incidents ?? []) },
    { name: 'Update', items: mix(UPDATES, news?.updates ?? []) },
    { name: 'Fact', items: FACTS },
  ]
  const now = rowsAt(step, rows.map((r) => r.items.length))
  const control = 'h-8 px-3 border border-rule rounded-md text-sm font-semibold hover:bg-tint'
  return (
    <section aria-label="Small change, big cost" className="border border-rule rounded-lg bg-surface"
      onMouseEnter={() => setHeld(true)} onMouseLeave={() => setHeld(false)} onFocus={(e) => setHeld(e.target.matches(':focus-visible'))} onBlur={() => setHeld(false)}>
      <header className="px-4 pt-3 pb-2.5 border-b border-line">
        <h2 className="text-xl font-semibold">Small change, big cost</h2>
        <p className="text-sm text-muted mt-1">Software that failed, news about COBOL, and why small differences matter. Not all of these were one-line changes.</p>
      </header>
      {/* A row holds all its items and shows one, so it is as tall as the longest and nothing jumps. */}
      <ul className="px-4 py-1">
        {rows.map((r, row) => (
          <li key={r.name} className="grid border-b border-line last:border-b-0">
            {r.items.map((f, i) => <Item key={f.title} name={r.name} f={f} shown={i === now[row]} />)}
          </li>
        ))}
      </ul>
      <footer className="px-4 py-2.5 border-t border-line flex items-center gap-2 flex-wrap">
        <button className={control} onClick={() => setStep(step - 1)}>Previous</button>
        <button className={control} onClick={() => setStep(step + 1)}>Next</button>
        <button className={control} onClick={() => setPaused(!paused)}>{paused ? 'Play' : 'Pause'}</button>
        <span className="sm:ml-auto text-sm text-muted">{news ? 'New headlines from Hacker News' : 'Saved items, checked by hand'}</span>
      </footer>
    </section>
  )
}

function Item({ name, f, shown }: { name: string; f: Fact; shown: boolean }) {
  const link = 'text-accent underline'
  return (
    <div className={`[grid-area:1/1] min-w-0 py-2 text-sm leading-5 ${shown ? 'fact-in' : 'invisible'}`}>
      <p className="flex justify-between gap-3 text-muted"><span>{name}</span><span className="font-mono text-[13px] whitespace-nowrap">{f.year}</span></p>
      <p className="font-display font-bold text-base leading-5 break-words">{f.title}</p>
      <p>{f.text} {f.cost && <b>{f.cost}.</b>} <a className={link} href={f.url} target="_blank" rel="noreferrer">Read more at {f.source}</a>{f.more && <>, <a className={link} href={f.more.url} target="_blank" rel="noreferrer">{f.more.source}</a></>}</p>
    </div>
  )
}
