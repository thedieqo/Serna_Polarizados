import {useEffect,useState} from 'react'
import api from '../services/api'
import {useAuth} from '../context/AuthContext'
import {sedes} from '../lib/sedes'
import {cop} from '../components/CobroResumen'
import './pagos.css'

type Empleado={id:string;nombre:string;perfil:string}
type Cuenta={banco:string;tipo:string;numero:string;titular:string;documento:string}
type Linea={concepto:string;fecha:string;cantidad:number;unitario_cop:number;total_cop:number}
type Pago={id:string;estado:string;total_cop:number;fecha_pago:string|null;referencia:string|null;detalle:{nombre:string;rol:string;cuenta:Cuenta;lineas:Linea[]}}
type Corte={id:string;sede:string;desde:string;hasta:string;estado:string;pagos:Pago[]}
const campo='block w-full mt-1 border rounded-lg px-3 py-2 text-sm'
const boton='rounded-lg border px-4 py-2 text-sm disabled:opacity-50'
const hoy=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date())
const nombreRol=(r:string)=>({administrador:'Administrador',auxiliar_administrativo:'Auxiliar administrativo',instalador:'Instalador',instalador_ppf:'Instalador PPF',call_center:'Call center'}[r]||r.replace(/_/g,' '))
const errorTexto=(e:unknown)=>typeof (e as {detail?:unknown})?.detail==='string'?(e as {detail:string}).detail:'No pudimos guardar. Revisa los datos e intenta nuevamente.'

function Configuracion({empleado}:{empleado:Empleado}){
 const [datos,setDatos]=useState<{cuenta:Cuenta|null;revision:number;tarifas:{desde:string;datos:Record<string,string|number>}[]}|null>(null),[error,setError]=useState(''),[mensaje,setMensaje]=useState(''),[busy,setBusy]=useState(false)
 async function cargar(){const r=await api.get(`/pagos/configuracion/${empleado.id}`);setDatos(r.data)}
 useEffect(()=>{setDatos(null);setError('');void cargar().catch(e=>setError(errorTexto(e)))},[empleado.id])
 async function guardar(e:React.FormEvent<HTMLFormElement>,tipo:'cuenta'|'tarifas'){
  e.preventDefault();setBusy(true);setError('');setMensaje('');const f=new FormData(e.currentTarget)
  const body=tipo==='cuenta'?{banco:f.get('banco'),tipo:f.get('tipo'),numero:f.get('numero'),titular:f.get('titular'),documento:f.get('documento'),revision:datos?.revision}:{desde:f.get('desde'),diario_cop:Number(f.get('diario_cop')),trabajo_cop:Number(f.get('trabajo_cop')),fijo_corte_cop:Number(f.get('fijo_corte_cop')),frecuencia_fijo:f.get('frecuencia_fijo'),comision_porcentaje:f.get('comision_porcentaje'),motivo:f.get('motivo')}
  try{await api.request({method:tipo==='cuenta'?'put':'post',url:`/pagos/configuracion/${empleado.id}/${tipo}`,data:body});await cargar();setMensaje('Información guardada.')}catch(e){setError(errorTexto(e))}finally{setBusy(false)}
 }
 if(!datos)return <p role="status">{error||'Cargando datos de pago…'}</p>
 return <div className="space-y-6 border-t border-slate-200 pt-5 mt-4">
  {error&&<p role="alert" className="text-red-800">{error}</p>}{mensaje&&<p role="status">{mensaje}</p>}
  <form key={datos.revision} onSubmit={e=>void guardar(e,'cuenta')} className="space-y-4"><h4 className="font-medium">Cuenta para recibir el pago</h4><div className="grid sm:grid-cols-2 gap-4">
   {(['titular','documento','banco','numero'] as const).map(k=><label className="text-sm" key={k}>{{titular:'Titular',documento:'Cédula del titular',banco:'Banco',numero:'Número de cuenta'}[k]}<input name={k} defaultValue={datos.cuenta?.[k]||(k==='titular'?empleado.nombre:'')} required maxLength={k==='numero'?30:k==='documento'?15:120} pattern={['documento','numero'].includes(k)?'[0-9]{5,30}':undefined} inputMode={['documento','numero'].includes(k)?'numeric':undefined} className={campo}/></label>)}
   <label className="text-sm">Tipo de cuenta<select name="tipo" defaultValue={datos.cuenta?.tipo||'ahorros'} className={campo}><option value="ahorros">Ahorros</option><option value="corriente">Corriente</option></select></label>
  </div><button disabled={busy} className={boton}>Guardar cuenta</button></form>
  <form onSubmit={e=>void guardar(e,'tarifas')} className="space-y-4 border-t border-slate-200 pt-5"><h4 className="font-medium">Tarifa desde una fecha</h4><p className="text-sm text-slate-500">Los conceptos se suman. Deja en cero los que no correspondan. El salario fijo corresponde a un mes o una quincena completa (1–15 o 16–fin), sin prorrateo automático.</p><div className="grid sm:grid-cols-2 gap-4">
   <label className="text-sm">Aplica desde<input type="date" name="desde" required defaultValue={hoy()} className={campo}/></label>
   {([['diario_cop','Por día o festivo'],['trabajo_cop','Por vidrio o lado confirmado'],['fijo_corte_cop','Salario fijo del periodo'],['comision_porcentaje','Comisión sobre ventas (%)']] as const).map(([k,label])=><label className="text-sm" key={k}>{label}<input name={k} type="number" min="0" step={k==='comision_porcentaje'?'0.01':'1'} max={k==='comision_porcentaje'?100:100000000} defaultValue="0" required className={campo}/></label>)}
   <label className="text-sm">Periodo del salario fijo<select name="frecuencia_fijo" className={campo}><option value="mensual">Mes completo</option><option value="quincenal">Quincena · 1–15 / 16–fin</option></select></label>
   <label className="text-sm">Motivo<input name="motivo" required minLength={3} maxLength={300} className={campo}/></label>
  </div><button disabled={busy} className={boton}>Guardar nueva tarifa</button></form>
  {datos.tarifas.length>0&&<details><summary className="cursor-pointer text-sm">Historial de tarifas</summary><ul className="text-sm space-y-2 mt-3">{datos.tarifas.map(t=><li key={t.desde}>{t.desde} · Día {cop(Number(t.datos.diario_cop))} · Trabajo {cop(Number(t.datos.trabajo_cop))} · Fijo {cop(Number(t.datos.fijo_corte_cop))} ({t.datos.frecuencia_fijo}) · Comisión {t.datos.comision_porcentaje}%</li>)}</ul></details>}
 </div>
}

