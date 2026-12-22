import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ApiError, type ModuleInfo } from './api'
import { sortModules } from './screens/Home'
import { Button, Chip, ErrorPanel, Meter } from './ui'

const html = (el: React.ReactElement) => renderToStaticMarkup(el)
const css = readFileSync(join(__dirname, 'index.css'), 'utf8')

describe('status colours', () => {
  it.each([
    ['pass', 'text-pass', 'bg-pass-bg', 'border-pass-border'],
    ['fail', 'text-fail', 'bg-fail-bg', 'border-fail-border'],
    ['warn', 'text-warn', 'bg-warn-bg', 'border-warn-border'],
  ] as const)('Chip %s uses its own status colour, background and border', (tone, text, bg, border) => {
    const out = html(<Chip tone={tone}>x</Chip>)
    for (const c of [text, bg, border]) expect(out).toContain(c)
  })

  it('neutral and accent chips use no status colour', () => {
    for (const tone of ['neutral', 'accent'] as const)
      expect(html(<Chip tone={tone}>x</Chip>)).not.toMatch(/(pass|fail|warn)/)
  })

  it('Accept and Reject buttons are green and red', () => {
    expect(html(<Button variant="pass">Accept</Button>)).toContain('text-pass')
    expect(html(<Button variant="danger">Reject</Button>)).toContain('text-fail')
  })

  it('ErrorPanel is a red alert that names the error code', () => {
    const out = html(<ErrorPanel error={new ApiError('compile_error', 'line 14')} />)
    expect(out).toContain('role="alert"')
    expect(out).toContain('bg-fail-bg')
    expect(out).toContain('[compile_error]')
    expect(html(<ErrorPanel error={null} />)).toBe('')
  })

  it('Meter shows one decimal and never overflows its bar', () => {
    const out = html(<Meter label="Lines" pct={123.456} />)
    expect(out).toContain('123.5%')
    expect(out).toContain('width:100%')
  })

  it('every status token the components use is defined in index.css', () => {
    for (const s of ['pass', 'fail', 'warn'])
      for (const suffix of ['', '-bg', '-border']) expect(css).toMatch(new RegExp(`--color-${s}${suffix}:\\s*#[0-9a-f]{6}`))
  })

  it('no screen uses light-mode status backgrounds on the dark theme', () => {
    const files = (d: string): string[] => readdirSync(d).flatMap((f) => {
      const p = join(d, f)
      return statSync(p).isDirectory() ? files(p) : /\.tsx$/.test(f) && !f.endsWith('.test.tsx') ? [p] : []
    })
    const offenders = files(__dirname).filter((f) => /\bbg-(red|green|amber)-50\b/.test(readFileSync(f, 'utf8')))
    expect(offenders).toEqual([])
  })
})

describe('wording', () => {
  it('no screen claims a guarantee or equivalence; results are evidence within the tested inputs', () => {
    const files = (d: string): string[] => readdirSync(d).flatMap((f) => {
      const p = join(d, f)
      return statSync(p).isDirectory() ? files(p) : /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f) ? [p] : []
    })
    const offenders = files(__dirname).filter((f) => /guarant|equivalen/i.test(readFileSync(f, 'utf8')))
    expect(offenders).toEqual([])
  })

  it('Home lists runnable programs first, then the subroutine, then unsupported ones', () => {
    const m = (id: string, status: ModuleInfo['status']) => ({ id, name: id, status, reason: '' })
    const ids = sortModules([m('COSGN00C', 'unsupported'), m('CBSTM03B', 'subroutine'), m('CBTRN02C', 'ready'), m('CBACT01C', 'ready')]).map((x) => x.id)
    expect(ids).toEqual(['CBACT01C', 'CBTRN02C', 'CBSTM03B', 'COSGN00C'])
  })
})

describe('explain why', () => {
  it('checks the lines a rationale cites against the parser', async () => {
    const { lineClaims } = await import('./ui')
    const got = lineClaims('Reaches line 233 (L230 is the IF); see lines 400-401 and line 999.', { start: 232, end: 235 }, 230, [400])
    expect(got).toEqual([
      { line: 230, status: 'target' }, { line: 233, status: 'target' },
      { line: 400, status: 'reached' }, { line: 401, status: 'contradicted' }, { line: 999, status: 'contradicted' },
    ])
    expect(lineClaims('no numbers here', undefined, undefined)).toEqual([])
  })
  it('lists the paragraphs a run went through', async () => {
    const { paragraphsRun } = await import('./ui')
    expect(paragraphsRun([{ name: 'A', start: 1, end: 5 }, { name: 'B', start: 6, end: 9 }, { name: 'C', start: 10, end: 12 }], [2, 11])).toEqual(['A', 'C'])
  })
})
