import {useEffect, useState} from 'react'
import api from '../services/api'
import {cop, mediosPago} from '../components/CobroResumen'

type Sede = {id:string;nombre:string;vendido_cop:number;recibido_cop:number;medios:Record<string,number>;incompletos:number}
export default function PropietarioPage(){
 const hoy=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota',year:'numeric',month:'2-digit'}).format(new Date())
 const [mes,setMes]=useState(hoy),[sede,setSede]=useState(''),[datos,setDatos]=useState<Sede[]|null>(null),[error,setError]=useState(''),[revision,setRevision]=useState(0)
 useEffect(()=>{let activo=true;setDatos(null);setError('');const [anio,numero]=mes.split('-').map(Number)
 void api.get<{sedes:Sede[]}>('/finanzas/resumen',{params:{anio,mes:numero}}).then(r=>{if(activo)setDatos(r.data.sedes)}).catch(()=>{if(activo)setError('No pudimos cargar el resumen. Vuelve a intentarlo.')});return()=>{activo=false}
 },[mes,revision])
 const seleccion=(datos||[]).filter(s=>!sede||s.id===sede)
 const vendido=seleccion.reduce((n,s)=>n+s.vendido_cop,0),recibido=seleccion.reduce((n,s)=>n+s.recibido_cop,0)
 const medios:Record<string,number>={};seleccion.forEach(s=>Object.entries(s.medios).forEach(([m,n])=>{medios[m]=(medios[m]||0)+n}))
 return <div className="max-w-5xl mx-auto space-y-10">
  <div className="flex flex-wrap items-end justify-between gap-4"><div><h2 className="text-2xl font-semibold">Resumen del mes</h2><p className="text-xs text-slate-500 mt-2">Ventas y pagos según la fecha de instalación.</p></div><div className="flex flex-wrap gap-3">
   <label className="text-xs text-slate-500">Mes<input aria-label="Mes del resumen" type="month" min="2000-01" max="2100-12" value={mes} onChange={e=>{if(e.target.value)setMes(e.target.value)}} className="block mt-1 rounded-lg border px-3 py-2 text-sm"/></label>
   <label className="text-xs text-slate-500">Sede<select value={sede} onChange={e=>setSede(e.target.value)} className="block mt-1 rounded-lg border px-3 py-2 text-sm"><option value="">Todas las sedes</option>{datos?.map(s=><option key={s.id} value={s.id}>{s.nombre}</option>)}</select></label>
  </div></div>
  {error?<p role="alert">{error} <button className="underline" onClick={()=>setRevision(n=>n+1)}>Reintentar</button></p>:!datos?<p role="status">Cargando resumen…</p>:<>
   <section className="border-b border-slate-200 pb-8"><p className="text-sm text-slate-500">Recibido en el mes</p><p className="text-4xl sm:text-5xl font-semibold tracking-tight mt-3 tabular-nums">{cop(recibido)}</p><p className="text-sm text-slate-500 mt-4">Total vendido <span className="text-slate-900 font-medium ml-2">{cop(vendido)}</span></p></section>
   {seleccion.some(s=>s.incompletos>0)&&<p role="status" className="text-sm text-amber-800">Hay registros incompletos. Los importes disponibles pueden ser parciales.</p>}
   <div className="grid md:grid-cols-2 gap-10">
    <section><h3 className="font-semibold mb-4">Medios de pago</h3><dl>{Object.entries(medios).map(([m,n])=><div key={m} className="flex justify-between gap-3 py-3 border-b border-slate-200 text-sm"><dt className="text-slate-500">{mediosPago[m]||m}</dt><dd className="font-medium tabular-nums">{cop(n)}</dd></div>)}</dl>{!Object.keys(medios).length&&<p className="text-sm text-slate-500">Sin pagos registrados en este mes.</p>}</section>
    <section><h3 className="font-semibold mb-4">Por sede</h3><div className="grid grid-cols-[minmax(0,1fr)_auto_auto] gap-x-3 sm:gap-x-5 text-xs sm:text-sm"><span/><span className="text-xs text-slate-500 pb-2">Vendido</span><span className="text-xs text-slate-500 pb-2">Recibido</span>{seleccion.map(s=><div key={s.id} className="contents"><button onClick={()=>setSede(s.id)} className="text-left py-3 border-b border-slate-200 text-slate-500">{s.nombre}</button><span className="py-3 border-b border-slate-200 tabular-nums text-right">{cop(s.vendido_cop)}</span><strong className="py-3 border-b border-slate-200 tabular-nums text-right font-medium">{cop(s.recibido_cop)}</strong></div>)}</div></section>
   </div><button className="text-xs text-slate-500 underline" onClick={()=>setRevision(n=>n+1)}>Actualizar resumen</button>
  </>}
 </div>
}
