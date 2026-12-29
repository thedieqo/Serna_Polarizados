import { useEffect, useRef, useState } from 'react'
import api from '../services/api'
import './trabajo.css'
const tecnologias:Record<string,string>={high_definition_premium:'High Definition Premium',ultra_hd:'Ultra HD',color_stable:'Color Stable',ceramic_ir:'Ceramic IR'}
export function mensajeError(e:unknown):string {const d=(e as {detail?:unknown})?.detail;return typeof d==='string'?d:(d as {message?:string})?.message||'No se pudo completar la operación. Intenta nuevamente.'}
type Vidrio={ancho_cm?:number;largo_cm?:number;sku?:string;material_pendiente?:boolean;slot:string;vidrio:string;tipo:string;tecnologia_id:string;opacidad:string;material:string;valor_cop:number;opcional:boolean;realizado:boolean;pieza_id?:string;producto_solicitado?:string}
type Venta={garantia?:{remunerada:boolean};estado?:string;piezas?:{id:string;sku:string;caja:number;parte:number;ancho_mm:number;saldo_cm:number|null;estado:string}[];orden_servicio?:boolean;materiales?:{sku:string;tecnologia_id:string;opacidad:string;material:string}[];id:number;placa:string;fecha:string;vidrios:Vidrio[]}
type Resumen={asignado:boolean;mensaje?:string;nombre?:string;mes?:string;ganado_mes_cop:number;primera_quincena_cop:number;segunda_quincena_cop:number;trabajos:{vidrio:string;cortado_cm:number;valor_cop:number;instalacion_id:number;created_at:string}[]}
type Corte={pieza_id?:string;material_sku?:string;metros:string;tipo_parabrisas:string}
export default function TrabajoPage(){
 const [data,setData]=useState<Resumen|null>(null),[error,setError]=useState(''),[exito,setExito]=useState(''),[placa,setPlaca]=useState(''),[ventas,setVentas]=useState<Venta[]>([]),[seleccion,setSeleccion]=useState<number|null>(null),[cortes,setCortes]=useState<Record<string,Corte>>({}),[busy,setBusy]=useState(false),[buscado,setBuscado]=useState(false)
 const enviando=useRef(false)
 const [clave,setClave]=useState(()=>crypto.randomUUID())
 const cargar=()=>api.get('/mi-trabajo').then(r=>setData(r.data))
 useEffect(()=>{void cargar().catch(e=>setError(mensajeError(e)))},[])
 const venta=ventas.find(v=>v.id===seleccion)
 const elegidos=venta?.vidrios.filter(v=>cortes[v.slot])||[]
 const cambiar=(slot:string,c:Corte|null)=>{setCortes(prev=>{const next={...prev};if(c)next[slot]=c;else delete next[slot];return next});setClave(crypto.randomUUID());setExito('')}
 async function buscar(){setBusy(true);setError('');setExito('');setCortes({});setSeleccion(null);setVentas([]);try{const r=await api.get('/mi-trabajo/buscar',{params:{placa}});setVentas(r.data.instalaciones);if(r.data.instalaciones.length===1)setSeleccion(r.data.instalaciones[0].id);setBuscado(true)}catch(e){setError(mensajeError(e))}finally{setBusy(false)}}
 async function confirmar(){
  if(!venta||!elegidos.length||enviando.current)return
  enviando.current=true;setBusy(true);setError('');setExito('')
  try{
   await api.post('/mi-trabajo/confirmar',{id:clave,instalacion_id:venta.id,vidrios:elegidos.map(v=>({slot:v.slot,...(cortes[v.slot].pieza_id?{pieza_id:cortes[v.slot].pieza_id}:{}),metros:cortes[v.slot].metros,tipo_parabrisas:cortes[v.slot].tipo_parabrisas,...(v.material_pendiente?{material_sku:cortes[v.slot].material_sku}:{})}))})
   setExito('Tu trabajo quedó registrado.');setCortes({});setClave(crypto.randomUUID())
   try{
    await cargar()
    const r=await api.get('/mi-trabajo/buscar',{params:{placa:venta.placa}})
    setVentas(r.data.instalaciones)
   }catch{setExito('Tu trabajo quedó registrado. Vuelve a buscar la placa para actualizar la orden.')}
  }catch(e){setError(mensajeError(e))}
  finally{enviando.current=false;setBusy(false)}
 }

 return <div className="trabajo space-y-6">
  <header className="trabajo-hero"><h2>Órdenes de servicio</h2>{data?.nombre&&<p>{data.nombre}</p>}</header>
  {error&&<p role="alert" className="text-red-700">{error}</p>}{exito&&<p role="status" className="trabajo-success">{exito}</p>}
  {!data&&!error&&<p>Cargando tu espacio…</p>}
  {data&&!data.asignado&&<section className="trabajo-card"><h3>Tu acceso está pendiente de asignación</h3><p>{data.mensaje}</p></section>}
  {data?.asignado&&<>

   <section className="trabajo-card"><h3>Buscar vehículo</h3><form onSubmit={e=>{e.preventDefault();void buscar()}} className="trabajo-search"><label>Placa<input required minLength={3} maxLength={20} value={placa} onChange={e=>setPlaca(e.target.value.toUpperCase())} placeholder="ABC123" disabled={busy}/></label><button disabled={busy} className="trabajo-primary">Buscar instalación</button></form>
    {buscado&&!ventas.length&&<p>No hay una orden disponible para esta placa en la sede.</p>}
    <div className="trabajo-options">{ventas.map(v=><button disabled={busy} aria-pressed={seleccion===v.id} key={v.id} onClick={()=>{setSeleccion(v.id);setCortes({});setClave(crypto.randomUUID())}}>SP{v.id} · {v.placa}<small>{new Date(v.fecha).toLocaleDateString('es-CO')} · {v.orden_servicio?'Orden de servicio por completar':`${v.vidrios.filter(g=>!g.opcional&&!g.realizado).length} vidrios pendientes`}</small></button>)}</div>
   </section>
   {venta&&<form onSubmit={e=>{e.preventDefault();void confirmar()}} className="trabajo-card"><div className="trabajo-order-heading"><div><small>Orden SP{venta.id}</small><h3>{venta.placa}</h3></div><span className="trabajo-badge">{venta.estado==='finalizado'?'Finalizada':'En proceso'}</span></div>{venta.garantia&&<p>Orden de garantía</p>}<h4>Partes que terminaste</h4><p>Marca tu trabajo e indica los metros cortados, incluidas las repeticiones.</p>{venta.orden_servicio&&<p className="trabajo-notice">Administración debe definir las partes de esta orden para poder cerrarla.</p>}<fieldset disabled={busy} className="trabajo-glasses">{venta.vidrios.map(v=>{ const piezaAsignada=(venta.piezas||[]).find(p=>p.id===v.pieza_id); return <section key={v.slot} className={'trabajo-glass '+(cortes[v.slot]?'selected':'')}><label className="trabajo-check"><input type="checkbox" disabled={v.realizado} checked={Boolean(cortes[v.slot])} onChange={e=>cambiar(v.slot,e.target.checked?{metros:v.largo_cm?String(v.largo_cm/100):'',tipo_parabrisas:'normal',pieza_id:v.pieza_id,material_sku:v.sku}:null)}/><strong>{v.vidrio}</strong>{v.largo_cm && <small>{v.ancho_cm} × {v.largo_cm} cm</small>}<span>{v.realizado?'Completado':v.opcional?'Opcional':''}</span></label>{!v.material_pendiente&&<p>{tecnologias[v.tecnologia_id]||v.tecnologia_id} · {v.opacidad}% · {v.material==='polarizado'?'Polarizado':'Película de seguridad'}</p>}{piezaAsignada&&<p>Pieza asignada: Caja {piezaAsignada.caja} · Parte {piezaAsignada.parte} · {piezaAsignada.ancho_mm/1000} m{piezaAsignada.saldo_cm===null?' · saldo desconocido':''}</p>}{cortes[v.slot]&&<div className="trabajo-cut">{v.material_pendiente&&<label>Material y opacidad utilizados<select required value={cortes[v.slot].material_sku||''} onChange={e=>cambiar(v.slot,{...cortes[v.slot],material_sku:e.target.value,pieza_id:undefined})}><option value="">Selecciona el material del inventario</option>{venta.materiales?.map(m=><option key={m.sku} value={m.sku}>{tecnologias[m.tecnologia_id]||m.tecnologia_id} · {m.opacidad}% · {m.material==='polarizado'?'Polarizado':'Película'}</option>)}</select></label>}{!piezaAsignada && venta.piezas?.some(p=>p.sku===(cortes[v.slot].material_sku||v.sku||`${v.tecnologia_id}:${v.opacidad}:${v.material}`))&&<label>Rollo o parte utilizada<select required value={cortes[v.slot].pieza_id||''} onChange={e=>cambiar(v.slot,{...cortes[v.slot],pieza_id:e.target.value})}><option value="">Selecciona la pieza</option>{venta.piezas.filter(p=>p.estado==='exhibido'&&p.sku===(cortes[v.slot].material_sku||v.sku||`${v.tecnologia_id}:${v.opacidad}:${v.material}`)).map(p=><option key={p.id} value={p.id}>Caja {p.caja} · Parte {p.parte} · {p.ancho_mm/1000} m de ancho · {p.saldo_cm===null?'Saldo desconocido':p.saldo_cm/100+' m disponibles'}</option>)}</select></label>}<label>Metros cortados<input inputMode="decimal" type="number" min="0.01" max="200" step="0.01" required value={cortes[v.slot].metros} onChange={e=>cambiar(v.slot,{...cortes[v.slot],metros:e.target.value})} placeholder="Ej. 1,50"/></label>{v.tipo==='parabrisas'&&<label>Tipo de vehículo<select value={cortes[v.slot].tipo_parabrisas} onChange={e=>cambiar(v.slot,{...cortes[v.slot],tipo_parabrisas:e.target.value})}><option value="normal">Automóvil</option><option value="camion">Camión</option><option value="buseta">Buseta</option></select></label>}</div>}</section>})}</fieldset><div className="trabajo-confirm"><p>{elegidos.length} vidrios seleccionados</p><button className="trabajo-primary" disabled={busy||!elegidos.length}>{busy?'Procesando…':'Confirmar mi trabajo'}</button></div></form>}
   <details className="trabajo-card trabajo-history"><summary>Mis trabajos realizados</summary>{data.trabajos.map((t,i)=><p key={i}>SP{t.instalacion_id} · {t.vidrio} · {t.cortado_cm/100} m</p>)}{!data.trabajos.length&&<p>Sin trabajos registrados este mes.</p>}</details>
  </>}
 </div>
}
