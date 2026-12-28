import type { ReactNode } from 'react'

const PIECE = /(\*\*[^*\n]+\*\*|`[^`\n]+`)/
/** An answer in pieces: plain text, **bold** and `code`. */
export function pieces(text: string): { kind: 'text' | 'bold' | 'code'; text: string }[] {
  return text.split(PIECE).filter(Boolean).map((p) =>
    !PIECE.test(p) ? { kind: 'text', text: p } : p.startsWith('**') ? { kind: 'bold', text: p.slice(2, -2) } : { kind: 'code', text: p.slice(1, -1) })
}

/** The text of one CobolBot answer, line by line. */
export default function Answer({ text }: { text: string }) {
  const line = (l: string) => pieces(l).map((p, i): ReactNode =>
    p.kind === 'bold' ? <b key={i}>{p.text}</b> : p.kind === 'code' ? <code key={i} className="font-mono text-[13px] bg-elevated px-1 break-words">{p.text}</code> : p.text)
  return (
    <div className="text-[15px] leading-6 space-y-1">
      {text.split('\n').filter((l) => l.trim()).map((l, i) => /^\s*[-*] /.test(l)
        ? <p key={i} className="pl-4 -indent-3">{'• '}{line(l.replace(/^\s*[-*] /, ''))}</p>
        : <p key={i} className={/^\s{2}/.test(l) ? 'pl-4' : ''}>{line(l.trim())}</p>)}
    </div>
  )
}
