import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, ApiError, type Analysis, type Health, type Job, type ParityReport } from './api'

type Store = {
  health: Health | null
  healthError: ApiError | null
  refreshHealth: () => void
  source: string | null
  moduleLoaded: boolean
  setLoaded: (source: string) => void
  analysis: Analysis | null
  setAnalysis: (a: Analysis) => void
  job: Job | null
  jobId: string | null
  startJob: (id: string) => void
  jobError: ApiError | null
  accepted: number
  setAccepted: (n: number) => void
  parity: ParityReport | null
  setParity: (p: ParityReport | null) => void
  reportReady: boolean
  setReportReady: (b: boolean) => void
}

const Ctx = createContext<Store | null>(null)
export const useStore = () => useContext(Ctx)!

const asApiError = (e: unknown) => (e instanceof ApiError ? e : new ApiError('network', String(e)))

export function StoreProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<Health | null>(null)
  const [healthError, setHealthError] = useState<ApiError | null>(null)
  const [source, setSource] = useState<string | null>(null)
  const [moduleLoaded, setModuleLoaded] = useState(localStorage.getItem('lg.module') === '1')
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [jobId, setJobId] = useState<string | null>(localStorage.getItem('lg.job'))
  const [job, setJob] = useState<Job | null>(null)
  const [jobError, setJobError] = useState<ApiError | null>(null)
  const [accepted, setAccepted] = useState(0)
  const [parity, setParity] = useState<ParityReport | null>(null)
  const [reportReady, setReportReady] = useState(false)

  const refreshHealth = useCallback(() => {
    api.health().then((h) => { setHealth(h); setHealthError(null) }).catch((e) => setHealthError(asApiError(e)))
  }, [])
  useEffect(() => { refreshHealth(); const t = setInterval(refreshHealth, 10_000); return () => clearInterval(t) }, [refreshHealth])

  // Restore the loaded module's source after a reload.
  useEffect(() => {
    if (moduleLoaded && !source) api.source().then((s) => setSource(s.source)).catch(() => { setModuleLoaded(false); localStorage.removeItem('lg.module') })
  }, [moduleLoaded, source])

  // Poll the current job every second until it reaches a terminal status.
  const pollGen = useRef(0)
  useEffect(() => {
    if (!jobId) return
    const gen = ++pollGen.current
    let fails = 0
    const tick = async () => {
      if (gen !== pollGen.current) return
      try {
        const j = await api.job(jobId)
        if (gen !== pollGen.current) return
        setJob(j); setJobError(null); fails = 0
        if (j.status === 'running' || j.status === 'queued') setTimeout(tick, 1000)
        else refreshHealth()
      } catch (e) {
        const err = asApiError(e)
        setJobError(err)
        if (err.code === 'not_found') { setJobId(null); localStorage.removeItem('lg.job'); return }
        if (++fails < 30) setTimeout(tick, 2000) // bounded: never an endless spinner
      }
    }
    tick()
    return () => { pollGen.current++ }
  }, [jobId, refreshHealth])

  const value: Store = {
    health, healthError, refreshHealth, source, moduleLoaded,
    setLoaded: (s) => { setSource(s); setModuleLoaded(true); localStorage.setItem('lg.module', '1') },
    analysis, setAnalysis,
    job, jobId, jobError,
    startJob: (id) => { setJob(null); setJobId(id); localStorage.setItem('lg.job', id) },
    accepted, setAccepted, parity, setParity, reportReady, setReportReady,
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
