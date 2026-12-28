import { useState } from 'react'
import type { AnyLanguage, ModuleInfo, Recognised, TranslateOptions } from './api'
import PunchCard from './PunchCard'
import { DOES, LINES, Lang, ReadsWrites, describe, nextStep, notHere, planFor, type Upload } from './recognised'
import { Button, Chip } from './ui'

const MATCHED = 'Matched by its code: every line is the same as the CardDemo original. Comments and line numbers are not compared.'
const LINK = 'text-sm font-semibold text-accent underline disabled:opacity-40'

/** The program the person works with, uploaded or picked by hand, and the question what to do with it. */
export default function ProgramCard({ upload, id, info, loaded, busy, opt, hand, load, onTest, onConvert, onAskConvert, onOriginal, onUndo, onAnother }: {
  upload: Upload | null; id: string; info?: ModuleInfo; loaded: boolean; busy: '' | 'reading' | 'loading'; opt: TranslateOptions | null
  /** What the server says about a program picked by hand; asked for only when conversion is. */
  hand: { what: Recognised; length: number } | null
  /** The button that loads a program picked by hand. */
  load?: React.ReactNode
  onTest: () => void; onConvert: (to: string) => void; onAskConvert: () => void; onOriginal: () => void; onUndo: () => void; onAnother: () => void
}) {
  const what = upload?.what ?? null
  const plan = what && planFor(what)
  const [open, setOpen] = useState(plan === 'convert')
  const lang = opt?.languages.find((l) => l.id === what?.language)?.name ?? what?.language ?? ''
  // The name is in the label, so the sentence goes on without it.
  const named = what?.module ?? (what?.language === 'cobol' ? what.program_id : null) ?? ''
  const is = what?.language ? describe(what, lang).replace(`${named}, `, '') : ''
  const mine = plan === 'load' || plan === 'upload'
  const isLoaded = loaded && (!what || (mine && what.module === id))
  const canTest = what ? mine && info?.status !== 'subroutine' && info?.status !== 'unsupported' : info?.status === 'ready'
  const about = what ?? hand?.what ?? null
  const refused = opt && about ? notHere(opt, about, upload ? upload.source.length : hand?.length) : ''
  const cannotConvert = !!about && !!about.language && !about.check // shown with its reason instead of a button
  const step = what && plan === 'stuck' ? nextStep(what.reason) : ''
  const punched = !what || what.language === 'cobol' ? `       PROGRAM-ID.    ${what?.program_id ?? id}.` : upload!.source.split('\n').find((l) => l.trim()) ?? ''

  const size = upload ? upload.source.replace(/\n$/, '').split('\n').length : LINES[id]
  const kind = what ? (what.language === 'cobol' ? what.kind : lang) || 'Not known' : /^(CO|CS)/.test(id) && info?.reason.includes('CICS') ? 'Online program, COBOL' : info?.status === 'subroutine' ? 'Subroutine, COBOL' : 'COBOL'

  return (
    <section aria-label="Your program" className="border border-rule rounded-lg bg-surface">
      <header className="flex items-center gap-4 px-5 py-2.5 border-b border-line">
        <h2 className="text-xl font-semibold flex-1 min-w-0 truncate">{upload ? upload.name : id}</h2>
        {upload && isLoaded && <button className={LINK} disabled={!!busy} onClick={onUndo}>Undo</button>}
        {upload && <button className={LINK} disabled={!!busy} onClick={onAnother}>Choose another</button>}
      </header>
      <div data-answer className="scroll-my-4 p-5 grid gap-x-7 gap-y-4 lg:grid-cols-[minmax(0,1.85fr)_minmax(0,1fr)]">
        <div className="space-y-4 min-w-0">
        <PunchCard text={punched} />
        <div aria-live="polite" className="text-[15px] leading-6 space-y-1.5">
          {!what ? (
            <p><Chip tone={isLoaded ? 'pass' : 'neutral'}>{isLoaded ? 'Loaded' : 'Not loaded yet'}</Chip> <b>{id}</b>{DOES[id] ? `. ${DOES[id]}.` : info ? '. Your upload.' : ''}</p>
          ) : plan === 'language' ? (
            <>
              <p><Chip tone="warn">Not recognised</Chip> <b>LegacyGuard cannot tell which language this is.</b></p>
              <p>Use the usual ending in the file name, such as .cbl, .py or .java. Or open Convert code and choose the language there.</p>
            </>
          ) : (
            <p><Chip tone={plan === 'stuck' ? 'warn' : 'accent'}>Recognised{named && ` ${named}`}</Chip> <b>{is[0].toUpperCase() + is.slice(1).replace(/\.?$/, '.')}</b>{plan === 'load' && ` ${MATCHED}`}{plan === 'upload' && ' It is not one of the CardDemo programs.'}</p>
          )}
          {what && <ReadsWrites what={what} />}
          {what && mine && (busy === 'loading' ? <p role="status">Compiling it on GnuCOBOL…</p> : isLoaded && <p className="text-pass font-semibold">{what.module} is loaded and compiled.</p>)}
          {plan === 'ask' && (
            <p className="border-l-4 border-warn pl-3">
              {what!.match === 'renamed' && what!.program_id ? `Its name here is ${what!.program_id}; the line with the name counts as one that differs. ` : ''}
              LegacyGuard did not load the original by itself: its tests would run on a different program than yours.
            </p>
          )}
          {plan === 'convert' && <p>{what!.language === 'cobol' ? 'It works with no files, so there is nothing for a test here to feed it.' : 'LegacyGuard writes tests for COBOL programs only.'} A conversion is checked by running both programs on the same input.</p>}
          {plan === 'stuck' && <><pre className="whitespace-pre-wrap break-words font-mono text-[13px] leading-5 max-h-40 overflow-y-auto border-l-4 border-warn pl-3" tabIndex={0}>{what!.reason}</pre>{step && <p className="font-semibold">{step}</p>}</>}
          {info && info.status !== 'ready' && (!what || mine) && <Cannot info={info} />}
          {info?.status === 'ready' && info.reason && (!what || mine) && <p className="text-sm text-muted">{info.reason}</p>}
        </div>

        </div>
        <div className="space-y-3.5 min-w-0">
        {!what && load}
        {plan === 'ask' ? (
          <Ask>
            <Button onClick={onOriginal} disabled={!!busy}>{busy === 'loading' ? 'Loading and compiling…' : 'Use the original CardDemo version'}</Button>
            {!cannotConvert && <Button variant="secondary" onClick={() => setOpen(!open)} disabled={!!busy}>Convert my version</Button>}
          </Ask>
        ) : (canTest || (!cannotConvert && (what || info))) && (
          <Ask>
            {canTest && <Button variant={!what && load && !isLoaded ? 'secondary' : 'primary'} onClick={onTest} disabled={!!busy}>{busy === 'loading' && !what ? 'Loading and compiling…' : 'Test this program'}</Button>}
            {!cannotConvert && <Button variant="secondary" onClick={() => { if (!open && !what) onAskConvert(); setOpen(!open) }} disabled={!!busy}>Convert it to another language</Button>}
          </Ask>
        )}
        {cannotConvert && plan !== 'stuck' && <p className="text-sm text-muted">{about!.reason}</p>}
        {open && !cannotConvert && <Convert languages={opt?.languages} ready={!!about} refused={refused} disabled={!!busy} onConvert={onConvert} />}
        <dl className="border-t border-line pt-3 text-sm space-y-2">
          <Detail name="Type">{kind}</Detail>
          {size && <Detail name="Size"><span className="font-mono">{size} lines</span></Detail>}
        </dl>
        </div>
      </div>
    </section>
  )
}