export function AsistenciasPage(){
 const {rol}=useAuth(),gerente=rol==='gerencia'
 const [sede,setSede]=useState(sessionStorage.getItem('serna-sede')||'el-carmen'),[fecha,setFecha]=useState(hoy()),[personas,setPersonas]=useState<Empleado[]>([]),[registros,setRegistros]=useState<{empleado_id:string;tipo:string;revision:number}[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState(false),[cargando,setCargando]=useState(true),[revision,setRevision]=useState(0)
 useEffect(()=>{let vivo=true;setError('');setCargando(true);setPersonas([]);setRegistros([]);void Promise.all([api.get(`/pagos/empleados`,{params:{sede}}),api.get('/pagos/asistencias',{params:{sede,desde:fecha,hasta:fecha}})]).then(([p,a])=>{if(vivo){setPersonas(p.data);setRegistros(a.data)}}).catch(e=>{if(vivo)setError(errorTexto(e))}).finally(()=>{if(vivo)setCargando(false)});return()=>{vivo=false}},[sede,fecha,revision])
 async function guardar(id:string,tipo:string,version:number){setBusy(true);setError('');try{await api.put('/pagos/asistencias',{empleado_id:id,fecha,tipo,revision:version});setRevision(n=>n+1)}catch(e){setError(errorTexto(e))}finally{setBusy(false)}}
 return <section className="max-w-4xl mx-auto space-y-6"><h2 className="text-xl font-semibold">Asistencia</h2><p className="text-sm text-slate-500">Registra los días trabajados y festivos remunerados. Gerencia los revisará al aprobar el corte.</p><div className="flex flex-wrap gap-4">{gerente&&<label>Sede<select className={campo} value={sede} onChange={e=>setSede(e.target.value)}>{sedes.map(s=><option key={s.id} value={s.id}>{s.nombre}</option>)}</select></label>}<label>Fecha<input type="date" max={hoy()} value={fecha} onChange={e=>{if(e.target.value)setFecha(e.target.value)}} className={campo}/></label></div>
  {error&&<p role="alert" className="text-red-800">{error}</p>}{cargando?<p role="status">Cargando asistencia…</p>:personas.map(p=>{const r=registros.find(x=>x.empleado_id===p.id);return <div key={p.id} className="flex flex-wrap justify-between items-center gap-3 border-b border-slate-200 py-3"><div><p>{p.nombre}</p><p className="text-xs text-slate-500">{r?r.tipo==='asistencia'?'Asistencia registrada':r.tipo==='festivo'?'Festivo remunerado':'No asistió':'Sin registrar'}</p></div><div className="flex flex-wrap gap-2"><button className={boton} disabled={busy||r?.tipo==='asistencia'} onClick={()=>void guardar(p.id,'asistencia',r?.revision||0)}>Asistió</button><button className={boton} disabled={busy||r?.tipo==='festivo'} onClick={()=>void guardar(p.id,'festivo',r?.revision||0)}>Festivo remunerado</button><button className={boton} disabled={busy||r?.tipo==='ausencia'} onClick={()=>void guardar(p.id,'ausencia',r?.revision||0)}>No asistió</button></div></div>})}
 </section>
}

function RegistrarPago({pago,onDone}:{pago:Pago;onDone:()=>void}){
 const [error,setError]=useState(''),[busy,setBusy]=useState(false)
 async function enviar(e:React.FormEvent<HTMLFormElement>){e.preventDefault();setBusy(true);setError('');const f=new FormData(e.currentTarget),archivo=f.get('comprobante') as File
 try{if(!archivo.size||archivo.size>8*1024*1024)throw {detail:'Selecciona un comprobante de hasta 8 MB.'};const contenido=await new Promise<string>((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(',')[1]);r.onerror=reject;r.readAsDataURL(archivo)})
 await api.post(`/pagos/items/${pago.id}/pagar`,{fecha:f.get('fecha'),referencia:f.get('referencia'),comprobante:contenido});onDone()}catch(e){setError(errorTexto(e))}finally{setBusy(false)}}
 return <form onSubmit={e=>void enviar(e)} className="space-y-4 mt-5 border-t border-slate-200 pt-5"><p className="text-sm text-slate-500">Después de transferir {cop(pago.total_cop)} desde tu banco, registra el comprobante aquí.</p><div className="grid sm:grid-cols-2 gap-4"><label className="text-sm">Fecha del pago<input type="date" name="fecha" required max={hoy()} defaultValue={hoy()} className={campo}/></label><label className="text-sm">Referencia bancaria<input name="referencia" required minLength={3} maxLength={150} className={campo}/></label><label className="text-sm sm:col-span-2">Comprobante · PDF, JPG o PNG, hasta 8 MB<input name="comprobante" type="file" accept="application/pdf,image/jpeg,image/png" required className={campo}/></label></div>{error&&<p role="alert" className="text-red-800">{error}</p>}<button disabled={busy} className="bg-blue-700 rounded-lg px-4 py-2 text-sm disabled:opacity-50">{busy?'Guardando…':'Confirmar pago realizado'}</button></form>
}

