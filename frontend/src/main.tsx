import React from 'react'
import ReactDOM from 'react-dom/client'
const App=React.lazy(()=>window.location.pathname==='/registro-cliente'?import('./pages/RegistroClientePage'):import('./App'))
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <React.Suspense fallback={<p className="p-8" role="status">Abriendo…</p>}><App /></React.Suspense>
  </React.StrictMode>,
)
