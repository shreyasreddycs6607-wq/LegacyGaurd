import type { MouseEvent } from 'react'

const PAGE = 60, W = 84, H = 156, GAP = 8, TOP = 6, STEP = 2.4

/** One entry per source line: where its text starts and ends (columns 7-72), and whether the tests ran it. */
export function mapLines(source: string, hit: number[] = [], executable: number[] = []) {
  const hits = new Set(hit), exec = new Set(executable)
  return source.replace(/\n$/, '').split('\n').map((raw, i) => {
    const text = raw.slice(6, 72).trimEnd()
    const start = text.length - text.trimStart().length
    const n = i + 1
    return { n, start, end: text.length, state: exec.has(n) ? (hits.has(n) ? 'hit' : 'miss') : 'other' } as const
  })
}

const FILL = { hit: 'var(--color-map-hit)', miss: 'var(--color-map-miss)', other: 'var(--color-map-other)' }

/** The whole program as a printout, one bar per line of COBOL. Green ran, red did not, grey cannot be executed. */
export default function ProgramMap({ source, hit, executable, onPick, perRow = 6 }: {
  source: string; hit?: number[]; executable?: number[]; onPick?: (line: number) => void; perRow?: number
}) {
  const lines = mapLines(source, hit, executable)
  const pages = Math.ceil(lines.length / PAGE), cols = Math.min(perRow, pages), rows = Math.ceil(pages / cols)
  const ran = lines.filter((l) => l.state === 'hit').length, missed = lines.filter((l) => l.state === 'miss').length
  const pick = (page: number) => (e: MouseEvent<SVGGElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    const row = Math.round(((e.clientY - box.top) / box.height * H - TOP) / STEP)
    onPick?.(Math.min(lines.length, page * PAGE + Math.max(0, Math.min(PAGE - 1, row)) + 1))
  }
  return (
    <figure className="p-4">
      <svg viewBox={`0 0 ${cols * (W + GAP) - GAP} ${rows * (H + GAP) - GAP}`} className="w-full h-auto block" role="img"
        aria-label={`${lines.length} lines of COBOL: ${ran} ran, ${missed} did not`}>
        {Array.from({ length: pages }, (_, p) => (
          <g key={p} transform={`translate(${(p % cols) * (W + GAP)} ${Math.floor(p / cols) * (H + GAP)})`} onClick={pick(p)} className={onPick ? 'cursor-pointer' : ''}>
            <title>{`Lines ${p * PAGE + 1}-${Math.min(lines.length, (p + 1) * PAGE)}`}</title>
            <rect width={W} height={H} fill="var(--color-page)" stroke="var(--color-line)" strokeWidth="0.7" />
            {Array.from({ length: 13 }, (_, i) => [3, W - 3].map((x) => <circle key={`${i}${x}`} cx={x} cy={6 + i * 12} r={1.2} fill="var(--color-surface)" stroke="var(--color-rule)" strokeWidth="0.4" />))}
            {lines.slice(p * PAGE, (p + 1) * PAGE).map((l, i) => l.end > 0 && (
              <rect key={l.n} x={7 + l.start * 1.06} y={TOP + i * STEP} width={Math.max(1.5, (l.end - l.start) * 1.06)} height={1.7} fill={FILL[l.state]} style={{ transition: 'fill .7s ease-out' }} />
            ))}
          </g>
        ))}
      </svg>
      <figcaption className="flex flex-wrap gap-x-5 gap-y-1 mt-3 text-sm text-muted">
        <Key fill={FILL.hit}>{ran} lines ran</Key><Key fill={FILL.miss}>{missed} did not run yet</Key><Key fill={FILL.other}>Not executable</Key>
        {onPick && <span>Click a line to open it in the source.</span>}
      </figcaption>
    </figure>
  )
}

const Key = ({ fill, children }: { fill: string; children: React.ReactNode }) => (
  <span className="inline-flex items-center gap-1.5"><span className="w-4 h-1.5" style={{ background: fill }} />{children}</span>
)
