import { Fragment, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, moduleRef, type Diff, type Drift, type FixSuggestion, type FreshResult, type Language, type LostDigits, type MutationScore, type SmallestInput, type TranslationSource, type TryResult } from '../api'
import { useStore } from '../store'
import { Button, Empty, ErrorPanel, Panel, SkeletonRows } from '../ui'

/** Programs with a Python translation checked against GnuCOBOL, and the one-line bug planted in each copy. */
export const BUGS: Record<string, [string, string]> = {
  CBACT04C: ['rounding bug', 'Identical except one line: interest uses round(x, 2) instead of truncation. It still runs.'],
  CBACT02C: ['CVV bug', 'Shows CARD-CVV-CD in hex, so 123 reads 07b.'],
  CBACT03C: ['width bug', 'Shows XREF-ACCT-ID with 10 digits instead of 11.'],
  CBCUS01C: ['float bug', 'Shows CUST-FICO-CREDIT-SCORE as a float, so 750 reads 750.0.'],
  CBTRN01C: ['lookup bug', 'Drops leading zeros from card numbers in the XREF table, so those cards are not found.'],
  CBTRN02C: ['limit bug', 'Uses > where the program uses >= for the credit limit, so a transaction exactly at the limit is rejected.'],
  CBTRN03C: ['end-date bug', 'Treats the end of the date range as exclusive, so a transaction on the last day ends the report early.'],
  CBACT01C: ['tidy-up bug', 'Writes the account\'s own cycle debit where the original keeps the value left from the previous record.'],
  CBEXPORT: ['sign bug', 'Exports transaction amounts without their sign, so refunds become charges.'],
  CBIMPORT: ['silent-skip bug', 'Counts records of an unknown type but never writes them to the error file.'],
  CBSTM03A: ['table bug', 'Gives the transaction table room to spare, so a card with more than 10 transactions no longer spills into the next card\'s slot as the original does.'],
  CSUTLDTC: ['leap-year bug', 'Forgets the century rule, so 1900-02-29 and 2100-02-29 pass as valid dates.'],
  COBSWAIT: ['validation bug', 'Fails with return code 12 on a non-numeric wait time; the original carries on.'],
  CBPAUP0C: ['tidied-typo bug', 'Corrects what looks like a typing mistake: the program checks the approved counter twice and never the declined one, so summaries it deletes are kept.'],
  COACCT01: ['wrong-field bug', 'Answers with the cash credit limit where the caller asked for the credit limit.'],
  COACTUPC: ['wrong-field bug', 'Reads the credit limit into the cash credit limit too.'],
  COACTVWC: ['social security bug', 'Shows digits 5 and 6 of the social security number in the middle, where the program shows 4 and 5.'],
  COADM01C: ['first-digit bug', 'Reads only the first digit of the menu choice, so 02 becomes 0 and is refused.'],
  COBIL00C: ['zero-balance bug', 'Uses < where the program uses <=, so an account that owes nothing gets a payment of 0.00.'],
  COBTUPDT: ['return-code bug', 'Reports a bad record and still ends with return code 0; the original ends with 4.'],
  COCRDLIC: ['page-size bug', 'Shows 6 cards on a page where the program shows 7.'],
  COCRDSLC: ['both-blank bug', 'Asks for search values as soon as one of the two is blank; the program does so only when both are.'],
  COCRDUPC: ['month bug', 'Accepts months 1 to 11, so a card that expires in December is refused.'],
  CODATE01: ['label bug', 'Sends the time in front of the date in the reply.'],
  COMEN01C: ['last-option bug', 'Uses >= where the program uses > for the number of menu options, so the last option is refused.'],
  COPAUA0C: ['credit bug', 'Looks at the whole credit limit and forgets what the customer already owes, so it approves too much.'],
  COPAUS0C: ['time bug', 'Shows the hour in the place of the minutes, so 14:35:10 reads 14:14:10.'],
  COPAUS1C: ['wrong-amount bug', 'Shows the amount asked for where the program shows the amount approved, so a declined payment looks paid.'],
  COPAUS2C: ['time bug', 'Uses the stored time as it is; the program keeps it as 999999999 minus the time.'],
  CORPT00C: ['month-end bug', 'Ends the monthly report on the first day of the next month, not on the last day of this one.'],
  COSGN00C: ['password bug', 'Lets a known user in with any password.'],
  COTRN00C: ['page-size bug', 'Fills 9 lines of the page where the program fills 10.'],
  COTRN01C: ['wrong-date bug', 'Shows the day a transaction was processed as the day it was made.'],
  COTRN02C: ['number bug', 'Gives the new transaction the number after next, so the numbers have gaps.'],
  COTRTLIC: ['counting bug', 'Counts the lines to update twice and the lines to delete not at all.'],
  COTRTUPC: ['leading-zero bug', 'Turns the leading zero of the type code into a space, so 07 becomes 7 and is not found.'],
  COUSR00C: ['page-size bug', 'Fills 9 lines of the page where the program fills 10.'],
  COUSR01C: ['swapped-name bug', 'Saves the first name as the last name too.'],
  COUSR02C: ['lost-change bug', 'Checks the user type the wrong way round, so a new type is not saved.'],
  COUSR03C: ['wrong-field bug', 'Shows the first name in the place of the last name on the delete screen.'],
  DBUNLDGS: ['child-record bug', 'Writes the summary again where the program writes the details that belong to it.'],
  PAUDBLOD: ['lost-details bug', 'Stops at the first detail record, so the others are never loaded.'],
  PAUDBUNL: ['lost-key bug', 'Writes the details without the account they belong to.'],
}

