import type { ReactNode } from 'react'
import CodeView, { type Focus } from '../CodeView'
import { useStore } from '../store'

/** COBOL source on the left, the step's data on the right. */
export default function Split({ children, focus, hit, executable }: { children: ReactNode; focus?: Focus; hit?: number[]; executable?: number[] }) {
  const { source } = useStore()
  return (
    <div className="flex flex-col lg:flex-row lg:h-full min-h-0">
      <div className="h-80 lg:h-auto lg:w-[42%] shrink-0 border-b lg:border-b-0 lg:border-r border-rule bg-surface">
        <CodeView source={source ?? ''} focus={focus} hit={hit} executable={executable} />
      </div>
      <div className="flex-1 min-w-0 split overflow-auto p-4 lg:p-5 space-y-5">{children}</div>
    </div>
  )
}
