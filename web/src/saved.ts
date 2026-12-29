import { useSyncExternalStore } from 'react'

/** A small choice that stays in this browser and is the same on every screen. */
function saved(key: string, start: string) {
  const heard = new Set<() => void>()
  let memory = start
  const get = () => { try { return localStorage.getItem(key) ?? memory } catch { return memory } }
  const set = (v: string) => {
    memory = v
    try { if (v) localStorage.setItem(key, v); else localStorage.removeItem(key) } catch { /* private window: it lasts until the page closes */ }
    heard.forEach((f) => f())
  }
  const listen = (f: () => void) => { heard.add(f); return () => { heard.delete(f) } }
  return { get, set, use: () => useSyncExternalStore(listen, get, () => start) }
}

/** 'simple' or 'advanced': how much detail the screens show. The data and the server are the same in both. */
export const mode = saved('lg.mode', 'simple')
export const useAdvanced = () => mode.use() === 'advanced'
/** The project the person works on, so that no screen asks for it twice. */
export const currentProject = saved('lg.project', '')
/** The Knowledge record of that project, as the Knowledge workspace names it. */
export const knowledgeProject = saved('lg.knowledge', '')
