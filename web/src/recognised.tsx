import { ApiError, type AnyLanguage, type Recognised, type TranslateOptions } from './api'

/** A program read from the person's computer: kept in the browser, never put in an address. */
export type Program = { name: string; source: string; copybooks: Record<string, string> }
/** An upload and what the server says it is. `before` is the module that was chosen, and whether it was loaded, for Undo. */
export type Upload = Program & { what: Recognised; before: string; wasLoaded: boolean }
/** What Home gives to Convert code: the program is not uploaded twice. */
export type Handover = Program & { what: Recognised; to: string }

/** What each program that runs here does, in a few words. */
export const DOES: Record<string, string> = {
  CBACT01C: 'Reads accounts and writes three extract files', CBACT02C: 'Lists every card', CBACT03C: 'Lists card to account links',
  CBACT04C: 'Calculates monthly interest', CBCUS01C: 'Lists every customer', CBTRN01C: 'Checks the day\'s transactions',
  CBTRN02C: 'Posts the day\'s transactions', CBTRN03C: 'Prints the transaction report', CBSTM03A: 'Prints account statements',
  CBEXPORT: 'Exports customers, accounts and cards', CBIMPORT: 'Imports the export file', COBSWAIT: 'Waits for a set time', CSUTLDTC: 'Checks that a date is valid',
  CBSTM03B: 'Reads the files for the account statements',
  COSGN00C: 'Sign-on screen', COMEN01C: 'Main menu', COADM01C: 'Administrator menu', COACTVWC: 'Shows an account', COACTUPC: 'Changes an account',
  COBIL00C: 'Pays an account\'s balance', COCRDLIC: 'Lists credit cards', COCRDSLC: 'Shows a credit card', COCRDUPC: 'Changes a credit card',
  CORPT00C: 'Asks for a transaction report', COTRN00C: 'Lists transactions', COTRN01C: 'Shows a transaction', COTRN02C: 'Adds a transaction',
  COUSR00C: 'Lists users', COUSR01C: 'Adds a user', COUSR02C: 'Changes a user', COUSR03C: 'Deletes a user',
  COTRTLIC: 'Lists transaction types (DB2)', COTRTUPC: 'Changes transaction types (DB2)', COBTUPDT: 'Updates transaction types from a file (DB2)',
  COPAUA0C: 'Approves or declines card payments (MQ, IMS)', COPAUS0C: 'Lists pending authorisations (IMS)', COPAUS1C: 'Shows an authorisation (IMS)',
  COPAUS2C: 'Reports a payment as fraud (DB2)', CBPAUP0C: 'Deletes expired authorisations (IMS)', DBUNLDGS: 'Unloads the authorisations (IMS)',
  PAUDBUNL: 'Unloads the authorisations to files (IMS)', PAUDBLOD: 'Loads the authorisations (IMS)', COACCT01: 'Answers account requests (MQ)',
  CODATE01: 'Answers date requests (MQ)',
}

/** Lines in each CardDemo source file, comments included. */
export const LINES: Record<string, number> = {
  CBACT01C: 430, CBACT02C: 178, CBACT03C: 178, CBACT04C: 652, CBCUS01C: 178, CBEXPORT: 582, CBIMPORT: 487, CBPAUP0C: 386, CBSTM03A: 924,
  CBSTM03B: 230, CBTRN01C: 494, CBTRN02C: 731, CBTRN03C: 649, COACCT01: 620, COACTUPC: 4236, COACTVWC: 941, COADM01C: 288, COBIL00C: 572,
  COBSWAIT: 41, COBTUPDT: 237, COCRDLIC: 1459, COCRDSLC: 887, COCRDUPC: 1560, CODATE01: 524, COMEN01C: 308, COPAUA0C: 1026, COPAUS0C: 1032,
  COPAUS1C: 604, COPAUS2C: 244, CORPT00C: 649, COSGN00C: 260, COTRN00C: 699, COTRN01C: 330, COTRN02C: 783, COTRTLIC: 2098, COTRTUPC: 1702,
  COUSR00C: 695, COUSR01C: 299, COUSR02C: 414, COUSR03C: 359, CSUTLDTC: 157, DBUNLDGS: 366, PAUDBLOD: 369, PAUDBUNL: 317,
}

const a = (what: string | null) => `${/^[aeiou]/i.test(what ?? '') ? 'an' : 'a'} ${what}`

/** What the upload is, in plain words. */
export function describe(w: Recognised, name: string): string {
  if (!w.module || !w.match) return w.language === 'cobol' && w.program_id ? `${w.program_id}, ${a(w.kind)} of your own` : `A ${name} program`
  const job = w.job ? `, run by the batch job ${w.job}` : ''
  const how = w.match === 'same' ? '' : w.match === 'renamed' ? ` It has another name here${w.changed_lines ? ` and differs in ${w.changed_lines} line${w.changed_lines > 1 ? 's' : ''}` : ''}.`
    : ` It is a changed copy: ${w.changed_lines} line${w.changed_lines > 1 ? 's differ' : ' differs'}.`
  return `${w.module}, ${a(w.kind)} of AWS CardDemo${job}. ${DOES[w.module] ?? ''}${DOES[w.module] ? '.' : ''}${how}`
}

