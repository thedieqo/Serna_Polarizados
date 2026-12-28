import SelectorTema from '../components/Tema'
import {useState,useEffect,type FormEvent} from 'react'
import api from '../services/api'
import {supabase} from '../lib/supabase'
import {sedes} from '../lib/sedes'
import './operacion.css'

const hoy=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Bogota'}).format(new Date())
const datos=(e:FormEvent<HTMLFormElement>)=>{e.preventDefault();return new FormData(e.currentTarget)}
const cop=(v:number)=>'$ '+v.toLocaleString('es-CO')
const error=(e:any)=>typeof e?.detail==='string'?e.detail:e?.detail?.message||'Revisa los datos e intenta de nuevo.'
function usePanel(url:string){
 const [estado,set]=useState<{url:string,data:any}>(),[mensaje,msg]=useState(''),[revision,refrescar]=useState(0),[busy,b]=useState(false)
 useEffect(()=>{let vivo=true;api.get(url).then(r=>vivo&&set({url,data:r.data})).catch(e=>vivo&&msg(error(e)));return()=>{vivo=false}},[url,revision])
 async function enviar(path:string,body?:unknown,put=false){
  if(busy)return
  b(true);msg('')
  try{await api.request({url:path,method:put?'put':'post',data:body});msg(path.includes('/factura/')?'Solicitud guardada. Pendiente de Siigo.':'Registro guardado.');refrescar(x=>x+1)}
  catch(e){msg(error(e))}finally{b(false)}
 }
 return {data:estado?.url===url?estado.data:null,enviar,busy,aviso:mensaje&&<p role="status">{mensaje}</p>}
}

export function PersonalQR(){
 const sede=sessionStorage.getItem('qr-personal')||''
 const [listo,set]=useState(false),[fallo,msg]=useState('')
 useEffect(()=>{supabase?.auth.getSession().then(({data})=>{
   if(data.session && location.pathname==='/' && sede){
     history.replaceState(null,'','/asistencia?sede='+encodeURIComponent(sede))
   }
   set(!!data.session)
 })},[])
 async function entrar(){
  if(!supabase)return msg('Acceso no configurado')
  const {error}=await supabase.auth.signInWithOAuth({provider:'google',options:{redirectTo:location.origin+'/',queryParams:{prompt:'select_account'}}})
  if(error)msg('No se pudo abrir Google.')
 }
 return <main className="bp-ops"><div className="bp-tema-asistencia"><SelectorTema/></div><h2>Asistencia · {sedes.find(s=>s.id===sede)?.nombre}</h2>
 {listo?<><Marcacion sede={sede}/><button onClick={async()=>{await supabase?.auth.signOut({scope:'local'});set(false)}}>Cambiar cuenta</button></>:<button onClick={entrar}>Ingresar con Google</button>}
 <p role="alert">{fallo}</p><a href="/" onClick={()=>sessionStorage.removeItem('qr-personal')}>Volver al portal</a></main>
}
function Marcacion({sede}:{sede:string}){
 const ruta='/personal-qr/'+sede
 const {data:d,enviar,busy,aviso}=usePanel(ruta)
 return <>{aviso}{d&&<><h3>{d.nombre}</h3><p>{hoy()} · Llegada prevista {d.hora}</p>
 <p>Entrada {d.entrada?.hora||'—'} · Salida {d.salida?.hora||'—'}</p>
 {!d.salida&&<button disabled={busy} onClick={()=>enviar(ruta+'/marca/'+(d.entrada?'salida':'entrada'))}>{d.entrada?'Registrar salida':'Registrar entrada'}</button>}
 {['administrador','instalador','instalador_ppf'].includes(d.perfil)&&<details><summary>Cuenta de cobro</summary>
 <form onSubmit={e=>{const f=datos(e);void enviar(ruta+'/cuenta',{...Object.fromEntries(f),monto:Number(f.get('monto'))})}}>
 <p>{d.perfil==='administrador'?'Solo comisión':'Instalaciones · Sin básico'}</p>
 <label>Desde<input type="date" name="inicio" max={hoy()} required/></label><label>Hasta<input type="date" name="fin" max={hoy()} required/></label>
 <label>Detalle<input name="concepto" required minLength={4} maxLength={240}/></label><label>Valor en COP<input type="number" name="monto" min={1} required/></label>
 <button disabled={busy}>Enviar a Dirección General</button></form></details>}</>}</>
}

