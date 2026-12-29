import EntradaQR from './EntradaQR'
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
 return {actualizar:()=>refrescar(x=>x+1),data:estado?.url===url?estado.data:null,enviar,busy,aviso:mensaje&&<p role="status">{mensaje}</p>}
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
 <p role="alert">{fallo}</p><a href="/" onClick={()=>{sessionStorage.removeItem('qr-personal');sessionStorage.removeItem('entrada-'+sede)}}>Volver al portal</a></main>
}
function Marcacion({sede}:{sede:string}){
 const ruta='/personal-qr/'+sede
 const {data:d,enviar,busy,aviso}=usePanel(ruta)
 const codigo=sessionStorage.getItem('entrada-'+sede)
 const [localizando,esperar]=useState(false)
 const [problema,alertar]=useState('')
 function marcar(){
  if(!navigator.geolocation)return alertar('Abre el enlace en un navegador con ubicación disponible.')
  esperar(true);alertar('')
  navigator.geolocation.getCurrentPosition(async ({coords})=>{
    try{
     await enviar(ruta+'/marca/entrada',{codigo,latitud:coords.latitude,longitud:coords.longitude,precision:coords.accuracy})
    }finally{esperar(false)}
  },()=>{esperar(false);alertar('No se obtuvo tu ubicación. Activa el permiso de ubicación y vuelve a intentarlo.')},
  {enableHighAccuracy:true,maximumAge:0,timeout:15000})
 }
 if(codigo)return <>{aviso}{d&&<><h3>{d.nombre}</h3>
 {d.entrada?<><p role="status">Entrada registrada · {d.entrada.hora} · {d.entrada.tarde?'Tarde':'A tiempo'}</p><a href={'/asistencia?sede='+encodeURIComponent(sede)} onClick={()=>sessionStorage.removeItem('entrada-'+sede)}>Ir al portal del empleado</a></>:<>
 <p>Hora prevista · {d.hora}</p>
 <p>Al marcar se guardarán tu hora y ubicación de este momento para que Dirección General verifique tu llegada.</p>
 <button disabled={busy||localizando} onClick={marcar}>{busy?'Registrando…':localizando?'Obteniendo ubicación…':'Registrar entrada'}</button>
 {problema&&<p role="alert">{problema}</p>}</>}
 </>}</>
 return <>{aviso}{d&&<><h3>{d.nombre}</h3><p>{hoy()} · Llegada prevista {d.hora}</p>
 <p>Entrada {d.entrada?.hora||'—'} · Salida {d.salida?.hora||'—'}</p>
 {!d.entrada&&<p>Escanea el QR de entrada de tu sede.</p>}
 {d.entrada&&!d.salida&&<button disabled={busy} onClick={()=>enviar(ruta+'/marca/salida')}>Registrar salida</button>}
 {['administrador','instalador','instalador_ppf'].includes(d.perfil)&&<details><summary>Cuenta de cobro</summary>
 <form onSubmit={e=>{const f=datos(e);void enviar(ruta+'/cuenta',{...Object.fromEntries(f),monto:Number(f.get('monto'))})}}>
 <p>{d.perfil==='administrador'?'Solo comisión':'Instalaciones · Sin básico'}</p>
 <label>Desde<input type="date" name="inicio" max={hoy()} required/></label><label>Hasta<input type="date" name="fin" max={hoy()} required/></label>
 <label>Detalle<input name="concepto" required minLength={4} maxLength={240}/></label><label>Valor en COP<input type="number" name="monto" min={1} required/></label>
 <button disabled={busy}>Enviar a Dirección General</button></form></details>}</>}</>
}

function PanelEntrada(){
 const [abierto,abrir]=useState(false)
 return <details onToggle={e=>abrir(e.currentTarget.open)}><summary>Mostrar QR de entrada</summary>{abierto&&<EntradaQR/>}</details>
}

