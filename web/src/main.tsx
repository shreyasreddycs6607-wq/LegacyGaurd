import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/editor/editor.api'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import './index.css'
import App from './App.tsx'
import { StoreProvider } from './store.tsx'

// Bundle Monaco locally so the demo does not depend on a CDN.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><StoreProvider><App /></StoreProvider></BrowserRouter></StrictMode>,
)