/** What Home does with an upload:
 *  load: it is the bundled program, so load that. upload: a COBOL batch program of their own, load it as such.
 *  ask: a changed copy; the bundled original is another program, so the person chooses.
 *  convert: it can only be converted. language: nobody knows what it is. stuck: `reason` says why it cannot be used. */
export type Plan = 'load' | 'upload' | 'ask' | 'convert' | 'language' | 'stuck'
export function planFor(w: Recognised): Plan {
  if (!w.language) return 'language'
  if (w.match === 'same' || (w.match === 'renamed' && w.changed_lines === 0)) return 'load'
  if (w.match) return 'ask'
  if (w.check === 'records' && w.module) return 'upload'
  return w.check ? 'convert' : 'stuck'
}

/** Why this server will not convert the program, or '' when it will. */
export function notHere(opt: TranslateOptions, w: Recognised, length = 0): string {
  if (w.language && !w.check) return w.reason
  if (!opt.own_code && w.match !== 'same') return 'This server converts only the examples and unchanged CardDemo programs. To convert your own code, run LegacyGuard on your computer with LG_OWN_CODE=1.'
  const most = opt.max_source * (w.check === 'records' ? 10 : 1)
  return length > most ? `The program is longer than ${most.toLocaleString('en')} characters, the most this server converts.` : ''
}

/** What to do about a program that does not compile here. */
export function nextStep(reason: string): string {
  const books = [...new Set([...reason.matchAll(/error: ([\w-]+)(?:\.\w+)?: No such file/g)].map((m) => m[1]).concat(/copybook is missing: ([\w-, ]+)/.exec(reason)?.[1].split(', ') ?? []))]
  if (books.length) return `Add the missing copybook${books.length > 1 ? 's' : ''} ${books.map((b) => `${b}.cpy`).join(', ')}: choose ${books.length > 1 ? 'them' : 'it'} with the button above. The program is still here.`
  return /could not compile/.test(reason) ? 'Correct the lines the compiler names, then choose the file again.' : ''
}

const MAX_BYTES = 1_000_000 // MAX_UPLOAD_BYTES in api/main.py
const bad = (text: string) => new ApiError('invalid_input', text)

/** The program and its copybooks out of the chosen files. Copybooks alone are added to the program chosen before. */
export async function readFiles(files: File[], before?: Program | null): Promise<Program> {
  const cobol = files.filter((f) => /\.(cbl|cob|cobol)$/i.test(f.name))
  if (cobol.length > 1) throw bad('Choose one program at a time, together with its copybooks (.cpy).')
  const main = cobol[0] ?? files.find((f) => !/\.cpy$/i.test(f.name))
  if (!main && !before) throw bad('This is only a copybook. Choose the program that uses it as well, both at once.')
  const large = files.find((f) => f.size > MAX_BYTES)
  if (large) throw bad(`${large.name} is larger than 1 MB. Choose the source file of one program, not a data file or an archive.`)
  const texts = await Promise.all(files.map((f) => f.text()))
  const empty = files.find((_, i) => !texts[i].trim())
  if (empty) throw bad(`${empty.name} is empty. Choose the file that has the program in it.`)
  const binary = files.find((_, i) => texts[i].includes('\0'))
  if (binary) throw bad(`${binary.name} is not a text file. Choose the source code, not a compiled program.`)
  const books = Object.fromEntries(files.flatMap((f, i) => f === main ? [] : [[f.name, texts[i]]]))
  return main ? { name: main.name, source: texts[files.indexOf(main)], copybooks: books } : { ...before!, copybooks: { ...before!.copybooks, ...books } }
}

/** The files again, for the upload route, which takes only .cbl and .cob. */
export const toFiles = (p: Program) => [new File([p.source], /\.(cbl|cob)$/i.test(p.name) ? p.name : `${p.name}.cbl`), ...Object.entries(p.copybooks).map(([n, t]) => new File([t], n))]

export function Lang({ label, value, onChange, languages, disabled, choose }: { label: string; value: string; onChange: (v: string) => void; languages: AnyLanguage[]; disabled: boolean; choose?: boolean }) {
  return (
    <label className="block"><span className="font-semibold block mb-1.5">{label}</span>
      <select className="h-9 px-2 rounded-md border border-rule bg-surface text-sm min-w-48 max-w-full" value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {choose && <option value="" disabled>Choose a language</option>}
        {languages.map((l) => <option key={l.id} value={l.id} disabled={!l.ready}>{l.name}{l.ready ? '' : `: ${l.reason || 'not on this server'}`}</option>)}
      </select>
    </label>
  )
}

export function ReadsWrites({ what }: { what: Recognised }) {
  if (!what.reads.length && !what.writes.length) return null
  return <p className="text-muted">Reads <span className="font-mono">{what.reads.join(', ') || 'no files'}</span>. Writes <span className="font-mono">{what.writes.join(', ') || 'no files, it prints'}</span>.</p>
}