export function EquipoSede({admin=false}:{admin?:boolean}){
 const [dia,fecha]=useState(hoy)
 const {data:d,enviar,busy,aviso,actualizar}=usePanel('/operacion/equipo?dia='+dia)
 return <section className="bp-ops"><h2>Empleados</h2>
 {admin&&<PanelEntrada/>}{aviso}{d&&<>
 {admin&&<details><summary>Horario de llegada y capacidad de agenda</summary>
 <form key={JSON.stringify(d.config)} onSubmit={e=>{const f=datos(e);void enviar('/operacion/config',{...Object.fromEntries(f)},true)}}>
 <label>Entrada<input name="llegada" type="time" required defaultValue={d.config.llegada}/></label>
 {Object.entries({cupos:'Carros en simultáneo',intervalo:'Entre llegadas (min)',duracion:'Duración (min)'}).map(([k,v])=><label key={k}>{v}<input type="number" name={k} defaultValue={d.config[k]} min={1} max={k==='cupos'?100:1440} required/></label>)}
 <button disabled={busy}>Guardar horario</button></form></details>}
 <label>Asistencia<input type="date" value={dia} onChange={e=>fecha(e.target.value)}/></label><button onClick={actualizar}>Actualizar asistencia</button>
 {d.equipo.map((p:any)=><details key={p.id}><summary>{p.nombre} · {p.entrada?.hora||'Sin entrada'} {p.entrada?.tarde?'· Tarde':''} {p.salida?'· Salida '+p.salida.hora:''}</summary>
 <p>Hora prevista {p.entrada?.prevista||p.hora}</p>
 {!admin&&p.entrada&&(p.entrada.ubicacion?<p><a target="_blank" rel="noopener noreferrer" href={`https://www.google.com/maps/search/?api=1&query=${p.entrada.ubicacion.latitud},${p.entrada.ubicacion.longitud}`}>Ver llegada en Google Maps ↗</a> · Precisión aproximada {Math.ceil(p.entrada.ubicacion.precision)} m</p>:<p>Entrada sin ubicación registrada.</p>)}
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


type Envio = {enviado:string;numero?:number;total?:number;recibido?:string;caja:{id:string;sku:string;cantidad:number;ancho_m:string;marca?:string;largo_m?:string;partes?:string[]}}
function CheckIn({envio,actualizar}:{envio:Envio;actualizar:()=>void}){
 const [alerta,msg]=useState(''),[busy,b]=useState(false),[n,dividir]=useState(1)
 const caja=envio.caja
 const marca=caja.marca || 'Spectra'
 const total=Math.round(Number(caja.ancho_m)*1000)
 const [anchos,setAnchos]=useState<string[]>([])
 const mm=anchos.map(x=>Math.round(Number(x)*10))
 const falta=total-mm.reduce((s,x)=>s+x,0)
 const cm=(valor:number)=>(valor/10).toLocaleString('es-CO')+' cm'
 async function confirmar(e:FormEvent<HTMLFormElement>){
  const f=datos(e)
  if(busy || (n>1 && falta!==0))return
  const partes=n===1?[caja.ancho_m]:mm.map(x=>String(x/1000))
  b(true)
  try{await api.post('/operacion/envios/'+caja.id,envio.numero?{marca,largo_m:f.get('metros'),partes}:undefined);actualizar()}
  catch(e){msg(error(e));b(false)}
 }
 return <details className="bp-recibir-accion"><summary>{envio.numero ? 'Recibir caja '+envio.numero : 'Confirmar envío'}</summary>
  <form className="bp-recibir" onSubmit={confirmar} onChange={()=>msg('')}>
   {envio.numero && <>
    <label>Metros lineales<input name="metros" placeholder="Ej. 30" inputMode="decimal" type="number" min="0.01" step="0.01" max="1000" required/></label>
    <label>División<select value={n} onChange={e=>{
      const cantidad=Number(e.target.value)
      dividir(cantidad)
      setAnchos(Array(cantidad).fill(''))
    }}>
     {Array.from({length:12},(_,i)=><option key={i} value={i+1}>{i===0?'Completa':(i+1)+' partes'}</option>)}
    </select></label>
    {n>1 && <div className="bp-anchos">
      <small aria-live="polite">Ancho total {cm(total)} · {falta===0?'Medidas completas':(falta>0?'Faltan ':'Sobran ')+cm(Math.abs(falta))}</small>
      {anchos.map((x,i)=><label key={i}>Parte {i+1} (cm)
       <input name="parte" type="number" inputMode="decimal" min="0.1" step="0.1" max={total/10} required value={x}
        onChange={e=>setAnchos(anchos.map((a,j)=>j===i?e.target.value:a))}/>
      </label>)}
    </div>}
   </>}
   {alerta&&<p role="alert">{alerta}</p>}
   <footer>{envio.numero&&<small>{marca} · {cm(total)} de ancho</small>}
    <button disabled={busy || (n>1 && falta!==0)}>{busy?'Guardando…':'Confirmar recepción'}</button>
   </footer>
  </form>
 </details>
}
export function Envios({admin,nombre,actualizar}:{admin:boolean,nombre:(sku:string)=>string,actualizar:()=>void}){
 const {data,aviso}=usePanel('/operacion/envios')
 const lista:Envio[]=data||[]
 const grupos=new Map<string,Envio[]>()
 for(const envio of lista){
   const clave=envio.numero ? JSON.stringify([envio.enviado,envio.caja.sku,Number(envio.caja.ancho_m)]) : envio.caja.id
   if(!grupos.has(clave)) grupos.set(clave,[])
   grupos.get(clave)!.push(envio)
 }
 const filas=Array.from(grupos,([clave,cajas])=>{
   cajas.sort((a,b)=>(a.numero||0)-(b.numero||0))
   const siguiente=cajas.find(c=>!c.recibido)
   const total=cajas.reduce((s,c)=>s+c.caja.cantidad,0)
   const recibidas=cajas.reduce((s,c)=>s+(c.recibido?c.caja.cantidad:0),0)
   return {clave,cajas,siguiente,total,recibidas}
 }).sort((a,b)=>Number(!!b.siguiente)-Number(!!a.siguiente))
 const pendientes=filas.reduce((s,f)=>s+f.total-f.recibidas,0)
 return <section className="bp-ops">{aviso}<details open={pendientes>0}>
  <summary>Envíos de Dirección General · {pendientes} {pendientes===1?'caja pendiente':'cajas pendientes'}</summary>
  {data?.length===0&&<p>Sin envíos</p>}
  {filas.map(({clave,cajas,siguiente,total,recibidas})=>
    <article className="bp-envio" key={clave}>
      <div>
        <h3>{nombre(cajas[0].caja.sku)}</h3>
        <p>{total} {total===1?'caja':'cajas'} · {Number(cajas[0].caja.ancho_m).toLocaleString('es-CO',{minimumFractionDigits:2})} m de ancho · {recibidas} de {total} recibidas</p>
        {recibidas>0&&<details><summary>Ver recepción</summary>
          {cajas.filter(c=>c.recibido).map(c=><p key={c.caja.id}>Caja {c.numero||1} · {c.caja.id.slice(0,8).toUpperCase()} · {c.caja.marca} · {c.caja.largo_m||'—'} m · {c.caja.partes?.join(' + ')} m de ancho</p>)}
        </details>}
      </div>
      {admin&&siguiente&&<CheckIn key={siguiente.caja.id} envio={siguiente} actualizar={actualizar}/>}
    </article>)}
 </details></section>
}
