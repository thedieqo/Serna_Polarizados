import {useEffect, useRef, useState} from 'react'
import api from '../services/api'
import {cop, mediosPago} from '../components/CobroResumen'
import './propietario.css'

type Sede = {id:string;nombre:string;vendido_cop:number;recibido_cop:number;medios:Record<string,number>;incompletos:number}
function DetalleSede({sede,cerrar}:{sede:Sede;cerrar:()=>void}){
 const dialogo=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const d=dialogo.current;if(d&&!d.open)d.showModal();return()=>{if(d?.open)d.close()}},[])
 return <dialog ref={dialogo} className="owner-bubble" aria-labelledby="owner-bubble-title" onCancel={e=>{e.preventDefault();cerrar()}} onClick={e=>{if(e.target===e.currentTarget)cerrar()}}><div className="owner-bubble-content"><header><h3 id="owner-bubble-title">{sede.nombre}</h3><button autoFocus aria-label="Cerrar detalle de sede" onClick={cerrar}>×</button></header><p className="owner-bubble-label">Recibido en el mes</p><p className="owner-bubble-total">{cop(sede.recibido_cop)}</p><dl>{Object.entries(sede.medios).filter(([,n])=>n!==0).map(([m,n])=><div key={m}><dt>{mediosPago[m]||m}</dt><dd>{cop(n)}</dd></div>)}</dl>{!Object.values(sede.medios).some(n=>n!==0)&&<p className="owner-bubble-empty">Sin pagos registrados en este mes.</p>}<div className="owner-bubble-sales"><span>Vendido</span><strong>{cop(sede.vendido_cop)}</strong></div>{sede.incompletos>0&&<p className="owner-warning">Hay registros incompletos. Los importes pueden ser parciales.</p>}</div></dialog>
}
export default function PropietarioPage(){
 const hoy=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota',year:'numeric',month:'2-digit'}).format(new Date())
 const [mes,setMes]=useState(hoy),[sede,setSede]=useState(''),[datos,setDatos]=useState<Sede[]|null>(null),[error,setError]=useState(''),[revision,setRevision]=useState(0)
 useEffect(()=>{let activo=true;setDatos(null);setError('');const [anio,numero]=mes.split('-').map(Number)
 void api.get<{sedes:Sede[]}>('/finanzas/resumen',{params:{anio,mes:numero}}).then(r=>{if(activo)setDatos(r.data.sedes)}).catch(()=>{if(activo)setError('No pudimos cargar el resumen. Vuelve a intentarlo.')});return()=>{activo=false}
 },[mes,revision])
 const [detalle,setDetalle]=useState<Sede|null>(null)
 useEffect(()=>{setDetalle(null)},[mes,sede,revision])
 const seleccion=(datos||[]).filter(s=>!sede||s.id===sede)
 const recibido=seleccion.reduce((n,s)=>n+s.recibido_cop,0)
 const medios:Record<string,number>={};seleccion.forEach(s=>Object.entries(s.medios).forEach(([m,n])=>{medios[m]=(medios[m]||0)+n}))
 const mitad=Math.ceil(seleccion.length/2)
 const columnas=[seleccion.slice(0,mitad),seleccion.slice(mitad)].filter(c=>c.length>0)
 function cambiarMes(delta:number){const [y,m]=mes.split('-').map(Number);const fecha=new Date(Date.UTC(y,m-1+delta,1));const nuevo=fecha.toISOString().slice(0,7);if(nuevo>='2000-01'&&nuevo<='2100-12')setMes(nuevo)}
 function fila(s:Sede){return <button className="owner-branch-button" key={s.id} onClick={()=>setDetalle(s)} aria-haspopup="dialog" aria-label={`${s.nombre}, recibido ${cop(s.recibido_cop)}. Ver medios de pago`}><span>{s.nombre}</span><strong>{cop(s.recibido_cop)}</strong><span className="owner-chevron" aria-hidden="true">›</span></button>}
 return <div className="owner-summary">
  <div className="owner-toolbar"><div className="owner-month"><button aria-label="Mes anterior" disabled={mes==='2000-01'} onClick={()=>cambiarMes(-1)}>‹</button><input aria-label="Mes del resumen" type="month" min="2000-01" max="2100-12" value={mes} onChange={e=>{if(/^\d{4}-\d{2}$/.test(e.target.value)&&e.target.value>='2000-01'&&e.target.value<='2100-12')setMes(e.target.value)}}/><button aria-label="Mes siguiente" disabled={mes==='2100-12'} onClick={()=>cambiarMes(1)}>›</button></div><select aria-label="Sede" value={sede} onChange={e=>setSede(e.target.value)}><option value="">Todas las sedes</option>{datos?.map(s=><option key={s.id} value={s.id}>{s.nombre}</option>)}</select></div>
  {error?<div className="owner-feedback" role="alert">{error} <button onClick={()=>setRevision(n=>n+1)}>Reintentar</button></div>:!datos?<div className="owner-feedback" role="status">Cargando resumen…</div>:<>
   <section className="owner-total" aria-label="Total recibido"><h2>Recibido en el mes</h2><p>{cop(recibido)}</p></section>
   {seleccion.some(s=>s.incompletos>0)&&<p role="status" className="owner-warning">Hay registros incompletos. Los importes pueden ser parciales.</p>}
   <section className="owner-methods" aria-label="Recibido por medio de pago"><dl>{Object.entries(medios).filter(([,n])=>n!==0).map(([m,n])=><div key={m}><dt>{mediosPago[m]||m}</dt><dd>{cop(n)}</dd></div>)}</dl>{!Object.values(medios).some(n=>n!==0)&&<p>Sin pagos registrados.</p>}</section>
   <section className="owner-branches"><header><h3>Por sede</h3><span>Recibido en el mes</span></header><div className="owner-branch-columns">{columnas.map((col,i)=><div key={i}>{col.map(fila)}</div>)}</div>{!seleccion.length&&<p>No hay sedes para mostrar.</p>}</section>
   {detalle&&<DetalleSede sede={detalle} cerrar={()=>setDetalle(null)}/>}
   <footer className="owner-refresh"><button onClick={()=>setRevision(n=>n+1)}>Actualizar</button></footer>
  </>}
 </div>
}
