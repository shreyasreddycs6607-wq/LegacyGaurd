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
const Y = (row: number) => 50 + row * 13
const SCALE = '01······10········20········30········40········50········60········70········80'

/** An 80-column card punched with one line of COBOL. A new line punches a new card, column by column.
 *  `live` is the column where typing starts: from there on, each character is punched the moment it is typed. */
export default function PunchCard({ text, live }: { text: string; live?: number }) {
  const line = text.slice(0, 80)
  return (
    <svg viewBox="0 0 816 238" className="w-full h-auto block" role="img" aria-label={`Punched card reading: ${line.trim()}`}>
      <path d="M26 5H815V237H5V26z" fill="var(--color-card-edge)" opacity=".35" />
      <path d="M22 1H811V233H1V22z" fill="var(--color-card)" stroke="var(--color-card-edge)" strokeWidth="2" />
      <text x={X(0)} y={24} fontSize="16" fontFamily="var(--font-mono)" fontWeight="700" letterSpacing=".6" fill="var(--color-card-print)">{line.trim().replace(/\s+/g, ' ').slice(0, 58)}</text>
      <text x={X(79) + 6} y={23} fontSize="12" textAnchor="end" fontFamily="var(--font-mono)" fontWeight="600" fill="var(--color-card-print)">80-COL CARD</text>
      <path d="M18 34H794" stroke="var(--color-card-edge)" />
      <g key={live == null ? line : 'live'}>
        {[...line].map((ch, col) => (
          <g key={col} className="punch" style={{ animationDelay: `${live != null && col >= live ? 0 : col * 9}ms` }}>
            {hollerith(ch).map((r) => <rect key={r} x={X(col)} y={Y(ROWS.indexOf(r))} width={6} height={10} rx={0.8} fill="var(--hole, var(--color-surface))" stroke="var(--color-card-edge)" />)}
          </g>
        ))}
      </g>
      <text x={X(0)} y={224} fontSize="12" fontFamily="var(--font-mono)" fill="var(--color-card-print)" textLength={X(79) - X(0) + 6} lengthAdjust="spacing">{SCALE}</text>
    </svg>
  )
}
