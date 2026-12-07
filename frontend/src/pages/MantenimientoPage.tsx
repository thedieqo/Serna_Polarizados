import {useEffect,useState} from 'react'
import api from '../services/api'
import './MantenimientoPage.css'
type Estado='pendiente'|'en_revision'|'resuelto'
type Datos={titulo:string;detalle:string;estado:Estado}
type Pendiente=Datos&{id:string;revision:number;historial:(Datos&{fecha:string;por:string})[]}
const estados:Record<Estado,string>={pendiente:'Pendiente',en_revision:'En revisión',resuelto:'Resuelto'}
const vacio:Datos={titulo:'',detalle:'',estado:'pendiente'}
export default function MantenimientoPage(){
 const [lista,setLista]=useState<Pendiente[]>([]),[loading,setLoading]=useState(true),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 const [editor,setEditor]=useState<{id:string;revision?:number}|null>(null),[datos,setDatos]=useState<Datos>(vacio),[resueltos,setResueltos]=useState(false)
 async function cargar(){setLoading(true);setError('');try{const r=await api.get('/mantenimiento/pendientes');setLista(r.data.pendientes)}catch{setError('No pudimos cargar los pendientes. Intenta nuevamente.')}finally{setLoading(false)}}
 useEffect(()=>{void cargar()},[])
 async function guardar(){if(!editor)return;setBusy(true);setError('');try{if(editor.revision)await api.put('/mantenimiento/pendientes/'+editor.id,{...datos,revision:editor.revision});else await api.post('/mantenimiento/pendientes',{...datos,id:editor.id});setEditor(null);await cargar()}catch(e){const d=(e as {response?:{data?:{detail?:unknown}}}).response?.data?.detail;setError(typeof d==='string'?d:'No pudimos guardar. Conservamos lo que escribiste.')}finally{setBusy(false)}}
 return <section className="mantenimiento"><header><div><h2>Mantenimiento</h2><p>Pendientes y decisiones del software.</p></div><button disabled={busy} onClick={()=>{setEditor({id:crypto.randomUUID()});setDatos(vacio)}}>Agregar pendiente</button></header>
 {error&&<p role="alert">{error} <button disabled={busy} onClick={()=>void cargar()}>Actualizar lista</button></p>}
 {editor&&<form onSubmit={e=>{e.preventDefault();void guardar()}}><fieldset disabled={busy}><label>Título<input required minLength={3} maxLength={160} value={datos.titulo} onChange={e=>setDatos({...datos,titulo:e.target.value})}/></label><label>Detalle<textarea rows={5} maxLength={6000} value={datos.detalle} onChange={e=>setDatos({...datos,detalle:e.target.value})}/></label><label>Estado<select value={datos.estado} onChange={e=>setDatos({...datos,estado:e.target.value as Estado})}>{Object.entries(estados).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><div className="mantenimiento-actions"><button>{busy?'Guardando…':'Guardar'}</button><button type="button" onClick={()=>setEditor(null)}>Cancelar</button></div></fieldset></form>}
 <label className="mantenimiento-filter"><input type="checkbox" checked={resueltos} onChange={e=>setResueltos(e.target.checked)}/>Mostrar resueltos</label>
 {loading?<p role="status">Cargando pendientes…</p>:<div>{lista.filter(p=>resueltos||p.estado!=='resuelto').map(p=><article key={p.id}><div><span className="mantenimiento-status">{estados[p.estado]}</span><h3>{p.titulo}</h3><p>{p.detalle}</p>{p.historial.length>0&&<details><summary>Ver historial</summary><ol>{[...p.historial].reverse().map((h,i)=><li key={i}><strong>{estados[h.estado]} · {new Date(h.fecha).toLocaleString('es-CO',{timeZone:'America/Bogota'})}</strong><p>{h.titulo}</p><p>{h.detalle}</p><small>{h.por}</small></li>)}</ol></details>}</div><button disabled={busy} onClick={()=>{setEditor({id:p.id,revision:p.revision});setDatos({titulo:p.titulo,detalle:p.detalle,estado:p.estado})}}>Editar</button></article>)}{!lista.some(p=>resueltos||p.estado!=='resuelto')&&<p>No hay pendientes en esta vista.</p>}</div>}
 </section>
}
