import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { ApiError, type ModuleInfo, type PortfolioProgram, type Report, type Trace, type Recognised, type TranslateJob, type TranslateOptions } from './api'
import { BotAnswer, STARTERS, needsProgram } from './CobolBot'
import Answer, { pieces } from './Answer'
import { sortModules } from './screens/Home'
import { cluster, links } from './screens/Portfolio'
import { Bars, Figures } from './screens/Report'
import Logo from './Logo'
import { firstValueDiff, traceUrl } from './screens/Parity'
import { nearest, parseSpan, span, testsAt } from './screens/Trace'
import FactsPanel, { rowsAt } from './FactsPanel'
import { FACTS, INCIDENTS, UPDATES } from './facts'
import { headlines, loadNews, mix } from './news'
import Mascot from './Mascot'
import ProgramCard, { Convert } from './ProgramCard'
import { LINES, describe as describeUpload, nextStep, notHere, planFor, readFiles, toFiles, type Upload } from './recognised'
import { splitInputs, startWith, verdict } from './screens/Translate'
import { Button, Chip, ErrorPanel, Meter, buttonClass } from './ui'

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

describe('punched card and program map', () => {
  it('punches real Hollerith code', async () => {
    const { hollerith } = await import('./PunchCard')
    expect(['A', 'I', 'J', 'R', 'S', 'Z', '0', '4', '-', '.', ' '].map(hollerith)).toEqual(
      [[12, 1], [12, 9], [11, 1], [11, 9], [0, 2], [0, 9], [0], [4], [11], [12, 3, 8], []])
  })
  it('maps every source line to ran, did not run or not executable', async () => {
    const { mapLines, default: ProgramMap } = await import('./ProgramMap')
    const src = '000100 A.\n           MOVE 1 TO X.\n           STOP RUN.\n'
    expect(mapLines(src, [2], [2, 3]).map((l) => [l.n, l.start, l.state])).toEqual([[1, 1, 'other'], [2, 5, 'hit'], [3, 5, 'miss']])
    expect(html(<ProgramMap source={src} hit={[2]} executable={[2, 3]} />)).toContain('3 lines of COBOL: 1 ran, 1 did not')
  })
  it('marks only the digits that differ, lined up from the right', async () => {
    const { differing, firstValueDiff } = await import('./screens/Parity')
    expect(differing('12.50', '12.51').filter((c) => c.off).map((c) => c.ch)).toEqual(['1'])
    const d = (field: string, expected: string, actual: string) => ({ test_id: 'T1', file: 'F', record: 0, field, expected, actual })
    expect(firstValueDiff([d('(record)', 'present', 'missing'), d('TRAN-AMT', '12.50', '12.51')])?.field).toBe('TRAN-AMT')
    expect(firstValueDiff([d('return code', '0', '12')])).toBeUndefined()
  })
})

it('never rounds coverage up to 100%', async () => {
  const { wholePct } = await import('./ui')
  expect([99.7, 100, 95.7].map(wholePct)).toEqual(['99%', '100%', '95%'])
})

it('shows the smallest input with an empty record named and COBOL and Python side by side', async () => {
  const { Smallest } = await import('./screens/Parity')
  const out = html(<Smallest s={{ test_id: 'T7', records_before: 154, records: 2, runs: 58, finished: true, note: '', near: { file: 'TCATBALF', record: 0, field: 'TRAN-CAT-BAL', differs: '1000.40', matches: '1000.39' },
    inputs: { TCATBALF: [{ 'TRAN-CAT-BAL': '1000.40' }], ACCTFILE: [{}] },
    diff: { test_id: 'T7', file: 'TRANSACT', record: 0, field: 'TRAN-AMT', expected: '12.50', actual: '12.51' } }} />)
  for (const text of ['2', 'of 154 records in T7', '1000.40', 'one empty record', '1000.39', 'both programs agree', '12.50', '12.51', 'GnuCOBOL ran 58 times.']) expect(out).toContain(text)
})

