import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, ApiError, moduleRef, type Analysis, type Coverage, type Health, type Job, type ModuleInfo, type ParityReport } from './api'
import type { Handover, Upload } from './recognised'

type Snap = { source: string | null; moduleLoaded: boolean; analysis: Analysis | null; jobId: string | null
  job: Job | null; accepted: number; parity: ParityReport | null; reportReady: boolean }

type Store = {
  modules: ModuleInfo[]
  modulesError: ApiError | null
  refreshModules: () => void
  currentId: string
  selectModule: (id: string) => void
  health: Health | null
  /** Who answers: Gemini, or Ollama when the server runs a local model. */
  ai: string
  healthError: ApiError | null
  refreshHealth: () => void
  source: string | null
  moduleLoaded: boolean
  /** `quiet`: the app loaded it by itself, so nothing that could reach the AI model may follow until the person asks. */
  setLoaded: (source: string, quiet?: boolean) => void
  /** Take back a load: the program is not loaded any more, and the one chosen before is chosen again. */
  unload: (before: string) => void
  /** The file opened on Home, and the one on its way to Convert code. Both stay in this browser's memory. */
  upload: Upload | null
  setUpload: (u: Upload | null) => void
  handover: Handover | null
  setHandover: (h: Handover | null) => void
  analysis: Analysis | null
  setAnalysis: (a: Analysis) => void
  job: Job | null
  jobId: string | null
  startJob: (id: string) => void
  jobError: ApiError | null
  /** What every test that was not rejected reaches, those written by hand included. */
  coverage: Coverage | null
  refreshCoverage: () => void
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
  const [currentId, setCurrentId] = useState(() => {
    const id = localStorage.getItem('lg.current') || moduleRef.id
    moduleRef.id = id
    return id
  })
  const [modules, setModules] = useState<ModuleInfo[]>([])
  const [modulesError, setModulesError] = useState<ApiError | null>(null)
  const saved = useRef<Record<string, Snap>>({})
  const [source, setSource] = useState<string | null>(null)
  const [moduleLoaded, setModuleLoaded] = useState(localStorage.getItem('lg.module.' + currentId) === '1')
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [jobId, setJobId] = useState<string | null>(localStorage.getItem('lg.job.' + currentId))
  const [job, setJob] = useState<Job | null>(null)
  const [jobError, setJobError] = useState<ApiError | null>(null)
  const [accepted, setAccepted] = useState(0)
  const [coverage, setCoverage] = useState<Coverage | null>(null)
  const [parity, setParity] = useState<ParityReport | null>(null)
  const [reportReady, setReportReady] = useState(false)
  const [upload, setUpload] = useState<Upload | null>(null)
  const [handover, setHandover] = useState<Handover | null>(null)
  const quiet = useRef('')

  const refreshHealth = useCallback(() => {
    api.health().then((h) => { setHealth(h); setHealthError(null) }).catch((e) => setHealthError(asApiError(e)))
  }, [])
  const refreshModules = useCallback(() => {
    api.modules().then((m) => { setModules(m); setModulesError(null) }).catch((e) => setModulesError(asApiError(e)))
  }, [])
  useEffect(() => { refreshModules() }, [refreshModules])

  const selectModule = (id: string) => {
    if (id === currentId) return
    saved.current[currentId] = { source, moduleLoaded, analysis, jobId, job, accepted, parity, reportReady }
    const snap = saved.current[id]
    moduleRef.id = id
    localStorage.setItem('lg.current', id)
    setCurrentId(id)
    setSource(snap?.source ?? null)
    setModuleLoaded(snap?.moduleLoaded ?? localStorage.getItem('lg.module.' + id) === '1')
    setAnalysis(snap?.analysis ?? null)
    setJobId(snap ? snap.jobId : localStorage.getItem('lg.job.' + id))
    setJob(snap?.job ?? null); setJobError(null)
    setAccepted(snap?.accepted ?? 0)
    setParity(snap?.parity ?? null)
    setReportReady(snap?.reportReady ?? false)
  }

  const unload = (before: string) => {
    localStorage.removeItem('lg.module.' + currentId)
    setSource(null); setModuleLoaded(false); setAnalysis(null); setJobId(null); setJob(null); setAccepted(0); setParity(null); setReportReady(false)
    selectModule(before)
    delete saved.current[currentId]
  }

  useEffect(() => { refreshHealth(); const t = setInterval(refreshHealth, 10_000); return () => clearInterval(t) }, [refreshHealth])

  // Restore the loaded module's source after a reload. Forget it only if the server no longer has it,
  // not on a network blip (an API restart mid-demo must not reset the session).
  useEffect(() => {
    if (!moduleLoaded || source) return
    let tries = 0
    const load = () => api.source().then((s) => setSource(s.source)).catch((e) => {
      if (asApiError(e).code === 'not_found') { setModuleLoaded(false); localStorage.removeItem('lg.module.' + currentId) }
      else if (++tries < 30) setTimeout(load, 2000)
    })
    load()
  }, [moduleLoaded, source, currentId])

  // No job remembered in this browser (new browser, cleared storage): pick up the module's latest job on the server.
  useEffect(() => {
    if (!moduleLoaded || jobId) return
    let live = true
    api.jobs().then((js) => { if (live && js[0]) setJobId(js[0].job_id) }).catch(() => {})
    return () => { live = false }
  }, [moduleLoaded, jobId, currentId])

  // After a reload, rebuild the sidebar's progress from the server. A job means analysis already ran,
  // so analyze() returns the saved analysis without calling Gemini.
  useEffect(() => {
    if (!moduleLoaded || !jobId || quiet.current === currentId) return
    let live = true
    api.analyze().then((a) => { if (live) setAnalysis((cur) => cur ?? a) }).catch(() => {})
    return () => { live = false }
  }, [moduleLoaded, jobId, currentId])

  // Tests can exist without a job: an engineer can write them by hand.
  useEffect(() => {
    if (!moduleLoaded) return
    let live = true
    api.tests().then((ts) => { if (live) setAccepted(ts.filter((t) => t.decision === 'accepted').length) }).catch(() => {})
    return () => { live = false }
  }, [moduleLoaded, jobId, currentId])

  // Counted on the server from the tests themselves, so tests added or rejected after a job are in it.
  const running = job?.status === 'running' || job?.status === 'queued'
  const refreshCoverage = useCallback(() => {
    const id = moduleRef.id
    api.coverage().then((c) => { if (moduleRef.id === id) setCoverage(c) }).catch(() => {})
  }, [])
  useEffect(() => {
    setCoverage(null)
    if (moduleLoaded && !running) refreshCoverage()
  }, [moduleLoaded, running, currentId, refreshCoverage])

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
        if (err.code === 'not_found') { setJobId(null); localStorage.removeItem('lg.job.' + currentId); return }
        if (++fails < 30) setTimeout(tick, 2000) // bounded: never an endless spinner
      }
    }
    tick()
    return () => { pollGen.current++ }
  }, [jobId, refreshHealth, currentId])

  const value: Store = {
    modules, modulesError, refreshModules, currentId, selectModule,
    health, ai: health?.backend ?? 'Gemini', healthError, refreshHealth, source, moduleLoaded,
    // moduleRef, not currentId: the module may have been chosen a moment ago, in the same step
    setLoaded: (s, byItself = false) => { quiet.current = byItself ? moduleRef.id : ''; setSource(s); setModuleLoaded(true); localStorage.setItem('lg.module.' + moduleRef.id, '1') },
    unload, upload, setUpload, handover, setHandover,
    analysis, setAnalysis,
    job, jobId, jobError,
    startJob: (id) => { setJob(null); setJobId(id); localStorage.setItem('lg.job.' + currentId, id) },
    coverage, refreshCoverage, accepted, setAccepted, parity, setParity, reportReady, setReportReady,
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
