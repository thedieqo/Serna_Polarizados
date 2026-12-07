import {useEffect, useState} from 'react'
import api from '../services/api'
import {cop, mediosPago} from '../components/CobroResumen'
import './propietario.css'

type Sede = {id:string;nombre:string;vendido_cop:number;recibido_cop:number;medios:Record<string,number>;incompletos:number}
export default function PropietarioPage(){
 const hoy=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota',year:'numeric',month:'2-digit'}).format(new Date())
 const [mes,setMes]=useState(hoy),[sede,setSede]=useState(''),[datos,setDatos]=useState<Sede[]|null>(null),[error,setError]=useState(''),[revision,setRevision]=useState(0)
 useEffect(()=>{let activo=true;setDatos(null);setError('');const [anio,numero]=mes.split('-').map(Number)
 void api.get<{sedes:Sede[]}>('/finanzas/resumen',{params:{anio,mes:numero}}).then(r=>{if(activo)setDatos(r.data.sedes)}).catch(()=>{if(activo)setError('No pudimos cargar el resumen. Vuelve a intentarlo.')});return()=>{activo=false}
 },[mes,revision])
 const seleccion=(datos||[]).filter(s=>!sede||s.id===sede)
 const recibido=seleccion.reduce((n,s)=>n+s.recibido_cop,0)
 const medios:Record<string,number>={};seleccion.forEach(s=>Object.entries(s.medios).forEach(([m,n])=>{medios[m]=(medios[m]||0)+n}))
 const movimientos=seleccion.filter(s=>s.recibido_cop!==0||s.vendido_cop!==0||s.incompletos>0).sort((a,b)=>b.recibido_cop-a.recibido_cop)
 const sinMovimiento=seleccion.filter(s=>s.recibido_cop===0&&s.vendido_cop===0&&!s.incompletos)
 function cambiarMes(delta:number){const [y,m]=mes.split('-').map(Number);const fecha=new Date(Date.UTC(y,m-1+delta,1));const nuevo=fecha.toISOString().slice(0,7);if(nuevo>='2000-01'&&nuevo<='2100-12')setMes(nuevo)}
 function fila(s:Sede){return <details className="owner-branch" key={s.id}><summary><span>{s.nombre}</span><strong>{cop(s.recibido_cop)}</strong><span className="owner-chevron" aria-hidden="true">⌄</span></summary><div className="owner-branch-detail"><dl><div><dt>Vendido</dt><dd>{cop(s.vendido_cop)}</dd></div>{Object.entries(s.medios).filter(([,n])=>n!==0).map(([m,n])=><div key={m}><dt>{mediosPago[m]||m}</dt><dd>{cop(n)}</dd></div>)}</dl>{s.incompletos>0&&<p>Hay registros incompletos en esta sede.</p>}</div></details>}
 return <div className="owner-summary">
  <div className="owner-toolbar"><div className="owner-month"><button aria-label="Mes anterior" disabled={mes==='2000-01'} onClick={()=>cambiarMes(-1)}>‹</button><input aria-label="Mes del resumen" type="month" min="2000-01" max="2100-12" value={mes} onChange={e=>{if(/^\d{4}-\d{2}$/.test(e.target.value)&&e.target.value>='2000-01'&&e.target.value<='2100-12')setMes(e.target.value)}}/><button aria-label="Mes siguiente" disabled={mes==='2100-12'} onClick={()=>cambiarMes(1)}>›</button></div><select aria-label="Sede" value={sede} onChange={e=>setSede(e.target.value)}><option value="">Todas las sedes</option>{datos?.map(s=><option key={s.id} value={s.id}>{s.nombre}</option>)}</select></div>
  {error?<div className="owner-feedback" role="alert">{error} <button onClick={()=>setRevision(n=>n+1)}>Reintentar</button></div>:!datos?<div className="owner-feedback" role="status">Cargando resumen…</div>:<>
   <section className="owner-total" aria-label="Total recibido"><h2>Recibido en el mes</h2><p>{cop(recibido)}</p></section>
   {seleccion.some(s=>s.incompletos>0)&&<p role="status" className="owner-warning">Hay registros incompletos. Los importes pueden ser parciales.</p>}
   <section className="owner-methods" aria-label="Recibido por medio de pago"><dl>{Object.entries(medios).filter(([,n])=>n!==0).map(([m,n])=><div key={m}><dt>{mediosPago[m]||m}</dt><dd>{cop(n)}</dd></div>)}</dl>{!Object.values(medios).some(n=>n!==0)&&<p>Sin pagos registrados.</p>}</section>
   <section className="owner-branches"><header><h3>Por sede</h3><span>Recibido</span></header>{movimientos.map(fila)}{sinMovimiento.length>0&&<details className="owner-inactive"><summary>{sinMovimiento.length===1?'1 sede sin movimiento':`${sinMovimiento.length} sedes sin movimiento`}</summary><div>{sinMovimiento.map(fila)}</div></details>}{!seleccion.length&&<p>No hay sedes para mostrar.</p>}</section>
   <footer className="owner-refresh"><button onClick={()=>setRevision(n=>n+1)}>Actualizar</button></footer>
  </>}
 </div>
}