function TarjetaPago({pago:p,corte:c,onDone,descargar}:{pago:Pago;corte:Corte;onDone:()=>void;descargar:(id:string)=>void}){
 const pagado=p.estado==='pagado'
 return <article className="payment-card">
  <header><div><h3>{p.detalle.nombre}</h3><p>{sedes.find(s=>s.id===c.sede)?.nombre||c.sede}</p></div><div className="payment-amount"><strong>{cop(p.total_cop)}</strong>{pagado&&<span>Pagado</span>}</div></header>
  <div className="payment-bank"><span>{p.detalle.cuenta.banco}</span><span>{p.detalle.cuenta.tipo==='ahorros'?'Ahorros':p.detalle.cuenta.tipo==='corriente'?'Corriente':p.detalle.cuenta.tipo}</span><strong>{p.detalle.cuenta.numero}</strong></div>
  <details className="payment-details"><summary>Ver datos y desglose</summary><dl><div><dt>Titular</dt><dd>{p.detalle.cuenta.titular}</dd></div><div><dt>Cédula</dt><dd>{p.detalle.cuenta.documento}</dd></div><div><dt>Cargo</dt><dd>{nombreRol(p.detalle.rol)}</dd></div><div><dt>Periodo</dt><dd>{c.desde} — {c.hasta}</dd></div></dl><ul>{p.detalle.lineas.map((l,i)=><li key={i}><span>{l.fecha} · {l.concepto}</span><strong>{cop(l.total_cop)}</strong></li>)}</ul></details>
  {pagado?<footer><span>{p.fecha_pago} · {p.referencia}</span><button onClick={()=>descargar(p.id)}>Ver comprobante</button></footer>:<details className="payment-register"><summary>Registrar pago</summary><RegistrarPago pago={p} onDone={onDone}/></details>}
 </article>
}