const Detail = ({ name, children }: { name: string; children: React.ReactNode }) => <div className="flex justify-between gap-4"><dt className="text-muted">{name}</dt><dd className="font-semibold text-right first-letter:uppercase">{children}</dd></div>

const Ask = ({ children }: { children: React.ReactNode }) => <div><h3 className="text-base font-semibold mb-2">What do you want to do?</h3><div className="grid gap-2.5">{children}</div></div>

function Cannot({ info }: { info: ModuleInfo }) {
  return (
    <div className={`border-l-4 pl-3 text-sm ${info.status === 'failed' ? 'border-fail' : 'border-warn'}`}>
      <p className="font-semibold">{info.status === 'subroutine' ? `${info.name} is tested through the program that calls it` : `${info.name} cannot run here`}</p>
      <pre className="whitespace-pre-wrap break-words font-mono text-[13px] mt-1 max-h-40 overflow-y-auto" tabIndex={0}>{info.reason}</pre>
    </div>
  )
}

/** The language question. The list is the server's; a language it cannot run is shown with the reason and cannot be chosen. */
export function Convert({ languages, ready, refused, disabled, onConvert }: { languages?: AnyLanguage[]; ready: boolean; refused: string; disabled: boolean; onConvert: (to: string) => void }) {
  const [to, setTo] = useState('')
  if (refused) return <p className="text-sm border-l-4 border-warn pl-3">{refused}</p>
  if (!languages || !ready) return <p className="text-sm text-muted" role="status">Loading the languages…</p>
  return (
    <div className="flex flex-wrap items-end gap-3">
      <Lang label="Which language do you want to convert it to?" value={to} onChange={setTo} languages={languages} disabled={disabled} choose />
      {to && <Button onClick={() => onConvert(to)} disabled={disabled}>Convert to {languages.find((l) => l.id === to)!.name}</Button>}
    </div>
  )
}
