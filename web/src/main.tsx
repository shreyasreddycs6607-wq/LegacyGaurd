import { StrictMode, Suspense, lazy } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import SignIn from './SignIn.tsx'

const Workbench = lazy(() => import('./Workbench.tsx'))

createRoot(document.getElementById('root')!).render(
  <StrictMode><SignIn><Suspense fallback={<p role="status" className="p-8 text-muted">Opening…</p>}><Workbench /></Suspense></SignIn></StrictMode>,
)
