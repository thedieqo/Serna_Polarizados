import './components/Tema'
import React from 'react'
import ReactDOM from 'react-dom/client'
if(location.pathname==='/asistencia')sessionStorage.setItem('qr-personal',new URLSearchParams(location.search).get('sede')||'')
const personal=location.pathname==='/asistencia'||(location.pathname==='/'&&!!sessionStorage.getItem('qr-personal')&&new URLSearchParams(location.search).has('code'))
const App=React.lazy(()=>location.pathname==='/fotos'?import('./components/Evidencias'):personal?import('./pages/Operacion').then(m=>({default:m.PersonalQR})):window.location.pathname==='/registro-cliente'?import('./pages/RegistroClientePage'):import('./App'))
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <React.Suspense fallback={<p className="p-8" role="status">Abriendo…</p>}><App /></React.Suspense>
  </React.StrictMode>,
)
