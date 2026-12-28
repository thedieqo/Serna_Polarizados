import SelectorTema from './components/Tema'
import CajaPage from './pages/CajaPage'
import NuevaInstalacionPage from './pages/NuevaInstalacionPage'
import './pages/propietario.css'
import PendientesPage from './pages/PendientesPage'
import EquipoPage from './pages/EquipoPage'
import AgendaPage from './pages/AgendaPage'
import RecepcionesPage from './pages/RecepcionesPage'
import {useNavigation} from './lib/useNavigation'
import PersonalPage from './pages/PersonalPage'
import GerenciaPage from './pages/GerenciaPage'
import SoporteChat, {abrirSoporte} from './components/soporte/SoporteChat'
import MensajesPage from './pages/MensajesPage'
import TrabajoPage from './pages/TrabajoPage'
import InstaladoresPage from './pages/InstaladoresPage'
import { sedes } from './lib/sedes'
import InventarioPage from './pages/InventarioPage'
import { lazy, Suspense, useEffect, useState } from 'react'
import InstalacionesPage from './pages/InstalacionesPage'
import LoginScreen from './components/LoginScreen'
import { AuthProvider, useAuth } from './context/AuthContext'

const PropietarioPage=lazy(()=>import('./pages/PropietarioPage'))
const PagosPage=lazy(()=>import('./pages/PagosPage'))

const MantenimientoPage=lazy(()=>import('./pages/MantenimientoPage'))

import {EquipoSede,Informe} from './pages/Operacion'
type Tab = 'horarios' | 'informes' | 'caja' | 'pendientes' | 'mantenimiento' | 'pagos' | 'agenda' | 'recepciones' | 'personal' | 'gerencia' | 'nueva' | 'registro' | 'inventario' | 'ventas' | 'mi-trabajo' | 'instaladores' | 'mensajes'

const navItems: Array<{ id: Tab; label: string }> = [
  {id:'informes',label:'Informes'},
  {id:'horarios',label:'Equipo y horarios'},
  {id:'pendientes',label:'Pendientes'},
  {id:'mantenimiento',label:'Control de acceso'},
  {id:'agenda',label:'Agenda'},
  {id:'recepciones',label:'Recepción QR'},
  { id: 'gerencia', label: 'Dirección General' },
  { id: 'personal', label: 'Empleados' },
  { id: 'nueva', label: 'Nueva instalación' },
  { id: 'registro', label: 'Registro de instalaciones' },
  { id: 'ventas', label: 'Ventas y liquidación' },
  {id:'pagos',label:'Pagos'},
  { id: 'inventario', label: 'Inventario' },
  {id:'caja',label:'Caja y gastos'},
  { id: 'mensajes', label: 'Mensajes del equipo' },
  { id: 'instaladores', label: 'Instaladores' },
  { id: 'mi-trabajo', label: 'Mi trabajo' },
]

function AppShell(){
 const {loading,authorized,email,rol}=useAuth()
 if(loading)return <div className="min-h-screen bg-slate-50" aria-busy="true"><header className="bg-white border-b border-slate-200"><div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6"><h1 className="text-xl font-bold">BlackPol</h1></div></header><main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8"><p role="status" className="text-sm text-slate-500">Recuperando tu espacio…</p></main></div>
 if(!authorized)return <LoginScreen/>
 return <Workspace key={`${email}:${rol}`}/>
}

