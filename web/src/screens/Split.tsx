import type { ReactNode } from 'react'
import CodeView, { type Focus } from '../CodeView'
import { useStore } from '../store'

/** COBOL source on the left, the step's data on the right. */
export default function Split({ children, focus, hit, executable }: { children: ReactNode; focus?: Focus; hit?: number[]; executable?: number[] }) {
  const { source } = useStore()
  return (
    <div className="flex h-full min-h-0">
      <div className="w-[46%] shrink-0 border-r border-line bg-[#1e1e1e]">
        <CodeView source={source ?? ''} focus={focus} hit={hit} executable={executable} />
      </div>
      <div className="flex-1 min-w-0 overflow-auto p-6 space-y-5">{children}</div>
    </div>
  )
}
