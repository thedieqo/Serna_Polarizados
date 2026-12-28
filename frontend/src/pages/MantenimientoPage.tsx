import {useEffect,useState} from 'react'
import api from '../services/api'
import './MantenimientoPage.css'
type Estado='pendiente'|'en_revision'|'resuelto'
type Datos={titulo:string;detalle:string;estado:Estado}
type Pendiente=Datos&{id:string;revision:number;historial:(Datos&{fecha:string;por:string})[]}
type HistorialGerencia={email_anterior:string|null;email_nuevo:string|null;motivo:string;actor:string;created_at:string}
type ConfigGerencia={email:string|null;asignado:boolean;revision:number;updated_by:string|null;updated_at:string|null;historial:HistorialGerencia[]}
const estados:Record<Estado,string>={pendiente:'Pendiente',en_revision:'En revisión',resuelto:'Resuelto'}
const vacio:Datos={titulo:'',detalle:'',estado:'pendiente'}
function msg(e:unknown,fallback:string){const x=e as {detail?:unknown;response?:{data?:{detail?:unknown}}};const d=x?.response?.data?.detail??x?.detail;return typeof d==='string'?d:fallback}
function fecha(v:string|null){if(!v)return '—';const d=new Date(v);return isNaN(d.getTime())?'—':d.toLocaleString('es-CO',{timeZone:'America/Bogota'})}
export default function MantenimientoPage(){
 const [lista,setLista]=useState<Pendiente[]>([]),[loading,setLoading]=useState(true),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 const [editor,setEditor]=useState<{id:string;revision?:number}|null>(null),[datos,setDatos]=useState<Datos>(vacio),[resueltos,setResueltos]=useState(false)
 const [revocar,setRevocar]=useState(false)
 const [gerencia,setGerencia]=useState<ConfigGerencia|null>(null),[gerenciaError,setGerenciaError]=useState(''),[gerenciaOk,setGerenciaOk]=useState(''),[nuevoCorreo,setNuevoCorreo]=useState(''),[motivo,setMotivo]=useState(''),[gerenciaBusy,setGerenciaBusy]=useState(false),[confirmando,setConfirmando]=useState(false)
 async function cargar(){setLoading(true);setError('');try{const r=await api.get('/mantenimiento/pendientes');setLista(r.data.pendientes)}catch{setError('No pudimos cargar los pendientes. Intenta nuevamente.')}finally{setLoading(false)}}
 async function cargarGerencia(){setGerenciaError('');try{const r=await api.get<ConfigGerencia>('/mantenimiento/gerencia');setGerencia(r.data);setNuevoCorreo(r.data.email??'')}catch(e){setGerenciaError(msg(e,'No pudimos cargar el correo de Dirección General.'))}}
 useEffect(()=>{void cargar();void cargarGerencia()},[])
 async function guardar(){if(!editor)return;setBusy(true);setError('');try{if(editor.revision)await api.put('/mantenimiento/pendientes/'+editor.id,{...datos,revision:editor.revision});else await api.post('/mantenimiento/pendientes',{...datos,id:editor.id});setEditor(null);await cargar()}catch(e){setError(msg(e,'No pudimos guardar. Conservamos lo que escribiste.'))}finally{setBusy(false)}}
 async function guardarGerencia(){if(!gerencia)return;const asignando=!gerencia.asignado;setGerenciaBusy(true);setGerenciaError('');setGerenciaOk('');try{const r=await api.put<ConfigGerencia>('/mantenimiento/gerencia',{email:revocar?null:nuevoCorreo,motivo,revision:gerencia.revision});setGerencia(r.data);setNuevoCorreo(r.data.email??'');setMotivo('');setConfirmando(false);setRevocar(false);setGerenciaOk(revocar?'Acceso revocado.':asignando?'Acceso autorizado.':'Acceso actualizado.')}catch(e){setGerenciaError(msg(e,'No pudimos actualizar el correo. Conservamos lo que escribiste.'));setConfirmando(false);await cargarGerencia()}finally{setGerenciaBusy(false)}}
 const correoIgual=Boolean(gerencia?.email&&nuevoCorreo.trim().toLowerCase()===gerencia.email.toLowerCase())
 const puedeGuardar=Boolean(gerencia&&!correoIgual&&motivo.trim().length>=10&&nuevoCorreo.trim())
 const pendientesVisibles=lista.filter(p=>resueltos||p.estado!=='resuelto')
 return <section className="mantenimiento">
 <header><div><h2>Control de acceso</h2></div></header>

 <section className="mantenimiento-seccion" aria-labelledby="gerencia-titulo">
  <div className="mantenimiento-seccion-head"><div><p className="mantenimiento-eyebrow">Acceso delegado</p><h3 id="gerencia-titulo">Dirección General</h3><p>Una cuenta puede gestionar todas las sedes. Solo tú puedes cambiar este permiso.</p></div></div>
  {gerenciaError&&<p role="alert">{gerenciaError}</p>}
  {gerenciaOk&&<p className="mantenimiento-ok" role="status">{gerenciaOk}</p>}
  {gerencia?<form className="mantenimiento-gerencia-form" onSubmit={e=>{e.preventDefault();if(puedeGuardar){setRevocar(false);setConfirmando(true)}}}>
   <div className="mantenimiento-gerencia-actual"><span>Correo autorizado</span><strong>{gerencia.email??'Sin asignar'}</strong></div>
   <fieldset disabled={gerenciaBusy||confirmando}><label>Correo de Dirección General<input type="email" required maxLength={254} value={nuevoCorreo} onChange={e=>setNuevoCorreo(e.target.value)} placeholder="correo@ejemplo.com" autoComplete="email"/></label><label>Motivo del cambio <span className="mantenimiento-obligatorio">(obligatorio, mínimo 10 caracteres)</span><textarea required minLength={10} maxLength={300} rows={3} value={motivo} onChange={e=>setMotivo(e.target.value)} placeholder="¿Por qué se modifica este acceso?"/></label><div className="mantenimiento-actions"><button disabled={!puedeGuardar}>{gerenciaBusy?'Guardando…':'Guardar acceso'}</button><button type="button" disabled={gerenciaBusy} onClick={()=>{setNuevoCorreo(gerencia.email??'');setMotivo('');setGerenciaError('');setGerenciaOk('');setConfirmando(false)}}>Cancelar</button>{gerencia.asignado&&<button type="button" disabled={gerenciaBusy||confirmando||motivo.trim().length<10} onClick={()=>{setRevocar(true);setConfirmando(true)}}>Revocar acceso</button>}</div></fieldset>
   {confirmando&&<div className="mantenimiento-confirmar" role="alertdialog" aria-labelledby="confirmar-titulo"><h4 id="confirmar-titulo">Confirmar cambio de acceso</h4>{revocar?<p>¿Retirar el acceso de {gerencia.email}?</p>:<p>Vas a cambiar el correo de Dirección General de <strong>{gerencia.email??'Sin asignar'}</strong> a <strong>{nuevoCorreo.trim().toLowerCase()}</strong>. El correo anterior perderá los permisos de Dirección General y el nuevo correo los obtendrá al iniciar sesión con Google.</p>}<div className="mantenimiento-actions"><button type="button" className="mantenimiento-peligro" disabled={gerenciaBusy} onClick={()=>void guardarGerencia()}>{gerenciaBusy?'Guardando…':revocar?'Sí, revocar':'Confirmar acceso'}</button><button type="button" disabled={gerenciaBusy} onClick={()=>setConfirmando(false)}>No, revisar</button></div></div>}
  </form>:!gerenciaError&&<p role="status">Cargando configuración de Dirección General…</p>}
 </section>

 <section className="mantenimiento-seccion" aria-labelledby="historial-titulo">
  <div className="mantenimiento-seccion-head"><div><p className="mantenimiento-eyebrow">Sección 2 · Auditoría</p><h3 id="historial-titulo">Historial de modificaciones</h3><p>Cada cambio queda registrado con correo anterior, correo nuevo, responsable, motivo y fecha.</p></div></div>
  {gerencia?.historial.length?<ol className="mantenimiento-historial">{gerencia.historial.map((h,i)=><li key={i}><div className="mantenimiento-historial-top"><strong>{h.email_anterior??'Sin asignar'} → {h.email_nuevo??'Sin asignar'}</strong><span>{fecha(h.created_at)}</span></div><p>{h.motivo}</p><small>Responsable: {h.actor}</small></li>)}</ol>:<p>No hay cambios registrados todavía.</p>}
 </section>

 <section className="mantenimiento-seccion" aria-labelledby="pendientes-titulo">
  <div className="mantenimiento-seccion-head"><div><p className="mantenimiento-eyebrow">Sección 3 · Software</p><h3 id="pendientes-titulo">Pendientes de mantenimiento</h3><p>Pendientes y decisiones del software.</p></div><button disabled={busy} onClick={()=>{setEditor({id:crypto.randomUUID()});setDatos(vacio)}}>Agregar pendiente</button></div>
  {error&&<p role="alert">{error} <button disabled={busy} onClick={()=>void cargar()}>Actualizar lista</button></p>}
  {editor&&<form onSubmit={e=>{e.preventDefault();void guardar()}}><fieldset disabled={busy}><label>Título<input required minLength={3} maxLength={160} value={datos.titulo} onChange={e=>setDatos({...datos,titulo:e.target.value})}/></label><label>Detalle<textarea rows={5} maxLength={6000} value={datos.detalle} onChange={e=>setDatos({...datos,detalle:e.target.value})}/></label><label>Estado<select value={datos.estado} onChange={e=>setDatos({...datos,estado:e.target.value as Estado})}>{Object.entries(estados).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><div className="mantenimiento-actions"><button>{busy?'Guardando…':'Guardar'}</button><button type="button" onClick={()=>setEditor(null)}>Cancelar</button></div></fieldset></form>}
  <label className="mantenimiento-filter"><input type="checkbox" checked={resueltos} onChange={e=>setResueltos(e.target.checked)}/>Mostrar resueltos</label>
  {loading?<p role="status">Cargando pendientes…</p>:<div>{pendientesVisibles.map(p=><article key={p.id}><div><span className="mantenimiento-status">{estados[p.estado]}</span><h4>{p.titulo}</h4><p>{p.detalle}</p>{p.historial.length>0&&<details><summary>Ver historial</summary><ol>{[...p.historial].reverse().map((h,i)=><li key={i}><strong>{estados[h.estado]} · {fecha(h.fecha)}</strong><p>{h.titulo}</p><p>{h.detalle}</p><small>{h.por}</small></li>)}</ol></details>}</div><button disabled={busy} onClick={()=>{setEditor({id:p.id,revision:p.revision});setDatos({titulo:p.titulo,detalle:p.detalle,estado:p.estado})}}>Editar</button></article>)}{!pendientesVisibles.length&&<p>No hay pendientes en esta vista.</p>}</div>}
 </section>
 </section>
}