function Workspace() {
  const [activeTab, setActiveTab] = useNavigation('tab','gerencia')
  const { loading, authorized, email, signOut, rol, entrar, perfiles } = useAuth()

  const permitidas = rol === 'mantenimiento' ? ['mantenimiento'] : rol === 'call_center' ? ['agenda'] : rol === 'propietario' ? ['ventas','informes','inventario'] : rol === 'instalador' ? ['mi-trabajo'] : rol === 'administrador' ? ['recepciones','nueva','registro','agenda','inventario','caja','pendientes','horarios','informes'] : ['gerencia','agenda','mensajes','pagos']
  useEffect(()=>{if(new URLSearchParams(window.location.search).has('abrir_agenda')&&['call_center','administrador','gerencia'].includes(rol||'')){setActiveTab('agenda');history.replaceState(null,'',window.location.pathname)}},[])
  const tab = permitidas.includes(activeTab) ? activeTab : permitidas[0]

  const [cambioError,setCambioError] = useState('')
  const [cambiando,setCambiando] = useState(false)
  async function abrir(tab:string,sede?:string){setCambioError('');setCambiando(true);try{if(sede&&sede!==sessionStorage.getItem('serna-sede'))await entrar(rol!,sede);setActiveTab(tab as Tab)}catch{setCambioError('No se pudo cambiar de sede. Intenta nuevamente.')}finally{setCambiando(false)}}

  if (loading || !authorized) {
    return <LoginScreen />
  }

  return (
    <div className={`min-h-screen bg-slate-50${['propietario','gerencia'].includes(rol||'')?' owner-workspace':''}`}>
      <header className="bg-white border-b border-slate-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="owner-header-row flex flex-col sm:flex-row sm:justify-between sm:items-center py-4 sm:py-6 gap-2">
            <div className="flex items-center gap-3">
              <img src="/blackpol-icon.svg" alt="Logotipo BlackPol" className="h-10 w-10 rounded-lg object-contain shrink-0" />
              <div>
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900">BlackPol</h1>
                {!['propietario','gerencia'].includes(rol||'')&&<p className="text-xs sm:text-sm text-slate-500">{rol==='mantenimiento'?'Mantenimiento · Espacio privado':rol==='propietario'?'Propietario · Todas las sedes':`${sedes.find(s => s.id === sessionStorage.getItem('serna-sede'))?.nombre} · ${rol}`}</p>}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3 min-w-0 break-all">
              <SelectorTema />
              {!['propietario','gerencia'].includes(rol||'')&&<span className="text-xs text-slate-600">{email}</span>}{!['gerencia','mantenimiento','propietario'].includes(rol||'')&&<button className="text-xs text-blue-700" onClick={abrirSoporte}>Contacta a Dirección General</button>}
              <button
                type="button"
                onClick={() => void signOut()}
                className="owner-signout rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cerrar sesión
              </button>
            </div>
          </div>
        </div>
      </header>

      <nav className="bg-white border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex overflow-x-auto space-x-1 sm:space-x-2">
            {navItems.filter(item => permitidas.includes(item.id)).sort((a,b)=>rol==='administrador'?permitidas.indexOf(a.id)-permitidas.indexOf(b.id):0).map((item) => (
              <button
                key={item.id}
                aria-current={tab===item.id?'page':undefined}
                onClick={() => setActiveTab(item.id)}
                className={`px-4 py-3 text-sm font-medium whitespace-nowrap transition-all duration-200 border-b-2 ${
                  tab === item.id
                    ? 'border-blue-800 text-blue-800'
                    : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
                }`}
              >
                {rol==='propietario'&&item.id==='ventas'?'Resumen':rol==='gerencia'&&item.id==='gerencia'?'Sedes':rol==='gerencia'&&item.id==='agenda'?'Equipo':rol==='administrador'&&item.id==='agenda'?'Agendas':item.label}
              </button>
            ))}
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        {(!['mantenimiento','administrador'].includes(rol||'')&&rol!=='gerencia'&&tab!=='ventas')&&perfiles.find(p=>p.rol===rol)?.sedes.length!>1&&<div className="flex flex-wrap items-center justify-end gap-3 mb-6"><label className="text-sm" htmlFor="gerencia-sede">Sede de trabajo</label><select id="gerencia-sede" disabled={cambiando} className="rounded-lg border px-3 py-2 text-sm" value={sessionStorage.getItem('serna-sede')||''} onChange={e=>void abrir(tab,e.target.value)}>{perfiles.find(p=>p.rol===rol)?.sedes.map(s=><option key={s.id} value={s.id}>{s.nombre}</option>)}</select></div>}
        {cambioError&&<p role="alert">{cambioError}</p>}
        {rol === 'gerencia' && <div hidden={tab!=='gerencia'}><GerenciaPage seleccionarSede={async s=>{if(sessionStorage.getItem('serna-sede')!==s)await entrar('gerencia',s)}} /></div>}
        <Suspense fallback={<p role="status" className="text-sm text-slate-500">Cargando…</p>}><div key={sessionStorage.getItem('serna-sede')}>
        {tab==='horarios'&&<EquipoSede admin/>}{tab==='informes'&&<Informe owner={rol==='propietario'}/>}
        {tab === 'pendientes' && <PendientesPage/>}
        {tab === 'mantenimiento' && <MantenimientoPage />}
        {tab === 'agenda' && (rol==='gerencia'?<EquipoPage/>:<AgendaPage />)}
        {tab === 'pagos' && <PagosPage />}
        {tab === 'personal' && <PersonalPage sedeInicial={sessionStorage.getItem('serna-sede')||''} />}
        {tab === 'recepciones' && <RecepcionesPage />}
        {tab === 'nueva' && <NuevaInstalacionPage />}
        {tab === 'ventas' && <PropietarioPage />}
        {tab === 'registro' && <InstalacionesPage />}
        {tab === 'inventario' && <InventarioPage />}
        {tab === 'caja' && <CajaPage />}
        {tab === 'mi-trabajo' && <TrabajoPage />}
        {tab === 'mensajes' && <MensajesPage />}
        {tab === 'instaladores' && <InstaladoresPage />}
        </div></Suspense>
      </main>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
      <SoporteChat />
    </AuthProvider>
  )
}