export function EquipoSede({admin=false}:{admin?:boolean}){
 const [dia,fecha]=useState(hoy)
 const {data:d,enviar,busy,aviso}=usePanel('/operacion/equipo?dia='+dia)
 return <section className="bp-ops"><h2>Equipo y horarios</h2>{aviso}{d&&<>
 {admin&&<details><summary>Horario de llegada y capacidad de agenda</summary>
 <form key={JSON.stringify(d.config)} onSubmit={e=>{const f=datos(e);void enviar('/operacion/config',{...Object.fromEntries(f)},true)}}>
 <label>Entrada<input name="llegada" type="time" required defaultValue={d.config.llegada}/></label>
 {Object.entries({cupos:'Carros en simultáneo',intervalo:'Entre llegadas (min)',duracion:'Duración (min)'}).map(([k,v])=><label key={k}>{v}<input type="number" name={k} defaultValue={d.config[k]} min={1} max={k==='cupos'?100:1440} required/></label>)}
 <button disabled={busy}>Guardar horario</button></form></details>}
 <label>Asistencia<input type="date" value={dia} onChange={e=>fecha(e.target.value)}/></label>
 {d.equipo.map((p:any)=><details key={p.id}><summary>{p.nombre} · {p.entrada?.hora||'Sin entrada'} {p.entrada?.tarde?'· Tarde':''} {p.salida?'· Salida '+p.salida.hora:''}</summary>
 <p>Hora prevista {p.entrada?.prevista||p.hora}</p>
 {admin&&<form key={JSON.stringify(p.permiso)} onSubmit={e=>{const f=datos(e);void enviar('/operacion/permiso',{...Object.fromEntries(f),empleado:p.id,dias:f.getAll('dias').map(Number)},true)}}>
 <label>Permiso desde<input name="inicio" type="date" defaultValue={p.permiso?.inicio||dia} required/></label><label>Hasta<input name="fin" type="date" defaultValue={p.permiso?.fin||dia} required/></label>
 <label>Entrada autorizada<input type="time" name="hora" required defaultValue={p.permiso?.hora||p.hora}/></label>
 <div>{['Lu','Ma','Mi','Ju','Vi','Sá','Do'].map((n,i)=><label key={n}><input type="checkbox" name="dias" value={i} defaultChecked={p.permiso?.dias.includes(i)??true}/>{n}</label>)}</div><button disabled={busy}>Guardar permiso</button></form>}</details>)}
 {!admin&&<><h3>Cuentas de cobro</h3>{d.cuentas.length===0?'Sin solicitudes':d.cuentas.map((c:any,i:number)=><details key={i}><summary>{c.nombre} · {cop(c.monto)}</summary>{c.tipo} · {c.inicio} — {c.fin}<p>{c.concepto}</p></details>)}</>}</>}</section>
}

export function Informe({owner=false}:{owner?:boolean}){
 const [desde,a]=useState(hoy().slice(0,8)+'01'),[hasta,z]=useState(hoy)
 const url='/operacion/informe?desde='+desde+'&hasta='+hasta
 const {data:d,enviar,busy,aviso}=usePanel(url)
 const [fallo,msg]=useState('')
 async function descargar(){
  try{const r=await api.get(url+'&excel=true',{responseType:'blob'});const link=document.createElement('a');link.href=URL.createObjectURL(r.data);link.download='Ventas-'+desde+'-'+hasta+'.xlsx';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000)}
  catch{msg('No se pudo descargar el informe.')}
 }
 return <section className="bp-ops"><h2>Ventas por sede</h2><div className="bp-line"><label>Desde<input type="date" value={desde} onChange={e=>a(e.target.value)}/></label><label>Hasta<input type="date" value={hasta} onChange={e=>z(e.target.value)}/></label><button disabled={!d} onClick={descargar}>Descargar Excel</button></div>
 {aviso}{fallo}{d&&<>
 <details><summary>Rendimiento mensual · Ventas cerradas</summary>{d.grupos.map((g:any,i:number)=><p key={i}>{g.mes} · {g.vendedor} · {g.tipo} · {g.cantidad} ventas · {cop(g.total)} · Promedio {cop(g.promedio)}</p>)}</details>
 {owner&&<details><summary>Agenda · {d.agenda.length} citas</summary>{d.agenda.map((c:any,i:number)=><p key={i}>{c.fecha} · {c.placa} · {c.estado}</p>)}</details>}
 {d.ventas.length===0&&<p>Sin ventas en el período</p>}
 {d.ventas.map((v:any)=><details key={v.id}><summary>{v.placa} · {v.fecha} · {cop(v.total)} · {v.estado}</summary><p>{v.tipo} · {v.vendedor} · Recibido {cop(v.pagado)}</p><p>{v.medios}</p>
 {v.facturacion==='Pendiente de Siigo'?<p>{v.facturacion}</p>:!owner&&v.estado==='Cerrada'&&<button disabled={busy} onClick={()=>enviar('/operacion/factura/'+v.id)}>Enviar a facturación</button>}</details>)}</>}</section>
}

export function Envios({admin,nombre,actualizar}:{admin:boolean,nombre:(sku:string)=>string,actualizar:()=>void}){
 const {data,aviso}=usePanel('/operacion/envios')
 const [alerta,msg]=useState(''),[busy,b]=useState(false)
 async function confirmar(id:string){
  b(true)
  try{await api.post('/operacion/envios/'+id);actualizar()}
  catch(e){msg(error(e))}finally{b(false)}
 }
 return <section className="bp-ops">{aviso}{alerta}<details open={!!data?.some((e:any)=>!e.recibido)}><summary>Envíos de Dirección General</summary>
 {data?.length===0&&<p>Sin envíos</p>}
 {data?.map((e:any)=><article key={e.caja.id}><h3>{e.caja.cantidad} × {nombre(e.caja.sku)}</h3><p>{e.caja.partes.join(' + ')} m de ancho · {e.caja.largo_m||'—'} m de largo · {e.recibido?'Recibido':'En tránsito'}</p>
 {admin&&!e.recibido&&<button disabled={busy} onClick={()=>confirmar(e.caja.id)}>Confirmar recepción y sumar al inventario</button>}</article>)}</details></section>
}