/** The planted bug in the languages other than Python, where it is not the one in the Python copy. */
const OTHER_BUGS: Record<string, string> = {
  CBACT04C: 'It rounds the interest.',
  CBACT01C: 'It writes the credit limit in the place of the cash credit limit.',
  CBACT02C: 'It shows each card from its second character, as if counting started at 0.',
  CBACT03C: 'It shows each record from its second character when it reads it, as if counting started at 0.',
  CBCUS01C: 'It shows each customer in upper case when it reads the record.',
  CBEXPORT: 'It turns the sign of the transaction amounts round, so refunds become charges.',
  CBSTM03A: 'It never looks at the last card in the table, so the transactions of that card are missing from the statement.',
  CBTRN01C: 'It loses the last digit of the card number before it looks the card up.',
  COBSWAIT: 'It puts the wait time in the return code.',
  CSUTLDTC: 'It always ends with return code 0, so a caller takes every date for a valid one.',
}

export default function Parity() {
  const s = useStore()
  const nav = useNavigate()
  const [tr, setTr] = useState<'correct' | 'bug'>(s.parity?.translation ?? 'correct')
  const [lang, setLang] = useState(s.parity?.language ?? 'python')
  const [langs, setLangs] = useState<Language[]>([])
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [fix, setFix] = useState<FixSuggestion | null>(null)
  const [mut, setMut] = useState<MutationScore | null>(null)
  const [small, setSmall] = useState<SmallestInput | null>(null)
  const [fresh, setFresh] = useState<FreshResult | null>(null)
  const res = s.parity?.translation === tr && (s.parity.language ?? 'python') === lang ? s.parity : null
  const mid = moduleRef.id
  // An uploaded program has no planted bug, only the translation the server wrote for it by rule, if it could.
  const [own, setOwn] = useState<{ id: string; why?: string } | null>(null)
  const uploaded = !BUGS[mid] && own?.id === mid && !own.why
  const bug = BUGS[mid] ?? (uploaded ? ['', ''] : undefined)
  const other = langs.find((l) => l.id === lang)
  const name = other?.name ?? 'Python'
  const file = other?.file ?? `translations/${uploaded ? 'uploaded/' : ''}${mid.toLowerCase()}${tr === 'bug' ? '_bug' : ''}.py`

  const run = async (which = tr, on = lang) => {
    setBusy(true); setErr(null)
    setFix(null); setSmall(null); setFresh(null)
    try { s.setParity(await api.parity(which, on)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  useEffect(() => { api.languages().then(setLangs).catch(setErr) }, [])

  // Arriving with accepted tests and no result: run the selected translation rather than show an empty panel.
  useEffect(() => { if (!s.parity && s.accepted > 0 && bug) run() }, [s.accepted, uploaded]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (BUGS[mid]) return
    setTr('correct')
    api.translation().then(() => setOwn({ id: mid })).catch((e) => setOwn({ id: mid, why: e instanceof Error ? e.message : String(e) }))
  }, [mid])

  const mutate = async () => {
    setBusy(true); setErr(null)
    try { setMut(await api.mutation()) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  const shrink = async () => {
    setBusy(true); setErr(null)
    try { setSmall(await api.smallest(tr, lang)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  const tryFresh = async () => {
    setBusy(true); setErr(null)
    try { setFresh(await api.fresh(tr, lang)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  const suggest = async () => {
    setBusy(true); setErr(null)
    try { setFix(await api.suggestFix(tr)) } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  return (
    <div className="px-4 lg:px-7 py-7 space-y-5 max-w-[1240px]">
      <h1 className="text-[2.4rem] leading-tight">Parity check: {name} translation vs. GnuCOBOL</h1>
      <p className="text-muted max-w-3xl">The same accepted tests ran on GnuCOBOL (the old COBOL). Now they run on the new {name} code. Any difference is listed below.</p>
      {!bug ? <Panel><Empty>{own?.id === mid && own.why ? own.why : `No Python translation of ${mid} has been checked against GnuCOBOL yet.`} The tests of {mid} can still be checked below, on the COBOL itself.</Empty></Panel> : <>
      <Panel title="Choose the new code to test">
        {langs.length > 0 && (
          <div className="p-3 pb-0 flex items-center gap-2 flex-wrap" role="group" aria-label="Language of the translation">
            {[{ id: 'python', name: 'Python', ready: true, reason: '' }, ...langs].map((l) => (
              <button key={l.id} disabled={busy || !l.ready} aria-pressed={lang === l.id} title={l.reason || undefined} onClick={() => { setLang(l.id); run(tr, l.id) }}
                className={`px-3 py-1.5 text-sm border border-rule rounded-md disabled:opacity-60 ${lang === l.id ? 'bg-accent text-page' : 'bg-surface hover:bg-elevated'}`}>{l.name}</button>
            ))}
          </div>
        )}
        <div className="p-3 flex items-center gap-4 flex-wrap">
          <div className="flex border border-rule rounded-md overflow-hidden">
            {(uploaded ? ['correct'] as const : ['correct', 'bug'] as const).map((k) => (
              <button key={k} onClick={() => { setTr(k); run(k) }}
                className={`px-3 py-1.5 text-sm ${tr === k ? 'bg-accent text-page' : 'bg-surface hover:bg-elevated'}`}>
                {k === 'correct' ? 'Correct translation' : `Translation with planted ${other && OTHER_BUGS[mid] ? 'bug' : bug[0]}`}
              </button>
            ))}
          </div>
          <span className="font-mono text-sm" title="The new code is read from this file in the project">{file}</span>
          <Button variant="secondary" onClick={() => run()} disabled={busy}>{busy ? 'Running…' : 'Re-run'}</Button>
        </div>
        <p className="px-3 pb-3 text-sm text-muted">
          {other ? (tr === 'bug' ? `The same program with line ${other.bug.line} changed. ${OTHER_BUGS[mid] ?? bug[1]} It still compiles and runs.` : mid !== 'CBACT04C' ? `Written from the COBOL by rule, paragraph by paragraph. No AI wrote it. The ${name} program works out every value itself. Only for files and for CICS, DB2, IMS and MQ does it ask the stand-in the original also runs on.` : 'A separate program that reads the same input files and writes its own output files. It works in whole cents and cuts off the rest, like COBOL COMPUTE without ROUNDED.') : uploaded ? 'Written from your program by rule, not by AI. Parity is the check that it behaves like the original.' : tr === 'bug' ? bug[1] : mid === 'CBACT04C' ? 'Uses Decimal with ROUND_DOWN, like COBOL COMPUTE without ROUNDED.' : 'Matches GnuCOBOL on the sample data; the accepted tests check it further.'}
        </p>
        {other && tr === 'bug' && (
          <div className="px-3 pb-3 space-y-1">
            <pre className="font-mono text-[13px] bg-pass-bg border-l-4 border-pass p-2 overflow-x-auto">{other.bug.original}</pre>
            <pre className="font-mono text-[13px] bg-fail-bg border-l-4 border-fail p-2 overflow-x-auto">{other.bug.changed || '(this line is left out)'}</pre>
          </div>
        )}
        {other && <details key={lang} className="border-t border-line"><summary className="cursor-pointer px-3 py-2 text-sm font-medium">Show the {name} code</summary>
          <pre className="font-mono text-[13px] px-3 pb-3 overflow-auto max-h-[420px]">{other.source}</pre></details>}
      </Panel>
      <ErrorPanel error={err} onRetry={() => run()} />

      {busy && !res ? <Panel><SkeletonRows rows={3} cols={6} /></Panel> : !res ? (
        <Panel><Empty>Select a translation above to run all accepted tests against it.</Empty></Panel>
      ) : (
        <Panel title="Result">
          <div className={`px-5 py-4 flex items-center gap-5 border-b border-line border-l-4 ${res.tests_passed === res.tests_run ? 'border-l-pass bg-pass-bg' : 'border-l-fail bg-fail-bg'}`}>
            <span className={`font-mono text-4xl font-semibold tnum ${res.tests_passed === res.tests_run ? 'text-pass' : 'text-fail'}`}>{res.tests_passed}/{res.tests_run}</span>
            <div>
              <div className={`font-semibold text-[17px] ${res.tests_passed === res.tests_run ? 'text-pass' : 'text-fail'}`}>{res.tests_passed === res.tests_run ? 'Every accepted test matches GnuCOBOL' : `${res.tests_run - res.tests_passed} accepted test${res.tests_run - res.tests_passed === 1 ? '' : 's'} found a difference`}</div>
              <div className="text-sm text-ink mt-0.5">{res.diffs.length} field differences. Clock fields such as TRAN-PROC-TS are masked.{res.not_compared ? ` ${res.not_compared} accepted tests that make a file operation fail are not compared: the translation has no file operations.` : ''}</div>
            </div>
          </div>
          {firstValueDiff(res.diffs) && <BigDiff d={firstValueDiff(res.diffs)!} name={name} />}
          {res.diffs.length === 0 ? <Empty>No differences on any accepted test.</Empty> : (
            <>
            <table className="data">
              <thead><tr><th>What differs</th><th>How</th><th>Values</th><th>Tests</th><th>COBOL, for example</th><th>{name}</th><th>Where it comes from</th></tr></thead>
              <tbody>{groupDiffs(res.diffs).map((g) => (
                <tr key={g.key}>
                  <td className="font-mono">{g.first.file} {g.first.field}</td><td>{g.how}</td>
                  <td className="font-mono tnum">{g.count}</td><td className="font-mono tnum" title={g.tests.join(', ')}>{g.tests.length}</td>
                  <td className="font-mono text-[15px]">{g.first.expected}</td>
                  <td className="font-mono text-[15px] bg-fail-bg text-fail font-semibold border-l-2 border-fail">{g.first.actual}</td>
                  <td><Link className="text-accent underline whitespace-nowrap" to={traceUrl(g.first, tr, lang)}>Show the lines</Link></td>
                </tr>
              ))}</tbody>
            </table>
            <details className="border-t border-line"><summary className="cursor-pointer px-5 py-3 text-sm font-medium">Show {res.diffs.length === 1 ? 'the difference' : `all ${res.diffs.length} differences one by one`}</summary>
            <table className="data">
              <thead><tr><th>Test</th><th>File</th><th>Record</th><th>Field</th><th>Expected (GnuCOBOL)</th><th>Actual ({name})</th><th>Where it comes from</th></tr></thead>
              <tbody>{res.diffs.map((d, i) => (
                <tr key={i}>
                  <td className="font-mono">{d.test_id}</td><td className="font-mono">{d.file}</td><td className="font-mono">{d.record ?? '-'}</td><td className="font-mono">{d.field}</td>
                  <td className="font-mono text-[15px]">{d.expected}</td>
                  <td className="font-mono text-[15px] bg-fail-bg text-fail font-semibold border-l-2 border-fail">{d.actual}</td>
                  <td><Link className="text-accent underline whitespace-nowrap" to={traceUrl(d, tr, lang)}>Show the lines</Link></td>
                </tr>
              ))}</tbody>
            </table>
            </details>
            </>
          )}
          {res.diffs.length > 0 && (
            <div className="px-5 py-4 border-t border-line">
              <Button variant="secondary" onClick={shrink} disabled={busy}>{busy ? 'Working…' : 'Find the smallest input'}</Button>
              <span className="ml-3 text-sm text-muted">Drops records and empties fields while the difference stays, running GnuCOBOL again each time.</span>
              {small && <Smallest s={small} name={name} />}
            </div>
          )}
          <div className="px-5 py-4 border-t border-line">
            <Button variant="secondary" onClick={tryFresh} disabled={busy}>{busy ? 'Working…' : 'Try inputs no test has used'}</Button>
            <span className="ml-3 text-sm text-muted">Changes values in your tests and the sample data at random, then runs both programs on 40 of them.</span>
            {fresh && <Fresh key={fresh.seed} f={fresh} name={name} />}
          </div>
          {res.diffs.length > 0 && !other && (
            <div className="px-5 py-4 border-t border-line">
              <Button onClick={suggest} disabled={busy}>{busy ? 'Working…' : 'Suggest a fix'}</Button>
              <span className="ml-3 text-sm text-muted">{s.ai} can take from a few seconds to a few minutes, depending on the model.</span>
              {fix?.problem && <p className="mt-3 text-sm text-fail font-medium">{fix.problem}</p>}
              {fix?.needed && (
                <div className="mt-4 space-y-3 text-sm">
                  <p className="text-[15px]">{fix.cause}</p>
                  <p className="text-muted">COBOL lines: <span className="font-mono text-ink">{fix.cobol_lines?.join(', ') || 'none cited'}</span>. Change in <span className="font-mono text-ink">{fix.file}</span>:</p>
                  <pre className="font-mono text-[13px] bg-fail-bg border-l-4 border-fail p-3 overflow-x-auto">{fix.original}</pre>
                  <pre className="font-mono text-[13px] bg-pass-bg border-l-4 border-pass p-3 overflow-x-auto">{fix.replacement}</pre>
                  {fix.after && <p className={`font-semibold ${fix.verified ? 'text-pass' : 'text-warn'}`}>
                    {fix.verified ? 'Verified: with this change every accepted test matches GnuCOBOL' : fix.fresh ? 'Not verified: it fits the accepted tests only' : 'Not verified: some accepted tests still differ'} ({fix.after.passed}/{fix.after.run}, was {fix.before?.passed}/{fix.before?.run}){fix.fresh ? `, and ${fix.fresh.passed} of ${fix.fresh.run} new inputs match` : ''}.</p>}
                  <p className="text-muted">{s.ai} proposed this from the code and the differences; comments were removed first, since they can name the bug. The re-run on your accepted tests, then on new inputs, is the check. Nothing was written to your file.</p>
                </div>
              )}
            </div>
          )}
          <div className="px-3 py-2 border-t border-line text-sm font-medium">Evidence within the tested inputs. Inputs outside them were not checked.</div>
        </Panel>
      )}
      {other ? <p className="text-sm text-muted">Suggested fixes, planting your own bug and the mutation score work on the Python translation. Select Python above to use them.</p> : <>
      <TryABug disabled={s.accepted === 0} />
      <Panel title="How strong are the tests? Mutation score">
        <div className="p-3 flex items-center gap-4 flex-wrap">
          <Button variant="secondary" onClick={mutate} disabled={busy || s.accepted === 0}>{busy ? 'Running mutants, up to a minute…' : 'Run mutation test'}</Button>
          <span className="text-sm text-muted max-w-2xl">Makes many one-change copies of the correct translation (a flipped comparison, an off-by-one, rounding instead of truncation, dropped leading zeros) and runs your accepted tests on each.</span>
        </div>
        {mut && <MutationResult m={mut} />}
      </Panel>
      </>}
      </>}
      <CobolBugs disabled={s.accepted === 0} />
      <Lost disabled={s.accepted === 0} />
      <Compilers disabled={s.accepted === 0} />
      <Button variant="secondary" onClick={() => nav('/report')}>Next: Report</Button>
    </div>
  )
}

/** The Line by line screen, opened at one difference. */
export const traceUrl = (d: Diff, translation: string, language = 'python') =>
  `/trace?${new URLSearchParams({ t: translation, lang: language, test: d.test_id, file: d.file, field: d.field })}`

/** The first difference in one field's value, as opposed to a missing record or a crash. */
export const firstValueDiff = (diffs: Diff[]) => diffs.find((d) => !d.field.startsWith('(') && d.field !== 'return code' && String(d.expected).length <= 24 && String(d.actual).length <= 24)

/** Each character of `b`, and whether it differs from `a` in the same place counted from the right, as amounts line up. */
export const differing = (a: string, b: string) => [...b].map((ch, i) => ({ ch, off: ch !== a[a.length - b.length + i] }))

function BigDiff({ d, name }: { d: Diff; name: string }) {
  const e = String(d.expected), a = String(d.actual), len = Math.max(e.length, a.length)
  return (
    <div className="px-5 py-6 border-b border-line">
      <p className="text-sm text-muted">First wrong value: <span className="font-mono text-ink">{d.field}</span> in test <span className="font-mono text-ink">{d.test_id}</span></p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] items-baseline gap-x-6 gap-y-1 font-mono tnum overflow-x-auto overflow-y-hidden pb-2" style={{ fontSize: len > 14 ? '1.6rem' : '2.8rem', lineHeight: 1.15 }}>
        <dt className="font-sans text-base text-muted">COBOL wrote</dt><dd className="font-semibold whitespace-pre">{e.padStart(len)}</dd>
        <dt className="font-sans text-base text-muted">{name} wrote</dt><dd className="font-semibold whitespace-pre">{differing(e, a.padStart(len)).map((c, i) => <span key={i} className={c.off && c.ch !== ' ' ? 'bg-fail text-surface' : ''}>{c.ch}</span>)}</dd>
      </dl>
    </div>
  )
}

/** The differences put together that go wrong in the same way, most frequent first: one mistake often shows up in every test. */
export function groupDiffs(diffs: Diff[]) {
  const groups = new Map<string, { key: string; first: Diff; count: number; tests: string[]; how: string; off: Set<string> }>()
  for (const d of diffs) {
    const e = String(d.expected ?? ''), a = String(d.actual ?? ''), num = /^\s*[+-]?\d+(\.\d+)?\s*$/
    const by = num.test(e) && num.test(a) ? Number(a) - Number(e) : null
    const how = d.field === '(record)' ? (a === 'missing' ? 'record missing' : 'extra record') : d.field === '(crash)' ? 'crashed'
      : by ? (by > 0 ? 'too high' : 'too low') : a.trim() === '' || d.actual == null ? 'left empty' : by === 0 ? 'written differently' : 'other text'
    const key = [d.file, d.field, how].join('|')
    const g = groups.get(key) ?? { key, first: d, count: 0, tests: [], how, off: new Set() }
    g.count++
    if (!g.tests.includes(d.test_id)) g.tests.push(d.test_id)
    if (by) g.off.add(Math.abs(by).toFixed(Math.max(...[e, a].map((v) => v.trim().split('.')[1]?.length ?? 0))))
    groups.set(key, g)
  }
  return [...groups.values()].map((g) => ({ ...g, how: g.off.size === 1 ? `${g.how} by ${[...g.off][0]}${g.count > 1 ? ' each time' : ''}` : g.how }))
    .sort((x, y) => y.tests.length - x.tests.length || y.count - x.count)
}

/** What new random inputs showed. A difference can be kept, so that it is tested from then on. */
export function Fresh({ f, name = 'Python' }: { f: FreshResult; name?: string }) {
  const store = useStore()
  const [kept, setKept] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const s = f.smallest
  const keep = async () => {
    try {
      const t = await api.addTest({ ...s!.inputs, ...Object.fromEntries((s!.absent ?? []).map((k) => [k, 'missing'])) } as Parameters<typeof api.addTest>[0], '',
        `New input on which a translation differed: ${s!.diff.file} ${s!.diff.field}`)
      setKept(t.id); store?.refreshCoverage()
    } catch (e) { setErr(e) }
  }
  const bad = f.tests_run - f.tests_passed
  if (!f.tests_run) return <p className="mt-4 text-[15px]">The original finished on none of the new inputs, so there is nothing to compare. Try again for other values.</p>
  return (
    <div className="mt-4">
      <p className={`text-[17px] font-semibold ${bad ? 'text-fail' : 'text-pass'}`}>{bad ? `${bad} of ${f.tests_run} new inputs show a difference` : `All ${f.tests_run} new inputs match GnuCOBOL`}</p>
      {!bad && <p className="mt-1 text-sm text-muted">Random values rarely land on an exact limit or a rare date. The accepted tests are there for those.</p>}
      {s && <Smallest s={s} name={name} />}
      {s && <div className="mt-3">{kept ? <p className="text-[15px]"><span className="font-mono">{kept}</span> is on the Review screen, waiting for your decision.</p> :
        <Button variant="secondary" onClick={keep}>Keep this input as a test</Button>}</div>}
      <ErrorPanel error={err} />
    </div>
  )
}

/** The few values that are enough to show the difference: one line per record, only the fields that hold something. */
export function Smallest({ s, name = 'Python' }: { s: SmallestInput; name?: string }) {
  return (
    <div className="mt-4 border-l-4 border-l-accent pl-4">
      <p className="text-[17px] font-semibold"><span className="font-mono tnum">{s.records}</span> of {s.records_before} records in {s.test_id} are enough to show it</p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-[15px]">
        {Object.entries(s.inputs).flatMap(([file, rows]) => rows.map((row, i) => (
          <Fragment key={file + i}>
            <dt className="font-mono text-muted">{i === 0 ? file : ''}</dt>
            <dd className="font-mono flex flex-wrap gap-x-5">{Object.keys(row).length === 0 ? <span className="font-sans text-muted">one empty record</span> :
              Object.entries(row).map(([k, v]) => <span key={k}><span className="text-muted">{k}</span> <b className="break-all">{v}</b></span>)}</dd>
          </Fragment>)))}
      </dl>
      <p className="mt-3 text-[15px]">On this input <span className="font-mono">{s.diff.field}</span> is <b className="font-mono">{s.diff.expected}</b> from COBOL and <b className="font-mono text-fail">{s.diff.actual ?? 'nothing'}</b> from {name}.</p>
      {s.near && <p className="mt-2 text-[15px]">Change <span className="font-mono">{s.near.field}</span> from <b className="font-mono text-fail">{s.near.differs}</b> to <b className="font-mono text-pass">{s.near.matches}</b> and both programs agree.</p>}
      <p className="mt-1 text-sm text-muted">Fields not shown are blank or zero. GnuCOBOL ran {s.runs} times{s.finished ? '' : ' before the time limit, so a smaller one may exist'}.</p>
    </div>
  )
}

/** Bugs planted in copies of the COBOL, for any program. Each press goes on with more of them. */
function CobolBugs({ disabled }: { disabled: boolean }) {
  const [m, setM] = useState<MutationScore | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const run = async () => {
    setBusy(true); setErr(null)
    try { setM(await api.cobolMutation()) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <Panel title="Would these tests notice a mistake in the COBOL?">
      <div className="p-3 flex items-center gap-4 flex-wrap">
        <Button variant="secondary" onClick={run} disabled={busy || disabled || (!!m && m.mutants > 0 && m.mutants >= m.of)}>{busy ? 'Compiling changed copies, up to a minute…' : m ? 'Plant more bugs' : 'Plant bugs in the COBOL'}</Button>
        <span className="text-sm text-muted max-w-2xl">{disabled ? 'Accept tests on Review first.' : <>Changes one thing at a time in a copy of {moduleRef.id} (a flipped comparison, a plus turned to minus, a statement left out), compiles it and runs your accepted tests. No translation is needed.</>}</span>
      </div>
      <ErrorPanel error={err} onRetry={run} />
      {m && <MutationResult m={m} />}
    </Panel>
  )
}

/** Statements whose result did not fit its field while the accepted tests ran on the original. */
function Lost({ disabled }: { disabled: boolean }) {
  const [m, setM] = useState<LostDigits | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const run = async () => {
    setBusy(true); setErr(null)
    try { setM(await api.lostDigits()) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <Panel title="Where does the original lose digits?">
      <div className="p-3 flex items-center gap-4 flex-wrap">
        <Button variant="secondary" onClick={run} disabled={busy || disabled}>{busy ? 'Running the accepted tests…' : 'Find lost digits'}</Button>
        <span className="text-sm text-muted max-w-2xl">{disabled ? 'Accept tests on Review first.' : 'When a result is too big for its field, COBOL drops the leading digits and carries on without an error. A Python number keeps them. This lists each statement where an accepted test makes that happen.'}</span>
      </div>
      <ErrorPanel error={err} onRetry={run} />
      {m && <LostResult m={m} />}
    </Panel>
  )
}

function Compilers({ disabled }: { disabled: boolean }) {
  const [m, setM] = useState<Drift | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const run = async () => {
    setBusy(true); setErr(null)
    try { setM(await api.drift()) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <Panel title="Would another compiler give other results?">
      <div className="p-3 flex items-center gap-4 flex-wrap">
        <Button variant="secondary" onClick={run} disabled={busy || disabled}>{busy ? 'Compiling and running…' : 'Try other compiler settings'}</Button>
        <span className="text-sm text-muted max-w-2xl">{disabled ? 'Accept tests on Review first.' : 'The same COBOL can give other results on another machine without a changed line or an error. This compiles the original with one setting changed at a time and runs your accepted tests on it.'}</span>
      </div>
      <ErrorPanel error={err} onRetry={run} />
      {m && <DriftResult m={m} />}
    </Panel>
  )
}

const visible = (v: string) => String(v).replace(/\0+/g, (z) => ` [${z.length} NUL]`)

export function DriftResult({ m }: { m: Drift }) {
  return (
    <table className="data border-t border-line">
      <thead><tr><th>Setting</th><th>Tests that change</th><th>Example</th></tr></thead>
      <tbody>{m.settings.map((x) => (
        <tr key={x.flag}>
          <td><b>{x.name}</b><br /><span className="text-sm text-muted">{x.what}</span> <span className="font-mono text-sm whitespace-nowrap">{x.flag}</span></td>
          <td className={`font-mono tnum whitespace-nowrap ${x.tests.length ? 'text-warn font-semibold' : ''}`} title={x.tests.join(', ')}>{x.problem ? '-' : `${x.tests.length} of ${m.tests}`}</td>
          <td className="text-[15px]">{x.problem ?? (x.example ? <><span className="font-mono">{x.example.field}</span> in <span className="font-mono">{x.example.test_id}</span>: <b className="font-mono">{visible(x.example.expected)}</b> becomes <b className="font-mono text-warn">{visible(x.example.actual)}</b></> : 'No accepted test shows a difference')}</td>
        </tr>
      ))}</tbody>
    </table>
  )
}

export function LostResult({ m }: { m: LostDigits }) {
  const tests = `the ${m.tests} accepted test${m.tests === 1 ? '' : 's'}`
  if (!m.lost.length) return <div className="border-t border-line px-5 py-4">No result was too big for its field in {tests}. {m.watched} statements were watched.</div>
  return (
    <div className="border-t border-line">
      <p className="px-5 py-3 border-l-4 border-l-warn"><b>{m.lost.length} of {m.watched} watched statements</b> lose leading digits or a minus sign in {tests}. The new code must do the same, or the team must agree to change it.</p>
      <table className="data">
        <thead><tr><th>Line</th><th>Statement in the original</th><th>Shown by</th></tr></thead>
        <tbody>{m.lost.map(x => <tr key={x.line}><td className="font-mono">{x.line}</td><td className="font-mono">{x.code}</td><td className="font-mono">{x.tests.slice(0, 4).join(', ')}{x.tests.length > 4 ? ` and ${x.tests.length - 4} more` : ''}</td></tr>)}</tbody>
      </table>
    </div>
  )
}

/** "Caught X of N" plus the mutants the tests missed, by line of the translation or the COBOL. */
export function MutationResult({ m }: { m: MutationScore }) {
  const all = m.caught === m.mutants
  return (
    <div className="border-t border-line">
      <div className={`px-5 py-4 flex items-center gap-5 border-l-4 ${all ? 'border-l-pass bg-pass-bg' : 'border-l-warn'}`}>
        <span className={`font-mono text-4xl font-semibold tnum ${all ? 'text-pass' : 'text-warn'}`}>{m.caught}/{m.mutants}</span>
        <div>
          <div className="font-semibold text-[17px]">The {m.tests} accepted test{m.tests === 1 ? '' : 's'} caught {m.caught} of {m.mutants} mutants{m.of > m.mutants ? ` (a sample of ${m.of})` : ''}</div>
          <div className="text-sm text-muted mt-0.5">{m.note}</div>
        </div>
      </div>
      {m.survivors.length > 0 && (
        <table className="data">
          <thead><tr><th>Line</th><th>Change the tests did not notice</th>{m.survivors[0].code && <th>The line in the program</th>}</tr></thead>
          <tbody>{m.survivors.map((x, i) => <tr key={i}><td className="font-mono">{x.line}</td><td className="font-mono">{x.change}</td>{x.code && <td className="font-mono">{x.code}</td>}</tr>)}</tbody>
        </table>
      )}
    </div>
  )
}

/** Plant one bug in a separate copy of the correct translation (a listed mutant, or an edited line where the
 *  server allows it) and see which accepted tests catch it. The translation file is never written. */
function TryABug({ disabled }: { disabled: boolean }) {
  const [tr, setTr] = useState<TranslationSource | null>(null)
  const [pick, setPick] = useState<number>(0)
  const [mode, setMode] = useState<'mutant' | 'edit'>('mutant')
  const [line, setLine] = useState(1)
  const [text, setText] = useState('')
  const [res, setRes] = useState<TryResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  useEffect(() => { api.translation().then((t) => { setTr(t); const r = t.mutants.find((m) => m.change.includes('ROUND')) ?? t.mutants[0]; if (r) { setPick(r.id); setLine(r.line) } }).catch(setErr) }, [])
  const lines = tr?.source.split('\n') ?? []
  const at = mode === 'mutant' ? tr?.mutants[pick]?.line ?? 1 : line
  const run = async () => {
    setBusy(true); setErr(null); setRes(null)
    try { setRes(await api.tryChange(mode === 'mutant' ? { mutant: pick } : { line, text })) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <Panel title="Plant a bug and see which tests catch it">
      <div className="p-3 space-y-3">
        <p className="text-sm text-muted">The change runs in a separate copy of <span className="font-mono text-ink">{tr?.file ?? 'the translation'}</span>. The file itself is never written.</p>
        <ErrorPanel error={err} />
        {tr && <>
          <div className="flex items-center gap-3 flex-wrap">
            {tr.code_edit && <div className="flex border border-rule rounded-md overflow-hidden text-sm">
              {(['mutant', 'edit'] as const).map((k) => <button key={k} onClick={() => { setMode(k); setRes(null); if (k === 'edit') { setLine(at); setText(lines[at - 1] ?? '') } }}
                className={`px-3 py-1.5 ${mode === k ? 'bg-accent text-page' : 'bg-surface hover:bg-elevated'}`}>{k === 'mutant' ? 'Pick a mutant' : 'Edit a line'}</button>)}
            </div>}
            {mode === 'mutant' ? (
              <select value={pick} onChange={(e) => { setPick(+e.target.value); setRes(null) }} aria-label="Mutant"
                className="h-9 px-2 border border-rule rounded-md bg-surface font-mono text-sm max-w-xl">
                {tr.mutants.map((m) => <option key={m.id} value={m.id}>L{m.line}: {m.change}</option>)}
              </select>
            ) : (
              <label className="text-sm flex items-center gap-2">Line
                <input type="number" min={1} max={lines.length} value={line} onChange={(e) => { setLine(+e.target.value); setText(lines[+e.target.value - 1] ?? ''); setRes(null) }}
                  className="h-9 w-20 px-2 border border-rule rounded-md bg-surface font-mono" /></label>
            )}
            <Button onClick={run} disabled={busy || disabled}>{busy ? 'Running accepted tests…' : 'Run accepted tests'}</Button>
            {disabled && <span className="text-sm text-muted">Accept tests on Review first.</span>}
          </div>
          <pre className="font-mono text-[13px] bg-elevated border border-line overflow-x-auto py-1">
            {lines.slice(Math.max(0, at - 4), at + 3).map((l, i) => {
              const n = Math.max(0, at - 4) + i + 1
              return n === at && mode === 'edit'
                ? <div key={n}><div className="px-2 bg-fail-bg text-fail">{String(n).padStart(4)} - {l}</div><div className="flex px-2 bg-pass-bg text-pass">{String(n).padStart(4)} + <input value={text} onChange={(e) => setText(e.target.value)} aria-label="New line" className="flex-1 bg-transparent outline-none font-mono" /></div></div>
                : <div key={n} className={`px-2 ${n === at ? 'bg-warn-bg text-warn font-semibold' : ''}`}>{String(n).padStart(4)}   {l}</div>
            })}
          </pre>
        </>}
        {res && (
          <div className={`border-l-4 px-4 py-3 ${res.caught_by.length ? 'border-l-pass bg-pass-bg' : 'border-l-fail bg-fail-bg'}`}>
            <div className="font-semibold text-[17px]">
              {res.caught_by.length
                ? <><span className="text-pass font-mono">{res.caught_by.length}/{res.tests_run}</span> accepted tests caught it{res.timed_out ? ' (the changed code never finished)' : ''}</>
                : <span className="text-fail">No accepted test caught L{res.line}: {res.change}</span>}
            </div>
            {res.caught_by.length > 0 && <div className="text-sm mt-1">Caught by <span className="font-mono">{res.caught_by.join(', ')}</span></div>}
            {res.diffs.length > 0 && (
              <table className="data mt-2">
                <thead><tr><th>Test</th><th>File</th><th>Field</th><th>Expected (GnuCOBOL)</th><th>Actual (changed code)</th></tr></thead>
                <tbody>{res.diffs.slice(0, 8).map((d, i) => <tr key={i}><td className="font-mono">{d.test_id}</td><td className="font-mono">{d.file}</td><td className="font-mono">{d.field}</td><td className="font-mono">{d.expected}</td><td className="font-mono text-fail font-semibold">{d.actual}</td></tr>)}</tbody>
              </table>
            )}
            <div className="text-sm mt-2 font-medium">{res.note}</div>
          </div>
        )}
      </div>
    </Panel>
  )
}