export default function PagosPage(){
 const {rol}=useAuth(),gerente=rol==='gerencia'
 const [cortes,setCortes]=useState<Corte[]|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[revision,setRevision]=useState(0),[offset,setOffset]=useState(0),[hayMas,setHayMas]=useState(false)
 const [sede,setSede]=useState('el-carmen'),[personas,setPersonas]=useState<Empleado[]>([]),[config,setConfig]=useState(''),[seleccion,setSeleccion]=useState<string[]>([]),[preparar,setPreparar]=useState(false),[aprobando,setAprobando]=useState('')
 useEffect(()=>{let vivo=true;setCortes(null);setError('');void api.get('/pagos/cortes',{params:{offset}}).then(r=>{if(vivo){setCortes(r.data.cortes);setHayMas(r.data.hay_mas)}}).catch(e=>{if(vivo)setError(errorTexto(e))});return()=>{vivo=false}},[revision,offset])
 useEffect(()=>{if(!gerente)return;let vivo=true;setPersonas([]);setSeleccion([]);setConfig('');void api.get('/pagos/empleados',{params:{sede}}).then(r=>{if(vivo)setPersonas(r.data)}).catch(e=>{if(vivo)setError(errorTexto(e))});return()=>{vivo=false}},[sede,gerente])
 async function accion(url:string,body?:unknown){setBusy(true);setError('');try{await api.post(url,body);setRevision(n=>n+1);setAprobando('');return true}catch(e){setError(errorTexto(e));return false}finally{setBusy(false)}}
 async function crear(e:React.FormEvent<HTMLFormElement>){e.preventDefault();const f=new FormData(e.currentTarget);if(await accion('/pagos/cortes',{sede,desde:f.get('desde'),hasta:f.get('hasta'),empleados:seleccion}))setPreparar(false)}
 async function descargar(id:string){try{const r=await api.get(`/pagos/items/${id}/comprobante`,{responseType:'blob'});const url=URL.createObjectURL(r.data);const a=document.createElement('a');a.href=url;a.download='comprobante.'+(r.data.type==='application/pdf'?'pdf':r.data.type==='image/png'?'png':'jpg');a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){setError(errorTexto(e))}}
 useEffect(()=>{const timer=window.setInterval(()=>{if(document.visibilityState==='visible'&&!busy&&!preparar&&!aprobando)void api.get('/pagos/cortes',{params:{offset}}).then(r=>{setCortes(r.data.cortes);setHayMas(r.data.hay_mas)}).catch(()=>{})},30000);return()=>window.clearInterval(timer)},[offset,busy,preparar,aprobando])
 const pendientes=(cortes||[]).flatMap(c=>c.estado==='aprobado'?c.pagos.filter(p=>p.estado==='pendiente'):[])
 const items=(cortes||[]).filter(c=>c.estado==='aprobado').flatMap(c=>c.pagos.map(p=>({c,p})))
 const porPagar=items.filter(({p})=>p.estado==='pendiente'),pagados=items.filter(({p})=>p.estado==='pagado')
 if(!gerente)return <section className="owner-payments">
  <header className="payments-heading"><h2>Pagos al equipo</h2><span>Aprobados por Gerencia</span></header>
  {error&&<p role="alert">{error}</p>}
  {!cortes&&!error&&<p role="status" className="payments-empty">Cargando pagos…</p>}
  {cortes&&<><section aria-label="Pagos pendientes"><header className="payments-section-heading"><h3>Por pagar</h3>{porPagar.length>0&&<strong>{cop(porPagar.reduce((n,{p})=>n+p.total_cop,0))}</strong>}</header>
   {porPagar.length?porPagar.map(({c,p})=><TarjetaPago key={p.id} pago={p} corte={c} onDone={()=>setRevision(n=>n+1)} descargar={id=>void descargar(id)}/>):<p className="payments-empty">No hay pagos pendientes{offset||hayMas?' en esta página':''}.</p>}
  </section><section aria-label="Pagos realizados" className="payments-completed"><header className="payments-section-heading"><h3>Pagados</h3><span>{pagados.length}</span></header>
   {pagados.length?pagados.map(({c,p})=><TarjetaPago key={p.id} pago={p} corte={c} onDone={()=>setRevision(n=>n+1)} descargar={id=>void descargar(id)}/>):<p className="payments-empty">Los pagos confirmados aparecerán aquí.</p>}
  </section></>}
  <footer className="payments-navigation">{(offset>0||hayMas)&&<button disabled={!offset} onClick={()=>setOffset(n=>Math.max(0,n-30))}>Anterior</button>}<button onClick={()=>setRevision(n=>n+1)}>Actualizar pagos</button>{(offset>0||hayMas)&&<button disabled={!hayMas} onClick={()=>setOffset(n=>n+30)}>Siguiente</button>}</footer>
 </section>
 return <div className="max-w-5xl mx-auto space-y-7"><div className="flex flex-wrap justify-between items-center gap-4"><div><h2 className="text-2xl font-semibold">Pagos al equipo</h2><p className="text-sm text-slate-500 mt-2">{gerente?'Revisa cada corte y autoriza los pagos al dueño.':'Cortes revisados y aprobados por Gerencia.'}</p></div>{gerente&&<button className={boton} onClick={()=>setPreparar(!preparar)}>{preparar?'Cerrar preparación':'Preparar pagos'}</button>}</div>
  {error&&<p role="alert" className="text-red-800">{error} <button className="underline" onClick={()=>setRevision(n=>n+1)}>Actualizar</button></p>}
  {gerente&&preparar&&<section className="border rounded-xl p-5 space-y-5"><label className="text-sm">Sede<select className={campo} value={sede} onChange={e=>setSede(e.target.value)}>{sedes.map(s=><option value={s.id} key={s.id}>{s.nombre}</option>)}</select></label>
   <details><summary className="cursor-pointer text-sm">Cuentas y tarifas del equipo</summary><label className="block text-sm mt-4">Empleado<select value={config} onChange={e=>setConfig(e.target.value)} className={campo}><option value="">Seleccionar empleado</option>{personas.map(p=><option key={p.id} value={p.id}>{p.nombre}</option>)}</select></label>{personas.find(p=>p.id===config)&&<Configuracion key={config} empleado={personas.find(p=>p.id===config)!}/>}</details>
   <form onSubmit={e=>void crear(e)} className="space-y-4 border-t border-slate-200 pt-5"><div className="grid sm:grid-cols-2 gap-4"><label className="text-sm">Desde<input name="desde" type="date" required max={hoy()} className={campo}/></label><label className="text-sm">Hasta<input name="hasta" type="date" required max={hoy()} className={campo}/></label></div><fieldset><legend className="text-sm mb-2">Personas incluidas en este corte</legend>{personas.map(p=><label key={p.id} className="flex items-center gap-3 text-sm py-2"><input type="checkbox" checked={seleccion.includes(p.id)} onChange={e=>setSeleccion(e.target.checked?[...seleccion,p.id]:seleccion.filter(id=>id!==p.id))}/>{p.nombre} <span className="text-slate-500">· {nombreRol(p.perfil)}</span></label>)}</fieldset><p className="text-xs text-slate-500">Incluye días registrados, trabajos confirmados y las tarifas vigentes. Revisa los días faltantes antes de preparar. Los salarios fijos corresponden a un corte completo.</p><button disabled={busy||!seleccion.length} className={boton}>Calcular y preparar borrador</button></form>
  </section>}
  {cortes&&pendientes.length>0&&<div className="border-b border-slate-200 pb-6"><p className="text-sm text-slate-500">Por pagar · {pendientes.length} {pendientes.length===1?'pago pendiente':'pagos pendientes'}{offset||hayMas?' en esta página':''}</p><p className="text-3xl font-semibold mt-2 tabular-nums">{cop(pendientes.reduce((n,p)=>n+p.total_cop,0))}</p></div>}
  {!cortes&&!error&&<p role="status">Cargando pagos…</p>}{cortes?.length===0&&<p className="text-sm text-slate-500 py-6">{gerente?'Todavía no hay cortes preparados.':'No hay cortes aprobados para pagar.'}</p>}
  {cortes?.map(c=><section key={c.id} className="space-y-3"><div className="flex flex-wrap justify-between gap-2"><div><h3 className="font-semibold">{sedes.find(s=>s.id===c.sede)?.nombre||c.sede}</h3><p className="text-xs text-slate-500 mt-1">{c.desde} — {c.hasta} · {c.estado==='borrador'?'Por revisar':'Aprobado por Gerencia'}</p></div><strong className="font-medium">{cop(c.pagos.reduce((n,p)=>n+p.total_cop,0))}</strong></div>
   {c.pagos.map(p=><details key={p.id} className="border border-slate-200 rounded-xl p-4"><summary className="cursor-pointer"><span className="inline-flex flex-wrap justify-between gap-3 w-[calc(100%-1.5rem)]"><span>{p.detalle.nombre}<span className="block text-xs text-slate-500 mt-1">{nombreRol(p.detalle.rol)} · {p.estado==='pagado'?'Pagado':'Pendiente'}</span></span><strong className="font-medium tabular-nums">{cop(p.total_cop)}</strong></span></summary><dl className="grid sm:grid-cols-2 gap-3 text-sm mt-5">{Object.entries({Titular:p.detalle.cuenta.titular,Cédula:p.detalle.cuenta.documento,Banco:p.detalle.cuenta.banco,'Tipo de cuenta':p.detalle.cuenta.tipo,'Número de cuenta':p.detalle.cuenta.numero}).map(([k,v])=><div key={k}><dt className="text-xs text-slate-500">{k}</dt><dd className="mt-1 break-all">{v}</dd></div>)}</dl>
    <details className="mt-5"><summary className="text-sm cursor-pointer">Por qué se paga este valor</summary><ul className="mt-3 text-sm space-y-2">{p.detalle.lineas.map((l,i)=><li key={i} className="flex justify-between gap-4"><span>{l.fecha} · {l.concepto}</span><span className="shrink-0">{cop(l.total_cop)}</span></li>)}</ul></details>
    {p.estado==='pagado'?<p className="text-sm mt-5">Pagado el {p.fecha_pago} · {p.referencia} <button className="underline ml-2" onClick={()=>void descargar(p.id)}>Ver comprobante</button></p>:!gerente&&<RegistrarPago pago={p} onDone={()=>setRevision(n=>n+1)}/>}
   </details>)}
   {gerente&&c.estado==='borrador'&&<div className="flex flex-wrap items-center gap-3 pt-2">{aprobando===c.id?<><p className="text-sm">¿Confirmas que revisaste días, trabajos, tarifas y cuentas de este corte?</p><button disabled={busy} className={boton} onClick={()=>void accion(`/pagos/cortes/${c.id}/aprobar`)}>Sí, autorizar al dueño</button><button className={boton} onClick={()=>setAprobando('')}>Volver</button></>:<><button disabled={busy} className={boton} onClick={()=>setAprobando(c.id)}>Dar visto bueno</button><button disabled={busy} className="text-sm text-slate-500 underline" onClick={()=>void accion(`/pagos/cortes/${c.id}/cancelar`)}>Cancelar borrador</button></>}</div>}
  </section>)}
  <div className="flex justify-between"><button className={boton} disabled={!offset} onClick={()=>setOffset(n=>Math.max(0,n-30))}>Anterior</button><button className="text-xs text-slate-500 underline" onClick={()=>setRevision(n=>n+1)}>Actualizar pagos</button><button className={boton} disabled={!hayMas} onClick={()=>setOffset(n=>n+30)}>Siguiente</button></div>
 </div>
}
