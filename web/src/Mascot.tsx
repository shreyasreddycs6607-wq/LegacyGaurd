/** idle: waits. reading: a file or a question is being looked at. happy: recognised or loaded. worried: something is wrong. */
export type Mood = 'idle' | 'reading' | 'happy' | 'worried'

const GREEN = '#7fe0a3'

/** The coding agent built from the things this site is about: a terminal visor for a face, a punch card held in both hands. */
export default function Mascot({ mood = 'idle', className = '' }: { mood?: Mood; className?: string }) {
  const lamp = mood === 'worried' ? 'var(--color-warn-border)' : mood === 'happy' ? 'var(--color-map-hit)' : 'var(--color-accent)'
  const up = mood === 'happy'
  return (
    <svg viewBox="0 0 96 96" aria-hidden="true" className={`bot bot-${mood} ${className}`}>
      <ellipse cx="48" cy="92.5" rx="25" ry="2.5" fill="var(--color-ink)" opacity=".14" />
      <path d="M39 84v5.5M57 84v5.5" stroke="var(--color-ink)" strokeWidth="6" strokeLinecap="round" />
      <g className="bot-body">
        <path d="M48 16V9" stroke="var(--color-ink)" strokeWidth="3" strokeLinecap="round" />
        <circle className="bot-lamp" cx="48" cy="6.5" r="4.5" fill={lamp} />
        <circle cx="46.6" cy="5.1" r="1.3" fill="var(--color-surface)" opacity=".75" />
        <rect x="7" y="28" width="9" height="17" rx="4.5" fill="var(--color-accent)" /><rect x="80" y="28" width="9" height="17" rx="4.5" fill="var(--color-accent)" />

        {/* the body, then the card it holds */}
        <path d="M32 55h32a5 5 0 0 1 5 5v17a9 9 0 0 1-9 9H36a9 9 0 0 1-9-9V60a5 5 0 0 1 5-5z" fill="var(--color-ink)" />
        <path d="M31 62h38v20H26v-15z" fill="var(--color-card)" stroke="var(--color-card-edge)" strokeWidth="1.5" strokeLinejoin="round" />
        <path d="m38.5 67-5.5 5 5.5 5M56.5 67l5.5 5-5.5 5M49.6 65.8l-4.2 12.4" fill="none" stroke="var(--color-ink)" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
        <g fill="none" stroke="var(--color-accent)" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
          <path d={up ? 'M25 65Q13 64 11 53' : 'M25 61Q14 66 22.5 74'} /><path d={up ? 'M71 65Q83 64 85 53' : 'M71 61Q82 66 73.5 74'} />
        </g>

        <rect x="13" y="15" width="70" height="43" rx="15" fill="var(--color-ink)" />
        <path d="M25 19.5Q48 15.5 71 19.5" fill="none" stroke="var(--color-surface)" strokeWidth="2" strokeLinecap="round" opacity=".3" />
        <rect x="19" y="22.5" width="58" height="30" rx="9" fill="#0c1812" stroke="var(--color-map-hit)" strokeWidth="1.8" />
        <path d="M27 24.5h12l-9 26h-3q-6-1-6-7V31q0-5.500 6-6.500z" fill="var(--color-surface)" opacity=".06" />
        <Face mood={mood} />
      </g>
    </svg>
  )
}

function Face({ mood }: { mood: Mood }) {
  const line = { fill: 'none', stroke: GREEN, strokeWidth: 3.4, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (mood === 'happy') return <g {...line}><path d="M31 37q4-6.500 8 0M57 37q4-6.500 8 0" /><path d="M42 42.500q6 6 12 0" /></g>
  if (mood === 'worried') return <g {...line}><path d="M30.500 32.500l8-3M65.500 32.500l-8-3" strokeWidth="2.6" /><path d="M35.500 37.500v1.500M60.500 37.500v1.500" strokeWidth="5" /><path d="M43 47q5-4.500 10 0" strokeWidth="2.8" /></g>
  if (mood === 'reading') return <g><g className="bot-scan" fill={GREEN}><rect x="32" y="31" width="6.500" height="9" rx="2.5" /><rect x="53" y="31" width="6.500" height="9" rx="2.5" /></g><path className="bot-line" d="M33 46.500h30" {...line} strokeWidth="2.4" /></g>
  return <g><g className="bot-eyes" fill={GREEN}><rect x="31.500" y="29" width="7" height="11.500" rx="3" /><rect x="57.500" y="29" width="7" height="11.500" rx="3" /></g><path d="M43.500 45q4.500 3 9 0" {...line} strokeWidth="2.8" /></g>
}