it('lists where the original loses digits, or says that no accepted test shows it', async () => {
  const { LostResult } = await import('./screens/Parity')
  const lost = [{ line: 464, code: 'COMPUTE WS-MONTHLY-INT = ( TRAN-CAT-BAL * DIS-INT-RATE) / 1200', fields: ['WS-MONTHLY-INT'], tests: ['T1', 'T2', 'T3', 'T4', 'T5'] }]
  const out = html(<LostResult m={{ module: 'CBACT04C', watched: 62, tests: 5, lost }} />)
  for (const text of ['1 of 62 watched statements', '464', 'WS-MONTHLY-INT', 'T4 and 1 more']) expect(out).toContain(text)
  expect(html(<LostResult m={{ module: 'CBACT04C', watched: 62, tests: 1, lost: [] }} />)).toContain('No result was too big for its field in the 1 accepted test.')
})

it('says what only this test reaches or notices, and leaves rejected tests out of it', async () => {
  const { onlyHere } = await import('./ui')
  const { Keep } = await import('./screens/Review')
  const test = (id: string, decision: string, lines_hit: number[], arms_hit: string[]) => ({ id, decision, run: { lines_hit, arms_hit } }) as unknown as import('./api').TestCase
  const t = test('T1', 'accepted', [1, 2, 3], ['B01.then', 'B02.else'])
  expect(onlyHere(t, [t, test('T2', 'pending', [1, 2], ['B01.then']), test('T3', 'rejected', [3], ['B02.else'])])).toEqual({ arms: ['B02.else'], lines: [3] })
  expect(onlyHere(t, [t, test('T3', 'accepted', [1, 2, 3], ['B01.then', 'B02.else'])])).toEqual({ arms: [], lines: [] })
  const out = html(<Keep only={{ arms: ['B02.else'], lines: [3] }} planted={[{ line: 407, change: '>= became >' }]} />)
  for (const text of ['1 branch arm<', 'B02.else', 'L3', '1 planted bug<', 'L407', '&gt;= became &gt;']) expect(out).toContain(text)
  expect(html(<Keep only={{ arms: [], lines: [] }} planted={[]} />)).toContain('can still notice mistakes')
})

it('new inputs say what they showed, and a difference can be kept', async () => {
  const { Fresh } = await import('./screens/Parity')
  const base = { tests_run: 40, seed: 3, diffs: [], smallest: null }
  expect(html(<Fresh f={{ ...base, tests_passed: 40 }} />)).toContain('All 40 new inputs match GnuCOBOL')
  expect(html(<Fresh f={{ ...base, tests_run: 0, tests_passed: 0 }} />)).toContain('nothing to compare')
  const out = html(<Fresh f={{ ...base, tests_passed: 38, smallest: { test_id: 'new 4', records_before: 9, records: 1, runs: 8, finished: true, note: '', absent: ['XREFFILE'], inputs: { SYSIN: [{ 'PARM-VALUE': 'ABC' }] },
    diff: { test_id: 'new 4', file: 'program', record: null, field: 'return code', expected: '0', actual: '12' } } }} />)
  for (const text of ['2 of 40 new inputs show a difference', 'ABC', 'Keep this input as a test']) expect(out).toContain(text)
})

it('puts differences together that go wrong in the same way', async () => {
  const { groupDiffs } = await import('./screens/Parity')
  const d = (test_id: string, field: string, expected: string, actual: string) => ({ test_id, file: 'TRANSACT', record: 0, field, expected, actual })
  const got = groupDiffs([d('T1', '(record)', 'present', 'missing'), d('T1', 'TRAN-AMT', '12.50', '12.51'), d('T1', 'TRAN-AMT', '3.10', '3.11'), d('T2', 'TRAN-AMT', '-6.25', '-6.24'),
    d('T2', 'TRAN-AMT', '9.00', '8.00'), d('T3', 'CVV', '123', '07b'), d('T3', 'ID', '007', '7')])
  expect(got.map((g) => [g.first.field, g.how, g.count, g.tests.length])).toEqual([['TRAN-AMT', 'too high by 0.01 each time', 3, 2],
    ['(record)', 'record missing', 1, 1], ['TRAN-AMT', 'too low by 1.00', 1, 1], ['CVV', 'other text', 1, 1], ['ID', 'written differently', 1, 1]])
})

