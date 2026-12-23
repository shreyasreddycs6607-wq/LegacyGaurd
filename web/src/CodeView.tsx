import Editor, { type OnMount } from '@monaco-editor/react'
import { useEffect, useRef } from 'react'

export type Focus = { start: number; end: number; nonce?: number } | null

/** Read-only COBOL source. Covered lines green, uncovered executable lines red, focus blue. */
export default function CodeView({ source, hit, executable, focus }: { source: string; hit?: number[]; executable?: number[]; focus?: Focus }) {
  const ed = useRef<Parameters<OnMount>[0] | null>(null)
  const decos = useRef<any>(null)

  const paint = () => {
    if (!ed.current) return
    const hitSet = new Set(hit ?? [])
    const list: any[] = (executable ?? []).map((n) => {
      const ok = hitSet.has(n)
      return { range: { startLineNumber: n, startColumn: 1, endLineNumber: n, endColumn: 1 },
        options: { isWholeLine: true, className: ok ? 'lg-hit' : 'lg-miss', linesDecorationsClassName: ok ? 'lg-hit-glyph' : 'lg-miss-glyph',
          // the scrollbar shows where covered and uncovered lines are in the whole program
          overviewRuler: { color: ok ? '#2c9455' : '#d8574b', position: 7 } } }
    })
    if (focus) list.push({ range: { startLineNumber: focus.start, startColumn: 1, endLineNumber: focus.end, endColumn: 1 }, options: { isWholeLine: true, className: 'lg-focus' } })
    if (decos.current) decos.current.set(list)
    else decos.current = ed.current.createDecorationsCollection(list)
  }

  useEffect(paint, [hit, executable, focus])
  useEffect(() => { if (focus && ed.current) ed.current.revealLinesInCenter(focus.start, focus.end) }, [focus])

  return (
    <Editor
      height="100%"
      defaultLanguage="plaintext"
      value={source}
      theme="listing"
      beforeMount={(m) => m.editor.defineTheme('listing', { base: 'vs', inherit: true, rules: [], colors: { 'editor.background': '#fcfdfa', 'editor.foreground': '#14251d', 'editorLineNumber.foreground': '#7c9084' } })}
      options={{ readOnly: true, domReadOnly: true, minimap: { enabled: false }, fontSize: 13, lineNumbers: 'on', scrollBeyondLastLine: false, renderLineHighlight: 'none', fontFamily: '"IBM Plex Mono", Consolas, ui-monospace, monospace' }}
      onMount={(e) => {
        ed.current = e; paint()
        if (focus) e.revealLinesInCenter(focus.start, focus.end)
        else { // open at the logic, not the licence header
          const n = source.split('\n').findIndex((l) => /PROCEDURE\s+DIVISION/i.test(l))
          if (n >= 0) e.revealLineNearTop(n + 1)
        }
      }}
    />
  )
}
