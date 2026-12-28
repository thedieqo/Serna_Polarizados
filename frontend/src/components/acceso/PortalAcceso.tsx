import SelectorTema from '../Tema'
import type {ReactNode} from 'react'
import './portal.css'
import {abrirSoporte} from '../soporte/SoporteChat'
export default function PortalAcceso({children}:{children:ReactNode}){
 return <main className="serna-welcome">
  <header className="welcome-top"><span>BlackPol</span><span className="welcome-private"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><rect x="6" y="10" width="12" height="10" rx="2"/><path d="M9 10V7a3 3 0 0 1 6 0v3"/></svg>Portal privado</span><SelectorTema/></header>
  <div className="welcome-center"><section className="welcome-content" aria-labelledby="welcome-title">
   <img className="welcome-logo" src="/blackpol.svg" alt="Instalador aplicando película a un vidrio" width="320" height="180"/>
   <h1 id="welcome-title">BlackPol</h1>
   <p className="welcome-description">Tu espacio de trabajo, en un solo lugar.</p>
   <div className="welcome-access">{children}</div>
  </section></div>
  <footer className="welcome-footer"><span>Acceso exclusivo para el equipo de BlackPol.</span><button type="button" className="welcome-contact" onClick={abrirSoporte}>¿Necesitas acceso? Contáctate aquí.</button></footer>
 </main>
}