it('shows what another compiler setting changes, with invisible bytes named', async () => {
  const { DriftResult } = await import('./screens/Parity')
  const row = { what: '', problem: null, example: null, tests: [] }
  const eg = (field: string, expected: string, actual: string) => ({ test_id: 'T1', file: 'TRANSACT', record: 0, field, expected, actual })
  const out = html(<DriftResult m={{ tests: 9, settings: [{ ...row, name: 'Signs', flag: '-a', tests: ['T1', 'T2'], example: eg('TRAN-AMT', '-6.25', '6.25') },
    { ...row, name: 'Unset', flag: '-b', tests: ['T1'], example: eg('TRAN-DESC', 'x', 'x' + '\0'.repeat(76)) }, { ...row, name: 'Same', flag: '-c' }, { ...row, name: 'Odd', flag: '-d', problem: 'It does not compile: x' }] }} />)
  for (const text of ['2 of 9', '-6.25', '6.25', 'x [76 NUL]', '0 of 9', 'No accepted test shows a difference', 'It does not compile']) expect(out).toContain(text)
})

it('names the language that was checked, not always Python', async () => {
  const { Smallest } = await import('./screens/Parity')
  const s = { test_id: 'T1', records_before: 5, records: 1, runs: 3, finished: true, note: '', absent: [], near: null, inputs: {},
    diff: { test_id: 'T1', file: 'TRANSACT', record: 0, field: 'TRAN-AMT', expected: '12.50', actual: '12.51' } }
  expect(html(<Smallest s={s} name="Java" />)).toContain('from Java')
})

describe('translate any program', () => {
  const result = { code: '', round: 1, build_error: null, tests: [{}, {}], passed: 2, new_inputs: { run: 24, passed: 23 }, match: false }
  const job = (r: object) => ({ result: { ...result, ...r } }) as unknown as TranslateJob

  it('inputs typed by hand are split at --- and keep their lines', () => {
    expect(splitInputs('a\nb\n---\nc\n').map((t) => t.stdin)).toEqual(['a\nb\n', 'c\n'])
    expect(splitInputs('  ')).toEqual([])
  })

  it('an upload is named with its batch job, and a changed copy says so', () => {
    const w = { language: 'cobol', module: 'CBACT04C', match: 'same', changed_lines: 0, program_id: 'CBACT04C', kind: 'batch program', job: 'INTCALC' } as Recognised
    expect(describeUpload(w, 'COBOL')).toBe('CBACT04C, a batch program of AWS CardDemo, run by the batch job INTCALC. Calculates monthly interest.')
    expect(describeUpload({ ...w, match: 'changed', changed_lines: 2 }, 'COBOL')).toContain('changed copy: 2 lines differ')
    expect(describeUpload({ ...w, module: null, match: null, program_id: 'LOAN' }, 'COBOL')).toBe('LOAN, a batch program of your own')
    expect(describeUpload({ ...w, language: 'java', module: null, match: null }, 'Java')).toBe('A Java program')
  })

  it('a difference on a new input is not shown as a pass', () => {
    expect(verdict(job({}), 'Go')).toEqual({ tone: 'fail', text: '2 of 2 tests match the original, and 23 of 24 new inputs' })
    expect(verdict(job({ match: true, new_inputs: null }), 'Go')).toEqual({ tone: 'pass', text: '2 of 2 tests match the original' })
    expect(verdict(job({ build_error: 'x' }), 'Go').text).toBe('The Go program does not compile')
  })
})

