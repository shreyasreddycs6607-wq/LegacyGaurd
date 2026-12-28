import Editor, { type OnMount } from '@monaco-editor/react'
import { useEffect, useRef } from 'react'

export type Focus = { start: number; end: number; nonce?: number } | null

/** Read-only source. Covered lines green, uncovered executable lines red, half-tested decisions amber, focus blue. */
export default function CodeView({ source, hit, executable, partial, wrong, focus, onPick, size = 13 }: {
  source: string; hit?: number[]; executable?: number[]; focus?: Focus; size?: number
  /** Decisions that ran with an arm no test took. */
  partial?: number[]
  /** Lines behind a value the translation got wrong. */
  wrong?: number[]
  onPick?: (line: number) => void
}) {
  const pick = useRef(onPick)
  useEffect(() => { pick.current = onPick })
  const ed = useRef<Parameters<OnMount>[0] | null>(null)
  const decos = useRef<any>(null)

  const paint = () => {
    if (!ed.current) return
    const hitSet = new Set(hit ?? []), half = new Set(partial ?? [])
    const list: any[] = (executable ?? []).map((n) => {
      const ok = hitSet.has(n), k = half.has(n) ? 'part' : ok ? 'hit' : 'miss'
      return { range: { startLineNumber: n, startColumn: 1, endLineNumber: n, endColumn: 1 },
        options: { isWholeLine: true, className: `lg-${k}`, linesDecorationsClassName: `lg-${k}-glyph`,
          // the scrollbar shows where covered and uncovered lines are in the whole program
          overviewRuler: { color: { part: '#c98a12', hit: '#2c9455', miss: '#d8574b' }[k], position: 7 } } }
    })
    const text = wrong?.length ? source.split('\n') : []
    for (const n of wrong ?? []) list.push({ range: { startLineNumber: n, startColumn: text[n - 1].length - text[n - 1].trimStart().length + 1, endLineNumber: n, endColumn: text[n - 1].trimEnd().length + 1 }, options: { inlineClassName: 'lg-wrong', overviewRuler: { color: '#ae201a', position: 2 } } })
    if (focus) list.push({ range: { startLineNumber: focus.start, startColumn: 1, endLineNumber: focus.end, endColumn: 1 }, options: { isWholeLine: true, className: 'lg-focus' } })
    if (decos.current) decos.current.set(list)
    else decos.current = ed.current.createDecorationsCollection(list)
  }

  useEffect(paint, [hit, executable, partial, wrong, focus])
  useEffect(() => { if (focus && ed.current) ed.current.revealLinesInCenter(focus.start, focus.end) }, [focus])

  return (
    <Editor
      height="100%"
      defaultLanguage="plaintext"
      value={source}
      theme="listing"
      beforeMount={(m) => m.editor.defineTheme('listing', { base: 'vs', inherit: true, rules: [], colors: { 'editor.background': '#fcfdfa', 'editor.foreground': '#14251d', 'editorLineNumber.foreground': '#7c9084' } })}
      options={{ readOnly: true, domReadOnly: true, minimap: { enabled: false }, fontSize: size, lineNumbers: 'on', scrollBeyondLastLine: false, renderLineHighlight: 'none', fontFamily: '"IBM Plex Mono", Consolas, ui-monospace, monospace' }}
      onMount={(e) => {
        ed.current = e; decos.current = null; paint()
        e.onMouseDown((ev) => { const n = ev.target.position?.lineNumber; if (n) pick.current?.(n) })
        if (focus) e.revealLinesInCenter(focus.start, focus.end)
        else { // open at the logic, not the licence header
          const n = source.split('\n').findIndex((l) => /PROCEDURE\s+DIVISION/i.test(l))
          if (n >= 0) e.revealLineNearTop(n + 1)
        }
      }}
    />
  )
}
