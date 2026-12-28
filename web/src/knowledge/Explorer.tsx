import { useState, useRef } from 'react'
import type { State, Ref, Node, Edge } from './types'
import { Button, Panel, Chip } from '../ui'

export default function Explorer({
  s,
  inspect,
  review,
}: {
  s: State
  inspect: (r: Ref) => void
  review: (id: string) => void
}) {
  const [filter, setFilter] = useState('')
  const [focus, setFocus] = useState('')
  const [query, setQuery] = useState('')
  const [zoom, setZoom] = useState(1)
  const drag = useRef<number[]>([])
  const a = s.static_analysis
  const nodes = new Map<string, Node>(a.nodes.map((n) => [n.id, n]))
  const edges: Edge[] = [...a.dependencies]
  for (const n of a.nodes)
    if (n.parent) edges.push({ source: n.parent, target: n.id, relation: 'CONTAINS', inferred: false })
  for (const r of s.rules)
    nodes.set(r.rule_id, {
      id: r.rule_id,
      name: r.rule_id + ' ' + r.title,
      kind: 'rule',
      source_refs: r.source_refs,
    })
  const matches = edges.filter(
    (e) =>
      (!filter || e.relation === filter) &&
      (!focus || [e.source, e.target].includes(focus)) &&
      [e.source, e.target].some((id) => nodes.get(id)?.name.toLowerCase().includes(query.toLowerCase())),
  )
  const selected = nodes.get(focus)
  function select(n: Node) {
    setFocus(n.id)
    if (n.kind === 'rule') review(n.id)
    else inspect(n.source_refs[0])
  }
  function box(id: string, x: number, y: number) {
    const n = nodes.get(id)
    if (!n) return null
    return (
      <g
        transform={`translate(${x},${y})`}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter') select(n)
        }}
        onClick={() => select(n)}
        className="cursor-pointer"
      >
        <title>{n.name}</title>
        <rect
          width="250"
          height="54"
          rx="5"
          fill={n.missing ? 'var(--color-fail-bg)' : focus === id ? 'var(--color-tint)' : 'var(--color-surface)'}
          stroke={n.missing ? 'var(--color-fail)' : 'var(--color-rule)'}
        />
        <text x="12" y="19" fontSize="11" fill="currentColor">
          {n.kind.toUpperCase()} {n.missing ? '• unresolved' : ''}
        </text>
        <text x="12" y="39" fontSize="13" fill="currentColor">
          {n.name.slice(0, 30)}
        </text>
      </g>
    )
  }
  return (
    <Panel title="Dependency explorer" actions={<Chip tone="neutral">{matches.length} edges</Chip>}>
      <div className="p-4 flex flex-wrap gap-2">
        <input placeholder="Find a node" value={query} onChange={(e) => setQuery(e.target.value)} />
        <select aria-label="Relationship" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All relationships</option>
          {[...new Set(edges.map((e) => e.relation))].map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <Button variant="secondary" onClick={() => setZoom(Math.max(0.5, zoom - 0.2))}>
          −
        </Button>
        <Button variant="secondary" onClick={() => setZoom(Math.min(2, zoom + 0.2))}>
          +
        </Button>
        <Button
          variant="secondary"
          onClick={() => {
            setFocus('')
            setQuery('')
            setFilter('')
            setZoom(1)
          }}
        >
          Reset
        </Button>
      </div>
      <p className="px-4 pb-3 text-sm">
        {selected
          ? 'Direct impact • ' + selected.name
          : 'Select a node to inspect incoming and outgoing relationships.'}{' '}
        Dashed lines indicate inferred links. Drag to pan.
      </p>
      <div
        className="overflow-auto max-h-[55vh] bg-page cursor-grab"
        onPointerDown={(e) => {
          drag.current = [e.clientX, e.clientY, e.currentTarget.scrollLeft, e.currentTarget.scrollTop]
        }}
        onPointerMove={(e) => {
          if (e.buttons === 1 && drag.current.length) {
            const [x, y, l, t] = drag.current
            e.currentTarget.scrollTo(l + x - e.clientX, t + y - e.clientY)
          }
        }}
        onPointerUp={() => {
          drag.current = []
        }}
      >
        {!matches.length ? (
          'No matching connections'
        ) : (
          <svg width={720 * zoom} height={matches.length * 68 * zoom}>
            <g transform={`scale(${zoom})`}>
              {matches.map((e, i) => (
                <g key={i} transform={`translate(0,${i * 68 + 5})`}>
                  {box(e.source, 10, 0)}
                  {box(e.target, 450, 0)}
                  <path
                    d="M260 32H448l-8 -5m8 5l-8 5"
                    fill="none"
                    stroke="currentColor"
                    strokeDasharray={e.inferred ? '4 4' : ''}
                  />
                  <text x="355" y="23" textAnchor="middle" fontSize="12" fill="currentColor">
                    {e.relation}
                  </text>
                </g>
              ))}
            </g>
          </svg>
        )}
      </div>
    </Panel>
  )
}