describe('line by line', () => {
  const map = (c: [number, number], p: [number, number]) => ({ cobol_lines: c, python_lines: p, paragraph: 'X', covered_by_tests: [] })
  const maps = [map([188, 222], [80, 120]), map([464, 465], [23, 25]), map([462, 470], [111, 113])]

  it('picks the narrowest counterpart, from either side', () => {
    expect(nearest(maps, [464, 464])?.python_lines).toEqual([23, 25])
    expect(nearest(maps, [467, 467])?.python_lines).toEqual([111, 113])
    expect(nearest(maps, [112, 112], 'python_lines')?.cobol_lines).toEqual([462, 470])
    expect(nearest(maps, [600, 600])).toBeNull()
  })

  it('reads and writes line ranges', () => {
    expect(parseSpan('464-465')).toEqual([464, 465])
    expect(parseSpan('12')).toEqual([12, 12])
    for (const bad of [null, '', 'x', '1-2-3']) expect(parseSpan(bad)).toBeNull()
    expect([span([3, 3]), span([3, 9])]).toEqual(['L3', 'L3-9'])
  })

  it('lists the tests on a line, those that found a wrong value first', () => {
    const test = (id: string, lines_hit: number[]) => ({ id, lines_hit })
    const t = { tests: [test('T001', [464]), test('T002', [464, 465]), test('T003', [9])],
      failing: [{ test_id: 'T002', cobol_lines: [464, 465], steps: [] }] } as unknown as Trace
    expect(testsAt(t, [464, 464]).map((x) => [x.id, x.wrong])).toEqual([['T002', true], ['T001', false]])
  })

  it('a difference on Parity links to its lines', () => {
    const d = { test_id: 'T011', file: 'TRANSACT', record: 0, field: 'TRAN-AMT', expected: '12.50', actual: '12.51' }
    expect(traceUrl(firstValueDiff([d])!, 'bug')).toBe('/trace?t=bug&lang=python&test=T011&file=TRANSACT&field=TRAN-AMT')
  })
})

/** WCAG contrast of two #rrggbb colours. */
function contrast(a: string, b: string) {
  const lum = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0)
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p)
  return (x + 0.05) / (y + 0.05)
}

describe('CobolBot', () => {
  const reply = { answer: 'COBOL gives **12.50**.', links: [{ label: 'Behavior verification', to: '/parity' }, { label: 'All programs', to: '/portfolio' }], chips: [], source: 'facts' as const, model: null, problem: null }
  const show = (r: Partial<typeof reply> | object, loaded: boolean) => html(<MemoryRouter><BotAnswer reply={{ ...reply, ...r }} loaded={loaded} program="CBACT04C" load={() => {}} /></MemoryRouter>)

  it('offers first questions the server answers without a model', () => {
    const server = readFileSync(join(__dirname, '../../engine/cobolbot.py'), 'utf8')
    for (const q of STARTERS) expect(server).toContain(`("${q}"`)
  })

  it('links to a screen, and loads the program first where the screen needs one', () => {
    expect(show({}, true)).toContain('href="/parity"')
    const cold = show({}, false)
    expect(cold).toContain('Load CBACT04C and open Behavior verification')
    expect(cold).not.toContain('href="/parity"')
    expect(cold).toContain('href="/portfolio"')
    expect(needsProgram('/translate')).toBe(false)
  })

  it('says why no model answered, and which model wrote an answer', () => {
    expect(show({ problem: 'No Gemini credentials' }, true)).toContain('No Gemini credentials')
    expect(show({}, true)).not.toContain('saved facts')
    expect(show({ source: 'model', model: 'small' }, true)).toContain('Written by small')
  })

  it('has a mascot with four moods, hidden from screen readers and still when motion is not wanted', () => {
    const faces = (['idle', 'reading', 'happy', 'worried'] as const).map((mood) => html(<Mascot mood={mood} />))
    expect(new Set(faces).size).toBe(4)
    for (const f of faces) { expect(f).toContain('aria-hidden="true"'); expect(f).not.toMatch(/<image|href=/) }
    expect(css).toMatch(/prefers-reduced-motion: reduce\) { \.bot \* { animation: none !important; } }/)
  })
})

