/** Hollerith code (IBM 029): the rows punched for one character, 12 and 11 being the two zones at the top. */
const SPECIAL: Record<string, number[]> = { ' ': [], '-': [11], '.': [12, 3, 8], '/': [0, 1], ',': [0, 3, 8], "'": [5, 8], '(': [12, 5, 8], ')': [11, 5, 8], '=': [6, 8] }
export function hollerith(ch: string): number[] {
  const c = ch.toUpperCase()
  if (c in SPECIAL) return SPECIAL[c]
  if (c >= '0' && c <= '9') return [+c]
  if (c >= 'A' && c <= 'I') return [12, c.charCodeAt(0) - 64]
  if (c >= 'J' && c <= 'R') return [11, c.charCodeAt(0) - 73]
  if (c >= 'S' && c <= 'Z') return [0, c.charCodeAt(0) - 81]
  return []
}

const ROWS = [12, 11, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
const X = (col: number) => 22 + col * 9.6
const Y = (row: number) => 44 + row * 23

/** An 80-column card punched with one line of COBOL. A new line punches a new card, column by column. */
export default function PunchCard({ text }: { text: string }) {
  const line = text.slice(0, 80)
  return (
    <svg viewBox="0 0 812 330" className="w-full h-auto block" role="img" aria-label={`Punched card reading: ${line.trim()}`}>
      <path d="M26 1 H804 a7 7 0 0 1 7 7 V322 a7 7 0 0 1 -7 7 H8 a7 7 0 0 1 -7 -7 V34 Z" fill="var(--color-card)" stroke="var(--color-card-edge)" strokeWidth="1.5" />
      {ROWS.slice(2).map((r, i) => (
        <text key={r} x={X(0)} y={Y(i + 2) + 12} fontSize="8.5" fontFamily="var(--font-mono)" fill="var(--color-card-print)" opacity="0.6"
          textLength={X(79) - X(0) + 5} lengthAdjust="spacing">{String(r).repeat(80)}</text>
      ))}
      <g key={line}>
        {[...line].map((ch, col) => (
          <g key={col} className="punch" style={{ animationDelay: `${col * 9}ms` }}>
            <text x={X(col) + 2.7} y={25} fontSize="10.5" textAnchor="middle" fontFamily="var(--font-mono)" fontWeight="600" fill="var(--color-ink)">{ch}</text>
            {hollerith(ch).map((r) => <rect key={r} x={X(col)} y={Y(ROWS.indexOf(r))} width={5.6} height={15} rx={0.8} fill="var(--color-ink)" />)}
          </g>
        ))}
      </g>
      {[1, 7, 8, 12, 72, 80].map((c) => <text key={c} x={X(c - 1) + 2.7} y={323} fontSize="8" textAnchor="middle" fontFamily="var(--font-mono)" fill="var(--color-card-print)">{c}</text>)}
    </svg>
  )
}
