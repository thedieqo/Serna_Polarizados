import AccesoAdministrador from '../components/AccesoAdministrador'
import CajaPage from './CajaPage'
import {EquipoSede,Informe} from './Operacion'
import VentasPage from './VentasPage'
import {useNavigation} from '../lib/useNavigation'
import {useEffect,useState} from 'react'
import api from '../services/api'
import {errorSoporte} from '../components/soporte/Conversacion'
import PersonalPage from './PersonalPage'
import InventarioPage from './InventarioPage'
import PendientesPage from './PendientesPage'
type Sede={id:string;nombre:string;operativa:boolean}
type Garantia={anterior_software?:boolean;vidrios?:string[];estado?:string;id:string;instalacion_id:number;placa:string;motivo:string;descripcion:string;fecha_atencion:string}
const accesos=[['ventas','Ventas'],['inventario','Inventario'],['caja','Caja y gastos'],['empleados','Empleados'],['garantias','Garantías'],['pendientes','Pendientes']]
export default function PanelSede({sede,alCambiar}:{sede:Sede;alCambiar:()=>void}){
 const [saved,setVista]=useNavigation(`sede:${sede.id}:vista`,'inicio');const vista=accesos.some(a=>a[0]===saved)?saved:'inicio'
 const [lista,setLista]=useState<Garantia[]>([]),[pagina,setPagina]=useState(0),[mas,setMas]=useState(false),[loading,setLoading]=useState(false),[error,setError]=useState('')
 useEffect(()=>{if(vista!=='garantias')return;let vivo=true;setLoading(true);setError('');api.get('/sede/garantias',{params:{offset:pagina*20}}).then(r=>{if(vivo){setLista(r.data.registros);setMas(r.data.hay_mas)}}).catch(e=>{if(vivo)setError(errorSoporte(e))}).finally(()=>{if(vivo)setLoading(false)});return()=>{vivo=false}},[vista,pagina,sede.id])
 return <section className="panel-sede branch-minimal"><header className="gerencia-heading"><h2>{sede.nombre}</h2></header>{!sede.operativa?<p className="gerencia-nota">Esta sede está registrada. Sus funciones están pendientes de configuración.</p>:<>{vista!=='inicio'&&<button className="gerencia-volver" onClick={()=>setVista('inicio')}>← Volver a la sede</button>}{vista==='inicio'&&<AccesoAdministrador sede={sede.id}/>}{vista==='inicio'&&<div className="sede-modulos">{accesos.map(([id,label])=><button key={id} onClick={()=>{setVista(id);setPagina(0)}}><strong>{label}</strong><span aria-hidden="true">›</span></button>)}</div>}{vista==='ventas'&&<><VentasPage/><Informe/></>}{vista==='inventario'&&<InventarioPage/>}{vista==='caja'&&<CajaPage/>}{vista==='empleados'&&<><PersonalPage sedeInicial={sede.id} sedeFija alCambiar={alCambiar}/><EquipoSede/></>}{vista==='pendientes'&&<PendientesPage alCambiar={alCambiar}/>}{vista==='garantias'&&<><h3>Garantías</h3>{error&&<p role="alert">{error}</p>}{loading?<p role="status">Cargando…</p>:<div className="branch-warranties">{lista.map(r=><article key={r.id}><header><h4>{r.placa}</h4><span>SP{r.instalacion_id}</span></header>{r.anterior_software&&<p>Vehículo anterior al software</p>}<p>{r.vidrios?.join(' · ')}</p><p>{r.motivo==='material'?'Defecto de material':r.motivo==='instalacion'?'Defecto de instalación':r.motivo} · {r.estado==='en_proceso'?'En proceso':'Cerrada'}</p><details><summary>Ver atención</summary><p>{r.descripcion}</p><small>{new Date(r.fecha_atencion).toLocaleString('es-CO',{timeZone:'America/Bogota'})}</small></details></article>)}{!lista.length&&<p className="gerencia-nota">Sin garantías registradas.</p>}</div>}{(pagina>0||mas)&&<div className="gerencia-paginacion"><button disabled={!pagina||loading} onClick={()=>setPagina(n=>n-1)}>Anterior</button><button disabled={!mas||loading} onClick={()=>setPagina(n=>n+1)}>Siguiente</button></div>}</>}</>}</section>
}
