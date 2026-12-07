import {useNavigation} from '../lib/useNavigation'
import {useEffect,useState} from 'react'
import PanelSede from './PanelSede'
import api from '../services/api'
import {errorSoporte} from '../components/soporte/Conversacion'
import './gerencia.css'
type Sede={id:string;nombre:string;lavadero:boolean;operativa:boolean}
type Resumen={sedes:Sede[];equipo_por_sede:{sede:string|null;total:number;activos:number}[]}
export default function GerenciaPage({seleccionarSede,sedeInicial=null}:{seleccionarSede:(sede:string)=>Promise<void>;sedeInicial?:string|null}){
 const [,setVista]=useNavigation('gerencia-vista','sedes')
 const [sedeGuardada,guardarSede]=useNavigation('gerencia-sede','')
 const [conteos,setConteos]=useState<Record<string,number>>({})
 const [resumen,setResumen]=useState<Resumen|null>(null),[sede,setSede]=useState<Sede|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[revision,setRevision]=useState(0),[formulario,setFormulario]=useState(false),[nombre,setNombre]=useState(''),[ciudad,setCiudad]=useState('')
 useEffect(()=>{let vigente=true;void api.get('/gerencia/gestion/resumen').then(r=>{if(vigente)setResumen(r.data)}).catch(e=>{if(vigente)setError(errorSoporte(e))});return()=>{vigente=false}},[revision])
 useEffect(()=>{let vivo=true;async function cargar(){try{const r=await api.get('/checklist/conteos');if(vivo)setConteos(r.data)}catch{}}void cargar();const t=setInterval(()=>{if(document.visibilityState==='visible')void cargar()},30000);return()=>{vivo=false;clearInterval(t)}},[revision])
 // Resolver la sede guardada durante el render evita dibujar primero el
 // saludo o la lista mientras llega el catálogo autorizado.
 const destinoGuardado=resumen?.sedes.find(s=>s.id===(sedeGuardada||sedeInicial)&&(!s.operativa||s.id===sessionStorage.getItem('serna-sede')))||null
 const sedeVisible=sede||destinoGuardado
 const recuperando=Boolean((sedeGuardada||sedeInicial)&&!resumen&&!sede)
 function irSedes(){setVista('sedes');guardarSede('');setSede(null);setError('')}
 async function entrar(s:Sede){setBusy(true);setError('');try{if(s.operativa)await seleccionarSede(s.id);guardarSede(s.id);setSede(s)}catch(e){setError(errorSoporte(e))}finally{setBusy(false)}}
 async function crear(){setBusy(true);setError('');try{const r=await api.post('/gerencia/gestion/sedes',{nombre,ciudad});setFormulario(false);setNombre('');setCiudad('');setRevision(v=>v+1);guardarSede(r.data.id);setSede(r.data)}catch(e){setError(errorSoporte(e))}finally{setBusy(false)}}
 return <div className={`gerencia gerencia-simple${!sedeVisible?' gerencia-directory':''}`}>
 {error&&<p className="gerencia-error" role="alert">{error}</p>}
 {recuperando&&<p role="status">Recuperando el apartado…</p>}
 {!sedeVisible&&!recuperando&&<><div className="gerencia-section-title"><h2>Sedes</h2><button className="gerencia-create-quiet" onClick={()=>{setFormulario(v=>!v);setError('')}}>{formulario?'Cerrar':'Crear sede'}</button></div>
 {!resumen&&<p role="status" className="gerencia-nota">Cargando sedes…</p>}
 {formulario&&<form className="gerencia-editor" onSubmit={e=>{e.preventDefault();void crear()}}><h3>Nueva sede</h3><p className="gerencia-nota">Registra la sede. Sus funciones se configurarán después.</p><fieldset disabled={busy}><div className="gerencia-form-grid"><label>Nombre de la sede<input autoFocus required minLength={2} maxLength={100} placeholder="Nombre" value={nombre} onChange={e=>setNombre(e.target.value)}/></label><label>Ciudad<input required minLength={2} maxLength={100} placeholder="Ciudad" value={ciudad} onChange={e=>setCiudad(e.target.value)}/></label></div><div className="gerencia-form-actions"><button className="gerencia-primary">{busy?'Guardando…':'Guardar sede'}</button><button type="button" onClick={()=>setFormulario(false)}>Cancelar</button></div></fieldset></form>}
 <div className="gerencia-sedes">{resumen?.sedes.map(s=><button className="gerencia-sede-card" key={s.id} disabled={busy} onClick={()=>void entrar(s)}><h3>{s.nombre}</h3>{conteos[s.id]>0&&<b className="sede-notification" aria-label={`${conteos[s.id]} pendientes`}>{conteos[s.id]}</b>}<span aria-hidden="true">›</span></button>)}</div></>}
 {sedeVisible&&<><button className="gerencia-volver" onClick={irSedes}>← Todas las sedes</button><PanelSede key={sedeVisible.id} sede={sedeVisible} alCambiar={()=>setRevision(v=>v+1)}/></>}

 </div>
}
