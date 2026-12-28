import { useState } from 'react'
import { TOPICS, type Fact } from './facts'

/** Real failures, compiler releases and facts, each with its source. It changes only when a button is pressed. */
export default function FactsPanel({ start = 0 }: { start?: number }) {
  const [at, setAt] = useState(start)
  const { about, items } = TOPICS[at]
  return (
    <section aria-label="Small change, big cost" className="border border-rule bg-surface">
      <header className="px-4 pt-3 pb-2.5 border-b border-line">
        <div className="flex items-center gap-x-4 gap-y-2 flex-wrap">
          <h2 className="text-2xl font-semibold basis-full sm:basis-0 sm:flex-1 whitespace-nowrap">Small change, big cost</h2>
          <div role="group" aria-label="Show" className="flex">
            {TOPICS.map((t, i) => (
              <button key={t.id} aria-pressed={i === at} onClick={() => setAt(i)}
                className={`h-9 px-3 -ml-px border text-sm font-semibold first:rounded-l-[3px] last:rounded-r-[3px] ${i === at ? 'bg-ink text-page border-ink' : 'border-rule hover:bg-tint'}`}>{t.id}</button>
            ))}
          </div>
        </div>
        <p className="text-sm text-muted mt-1">{about}</p>
      </header>
      <ul className="px-4 py-1 2xl:columns-2 2xl:gap-8">{items.map((f) => <Item key={f.title} f={f} />)}</ul>
    </section>
  )
}

function Item({ f }: { f: Fact }) {
  const link = 'text-accent underline whitespace-nowrap'
  return (
    <li className="py-2 border-b border-line last:border-b-0 break-inside-avoid text-sm leading-5">
      <p className="flex items-baseline gap-3"><b className="font-display text-base flex-1">{f.title}</b><span className="font-mono text-[13px] text-muted whitespace-nowrap">{f.year}</span></p>
      <p>{f.text} {f.cost && <b>{f.cost}.</b>} <a className={link} href={f.url} target="_blank" rel="noreferrer">{f.source}</a>{f.more && <>, <a className={link} href={f.more.url} target="_blank" rel="noreferrer">{f.more.source}</a></>}</p>
    </li>
  )
}
