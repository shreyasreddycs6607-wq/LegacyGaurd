import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import './index.css'
import App from './App.tsx'
import SignIn from './SignIn.tsx'
import { StoreProvider } from './store.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode><SignIn><BrowserRouter><StoreProvider><App /></StoreProvider></BrowserRouter></SignIn></StrictMode>,
)
