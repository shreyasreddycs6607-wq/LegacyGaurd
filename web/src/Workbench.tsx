import { BrowserRouter } from 'react-router'
import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/editor/editor.api'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import App from './App.tsx'
import { StoreProvider } from './store.tsx'

// Bundle Monaco locally so the demo does not depend on a CDN.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })

/** The app itself. It is loaded after sign-in, so that the sign-in page opens fast. */
export default function Workbench() { return <BrowserRouter><StoreProvider><App /></StoreProvider></BrowserRouter> }
