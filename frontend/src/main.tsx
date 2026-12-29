import './components/Tema'
import React from 'react'
import ReactDOM from 'react-dom/client'
if(location.pathname==='/asistencia'){
 const sede=new URLSearchParams(location.search).get('sede')||''
 const codigo=new URLSearchParams(location.hash.slice(1)).get('entrada')
 if(codigo){
   sessionStorage.setItem('entrada-'+sede,codigo)
   history.replaceState(null,'',location.pathname+location.search)
 }
 sessionStorage.setItem('qr-personal',sede)
}
const personal=location.pathname==='/asistencia'||(location.pathname==='/'&&!!sessionStorage.getItem('qr-personal')&&new URLSearchParams(location.search).has('code'))
const App=React.lazy(()=>location.pathname==='/fotos'?import('./components/Evidencias'):personal?import('./pages/Operacion').then(m=>({default:m.PersonalQR})):window.location.pathname==='/registro-cliente'?import('./pages/RegistroClientePage'):import('./App'))
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <React.Suspense fallback={<p className="p-8" role="status">Abriendo…</p>}><App /></React.Suspense>
  </React.StrictMode>,
)