describe('Home: an uploaded program', () => {
  const what = (r: Partial<Recognised>): Recognised => ({ language: 'cobol', module: 'CBACT04C', match: 'same', changed_lines: 0, program_id: 'CBACT04C', kind: 'batch program', job: 'INTCALC',
    reads: ['TCATBALF'], writes: ['TRANSACT'], check: 'records', reason: '', contract: null, ...r })
  const RENAMED = { match: 'renamed', program_id: 'MYINT01' } as const, OWN = { match: null, program_id: 'MYBATCH', module: 'MYBATCH', job: null } as const
  const CICS = { module: null, match: null, program_id: 'MYSCR', kind: 'online program (CICS)', check: null, reason: 'It works with screens and CICS.' } as const
  const opt: TranslateOptions = { examples: [], own_code: true, max_source: 60000, languages: [{ id: 'rust', name: 'Rust', ext: '.rs', ready: true, reason: '' }, { id: 'csharp', name: 'C#', ext: '.cs', ready: false, reason: 'the .NET SDK is not installed on this server.' }] }
  const no = () => {}
  const card = (r: Partial<Recognised> | null, more: object = {}) => {
    const upload: Upload | null = r && { name: 'my.cbl', source: 'x', copybooks: {}, what: what(r), before: 'CBACT01C', wasLoaded: false }
    const id = r?.module ?? 'CBACT04C'
    return html(<ProgramCard upload={upload} id={id} info={{ id, name: id, status: 'ready', reason: '' }} loaded busy="" opt={opt} hand={null}
      onTest={no} onConvert={no} onAskConvert={no} onOriginal={no} onUndo={no} onAnother={no} {...more} />)
  }

  it('is loaded by itself only when it is the bundled program or a batch program of their own', () => {
    expect(planFor(what({}))).toBe('load')
    expect(planFor(what(RENAMED))).toBe('load')
    expect(planFor(what({ ...RENAMED, changed_lines: 3 }))).toBe('ask')
    expect(planFor(what({ match: 'changed', changed_lines: 1 }))).toBe('ask')
    expect(planFor(what(OWN))).toBe('upload')
    expect(planFor(what(CICS))).toBe('stuck')
    expect(planFor(what({ language: 'python', module: null, match: null, check: 'console' }))).toBe('convert')
    expect(planFor(what({ language: null, module: null, match: null, check: null }))).toBe('language')
  })

  it('same: says what it is, what it reads and writes, how it matched, and offers Undo', () => {
    const out = card({})
    for (const t of ['Recognised CBACT04C', 'Calculates monthly interest', 'TCATBALF', 'TRANSACT', 'Matched by its code', 'loaded and compiled', 'Undo', 'Choose another', 'What do you want to do?', 'Test this program', 'Convert it to another language']) expect(out).toContain(t)
    expect(card({}, { loaded: false })).not.toContain('loaded and compiled')
  })

  it('changed, or renamed with changed lines: counts them, loads nothing and asks', () => {
    for (const r of [{ match: 'changed', changed_lines: 1 }, { ...RENAMED, changed_lines: 1 }] as const) {
      const out = card(r)
      expect(out).toMatch(/1 line/)
      for (const t of ['did not load the original', 'Use the original CardDemo version', 'Convert my version']) expect(out).toContain(t)
      for (const t of ['loaded and compiled', 'Test this program', 'Undo']) expect(out).not.toContain(t)
    }
  })

  it('a batch program of their own is loaded as an upload', () => {
    const out = card(OWN)
    for (const t of ['Recognised MYBATCH', 'A batch program of your own.', 'not one of the CardDemo programs', 'MYBATCH is loaded and compiled', 'Test this program']) expect(out).toContain(t)
  })

  it('CICS, DB2, IMS or MQ: the server says why, and conversion is not offered', () => {
    const own = card(CICS)
    expect(own).toContain('An online program (CICS) of your own.')
    expect(own).toContain('It works with screens and CICS.')
    expect(own).not.toContain('What do you want to do?')
    const known = card({ module: 'COSGN00C', check: null, kind: 'online program (CICS)', reason: 'Not converted here yet.' })
    expect(known).toContain('Test this program')
    expect(known).toContain('Not converted here yet.')
    expect(known).not.toContain('Convert it to')
  })

  it('not COBOL: goes straight to the language question. Unknown: says what to do', () => {
    const py = card({ language: 'python', module: null, match: null, program_id: null, check: 'console' })
    expect(py).toContain('Which language do you want to convert it to?')
    expect(py).not.toContain('Test this program')
    expect(card({ language: null, module: null, match: null, program_id: null, check: null })).toContain('Use the usual ending')
  })

  it('names the missing copybook', () => {
    expect(nextStep('cobc could not compile a.cbl:\nA.cbl:10: error: CUSTREC: No such file or directory')).toContain('CUSTREC.cpy')
    expect(nextStep('A copybook is missing: AA, BB. Upload it with the program.')).toContain('AA.cpy, BB.cpy')
    expect(nextStep('cobc could not compile a.cbl:\nsyntax error')).toContain('Correct the lines')
  })

  it('reads the program with its copybooks, and refuses files it cannot use', async () => {
    const f = (n: string, t: string) => new File([t], n)
    const got = await readFiles([f('REC.cpy', 'c'), f('a.cbl', 'p')])
    expect(got).toEqual({ name: 'a.cbl', source: 'p', copybooks: { 'REC.cpy': 'c' } })
    expect((await readFiles([f('B.cpy', 'b')], got)).copybooks).toEqual({ 'REC.cpy': 'c', 'B.cpy': 'b' })
    expect(toFiles({ ...got, name: 'old.txt' }).map((x) => x.name)).toEqual(['old.txt.cbl', 'REC.cpy'])
    await expect(readFiles([f('e.cbl', '')])).rejects.toThrow('e.cbl is empty')
    await expect(readFiles([f('big.cbl', 'x'.repeat(1_000_001))])).rejects.toThrow('larger than 1 MB')
    await expect(readFiles([f('a.cbl', 'x'), f('b.cbl', 'x')])).rejects.toThrow('one program at a time')
    await expect(readFiles([f('only.cpy', 'x')])).rejects.toThrow('only a copybook')
    await expect(readFiles([f('a.out', 'a\0b')])).rejects.toThrow('not a text file')
  })

  it('a program picked by hand can be loaded and tested; one that cannot run says why', () => {
    const out = card(null, { loaded: false })
    for (const t of ['Not loaded yet', 'Test this program', 'Convert it to another language']) expect(out).toContain(t)
    const sub = card(null, { loaded: false, info: { id: 'CBSTM03B', name: 'CBSTM03B', status: 'subroutine', reason: 'Called by CBSTM03A.' } })
    expect(sub).toContain('Called by CBSTM03A.')
    expect(sub).not.toContain('Test this program')
  })

  it('the language list comes from the server, and one it cannot run is disabled with the reason', () => {
    const out = html(<Convert languages={opt.languages} ready refused="" disabled={false} onConvert={no} />)
    expect(out).toMatch(/<option value="rust">Rust<\/option>/)
    expect(out).toMatch(/<option value="csharp" disabled="">C#: the \.NET SDK is not installed/)
    expect(html(<Convert languages={opt.languages} ready refused="Not here." disabled={false} onConvert={no} />)).not.toContain('<select')
  })

  it('a server that takes no own code converts unchanged CardDemo programs only', () => {
    const closed = { ...opt, own_code: false }
    expect(notHere(closed, what({}))).toBe('')
    expect(notHere(closed, what({ match: 'changed', changed_lines: 1 }))).toContain('only the examples and unchanged CardDemo programs')
    expect(notHere(opt, what(CICS))).toBe(CICS.reason)
    expect(notHere(opt, what({}), 100_000)).toBe('')
    expect(notHere(opt, what({ check: 'console' }), 100_000)).toContain('60,000')
  })

  it('Convert code starts with the file, copybooks, program and language from Home', () => {
    const w = what({ language: 'python', check: 'console' })
    expect(startWith({ name: 'a.py', source: 'print(1)', copybooks: { X: 'y' }, what: w, to: 'rust' })).toEqual({ file: 'a.py', source: 'print(1)', books: { X: 'y' }, what: w, from: 'python', to: 'rust' })
    expect(startWith(null)).toEqual({ file: '', source: '', books: {}, what: null, from: 'cobol', to: '' })
  })
})

describe('Small change, big cost', () => {
  it('every item has a year or date and a source link', () => {
    for (const f of [...INCIDENTS, ...UPDATES, ...FACTS]) {
      expect(f.title && f.year && f.text && f.source).toBeTruthy()
      for (const u of [f.url, f.more?.url ?? f.url]) expect(new URL(u).protocol).toBe('https:')
    }
    expect([INCIDENTS, UPDATES, FACTS].map((x) => x.length)).toEqual([7, 3, 6])
    for (const f of UPDATES) expect(f.year).toMatch(/^\d{1,2} \w+ 20\d\d$/)
  })

  it('a step changes one row, and every item gets its turn', () => {
    expect([0, 1, 2, 3, 4].map((s) => rowsAt(s, [7, 3, 6]))).toEqual([[0, 0, 0], [1, 0, 0], [1, 1, 0], [1, 1, 1], [2, 1, 1]])
    const seen = [new Set<number>(), new Set<number>(), new Set<number>()]
    for (let s = -21; s < 21; s++) {
      const now = rowsAt(s, [7, 3, 6]), next = rowsAt(s + 1, [7, 3, 6])
      expect(now.filter((x, i) => x !== next[i])).toHaveLength(1)
      now.forEach((x, i) => seen[i].add(x))
    }
    expect(seen.map((x) => x.size)).toEqual([7, 3, 6])
  })

  it('shows one incident, one update and one fact, each linking to its source, and can be paused', () => {
    const out = html(<FactsPanel />)
    const shown = out.split('<li').slice(1).map((li) => li.split('[grid-area:1/1]').filter((x) => x.includes('fact-in')))
    expect(shown.map((x) => x.length)).toEqual([1, 1, 1])
    ;[INCIDENTS[0], UPDATES[0], FACTS[0]].forEach((f, i) => {
      expect(shown[i][0]).toContain(['Incident', 'Update', 'Fact'][i])
      expect(shown[i][0]).toContain(`href="${f.url}"`)
    })
    expect(out).toContain('>Pause<')
    expect(out).toContain('Saved items, checked by hand')
  })

  const story = (title: string, url: string | null = 'https://www.example.com/a') => ({ title, url, created_at: '2026-12-13T10:00:00Z' })

  it('takes only headlines with the word and a safe link, and says nobody checked them', () => {
    const got = headlines([story('Global Azure Outage'), story('An outrageous return'), story('Ask HN: outage?', null), story('Bad outage', 'javascript:alert(1)'), story('Global Azure Outage')], /\boutages?\b/i)
    expect(got).toEqual([{ title: 'Global Azure Outage', url: 'https://www.example.com/a', source: 'example.com', year: '13 Dec 2026', text: 'New headline, not checked by LegacyGuard.' }])
    expect(headlines(Array.from({ length: 9 }, (_, i) => story(`Outage ${i}`)), /outage/i)).toHaveLength(5)
    expect(mix(UPDATES, got).map((f) => f.title)).toEqual([UPDATES[0].title, 'Global Azure Outage', UPDATES[1].title, UPDATES[2].title])
  })

  it('sends only its fixed search words, and gives up when the site does not answer', async () => {
    const asked: string[] = []
    vi.stubGlobal('fetch', async (url: string) => { asked.push(url); return { ok: true, json: async () => ({ hits: [story('Laravel for COBOL'), story('Bank outage')] }) } })
    const news = await loadNews(new AbortController().signal)
    expect([news.incidents.map((f) => f.title), news.updates.map((f) => f.title)]).toEqual([['Bank outage'], ['Laravel for COBOL']])
    expect(asked.map((u) => new URL(u).searchParams.get('query'))).toEqual(['outage', 'cobol', 'mainframe'])
    vi.stubGlobal('fetch', async () => ({ ok: false, status: 503 }))
    await expect(loadNews(new AbortController().signal)).rejects.toThrow('503')
    vi.unstubAllGlobals()
  })
})

describe('An answer from CobolBot', () => {
  it('splits into text, bold and code', () => {
    expect(pieces('Open **Review**: `A = 1` now').map((p) => p.kind)).toEqual(['text', 'bold', 'text', 'code', 'text'])
  })

  it('never escapes into HTML', () => {
    const out = html(<Answer text="<img src=x>" />)
    expect(out).toContain('&lt;img')
    expect(out).not.toContain('<img')
  })
})

it('text on a status background is readable (4.5 to 1), as on the Parity result', () => {
  const colour = (name: string) => css.match(new RegExp(`--color-${name}:\\s*(#[0-9a-f]{6})`))![1]
  for (const s of ['pass', 'fail', 'warn']) for (const text of [s, 'ink']) expect(contrast(colour(text), colour(`${s}-bg`))).toBeGreaterThan(4.5)
})

describe('the redesigned screens', () => {
  it('the line counts are those of the source files', () => {
    const dir = join(__dirname, '../../samples')
    const files = readdirSync(dir).filter((f) => f.endsWith('.cbl'))
    expect(Object.fromEntries(files.map((f) => [f.slice(0, -4), readFileSync(join(dir, f), 'latin1').replace(/\r?\n$/, '').split(/\r?\n/).length]))).toEqual(LINES)
  })

  it('a link can look like a button, and the logo is decoration', () => {
    expect(html(<Button variant="secondary">x</Button>)).toContain(buttonClass('secondary'))
    expect(html(<Logo />)).toContain('aria-hidden="true"')
  })

  const p = (id: string, calls: string[], transfers: string[] = []) => ({ id, calls, transfers }) as unknown as PortfolioProgram
  it('the graph shows real links only: the most linked programs, or the selected one and its neighbours', () => {
    const rows = [p('A', ['CEE3ABD', 'B', 'B']), p('B', []), p('C', ['MQGET', 'MQPUT'], ['A']), p('D', ['CEE3ABD'])]
    const e = links(rows)
    expect(e).toEqual([{ from: 'A', to: 'B', kind: 'call' }, { from: 'C', to: 'MQ series', kind: 'call' }, { from: 'C', to: 'A', kind: 'transfer' }])
    expect(cluster(e, null).nodes).toEqual(['A', 'B', 'C', 'MQ series'])
    expect(cluster(e, 'B')).toEqual({ nodes: ['A', 'B'], more: 0 })
    expect(cluster(e, 'D').nodes).toEqual(['D'])
    expect(cluster(links([p('X', Array.from({ length: 12 }, (_, i) => `N${i}`))]), 'X')).toMatchObject({ more: 5 })
  })

  it('the report figures come from the measured rows', () => {
    const row = (source: string, arm_pct: number | null, wrong_expected: number | null = null) => ({ source, line_pct: 99.7, arm_pct, wrong_expected, gemini_calls: 0, tokens_in: 0, tokens_out: 0, seconds: 1, cost_usd: 0 })
    const rep = { rows: [row('sample_data', 53.3), row('baseline', 60.9, 88.1), row('legacyguard', 98.9)], runs: [{ source: 'legacyguard', ok: true, error: null, parity: { tests: 9, correct_passed: 9, bug_caught: true } }], assumptions: [], mutation: { module: 'CBACT04C', mutants: 41, of: 60, caught: 30, survivors: [], tests: 9, note: '' } } as unknown as Report
    const out = html(<Figures rep={rep} />)
    for (const t of ['98.9%', '+45.6 pts', '53.3%', 'vs 88.1% wrong', '30/41', 'demo bug caught']) expect(out).toContain(t)
    expect(html(<Figures rep={{ ...rep, mutation: null }} />)).toContain('Caught')
    const bars = html(<Bars rows={[...rep.rows.slice(0, 2), { ...rep.rows[2], arm_pct: null }]} />)
    expect(bars.indexOf('LegacyGuard loop')).toBeLessThan(bars.indexOf('Shipped sample data'))
    expect(bars).toContain('no branches')
  })
})
