import { useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../api'
import { useStore } from '../store'
import { ErrorPanel } from '../ui'

export default function Home() {
  const s = useStore()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<unknown>(null)

  const load = async (file?: File) => {
    setBusy(true); setErr(null)
    try {
      await (file ? api.upload(file) : api.loadSample())
      s.setLoaded((await api.source()).source)
      nav('/analysis')
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  return (
    <div className="px-12 py-14 max-w-4xl">
      <h1 className="text-[52px] leading-[1.05] font-bold">Test the old code<br />before anyone touches it.</h1>
      <p className="text-xl mt-6 max-w-2xl leading-snug">
        Gemini suggests inputs. The original COBOL program, run on GnuCOBOL, decides every expected output.
      </p>
      <div className="mt-10 flex items-center gap-5 flex-wrap">
        <button onClick={() => load()} disabled={busy}
          className="h-14 px-8 rounded-[4px] bg-ink text-white text-lg font-display font-bold hover:bg-accent disabled:opacity-40">
          {busy ? 'Loading and compiling…' : s.moduleLoaded ? 'Reload CBACT04C' : 'Load CBACT04C'}
        </button>
        {s.moduleLoaded && <span className="text-pass font-semibold text-lg">Loaded and compiled</span>}
      </div>
      <div className="mt-6 max-w-xl"><ErrorPanel error={err} onRetry={() => load()} /></div>
      <label className="mt-8 flex items-center gap-3 text-sm text-muted">
        <span>Or upload a .cbl file</span>
        <input type="file" accept=".cbl,.cob,.cpy,.txt" disabled={busy} onChange={(e) => e.target.files?.[0] && load(e.target.files[0])}
          className="text-sm file:mr-3 file:h-8 file:px-3 file:rounded-[4px] file:border file:border-rule file:bg-white file:text-ink file:font-medium hover:file:bg-page" />
      </label>
      <p className="mt-10 text-sm text-muted max-w-xl">
        CBACT04C is from <a className="text-accent underline" href="https://github.com/aws-samples/aws-mainframe-modernization-carddemo" target="_blank" rel="noreferrer">AWS CardDemo</a>, Apache-2.0. Only this open-source code is sent to Gemini.
      </p>
    </div>
  )
}
