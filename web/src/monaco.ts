import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/editor/editor.api'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'

// Bundle Monaco locally so the demo does not depend on a CDN. Only screens that show an editor fetch it.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })
