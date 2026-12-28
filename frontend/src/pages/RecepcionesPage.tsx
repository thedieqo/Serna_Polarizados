import {useEffect,useState} from 'react'
import QRCode from 'qrcode'
import {sedes} from '../lib/sedes'
import './recepcion.css'
export type RecepcionCliente={id:string;datos:{tipo?:string;vidrio?:string;motivo?:string;descripcion?:string;nombre:string;documento:string;tipo_documento:string;email:string;telefono?:string|null;vehiculo:string;placa:string;productos:string[];total_cop:number;medios:string[]}}
export default function RecepcionesPage(){
 const [personal,cambiar]=useState(false)
 const sede=sessionStorage.getItem('serna-sede')||'el-carmen',url=`${window.location.origin}/${personal?'asistencia':'registro-cliente'}?sede=${encodeURIComponent(sede)}`
 const [qr,setQr]=useState(''),[error,setError]=useState(false)
 useEffect(()=>{let vivo=true;setQr('');QRCode.toDataURL(url,{width:720,margin:4,errorCorrectionLevel:'M'}).then(q=>{if(vivo)setQr(q)}).catch(()=>{if(vivo)setError(true)});return()=>{vivo=false}},[url])
 return <section className="recepcion-qr"><div><button aria-pressed={!personal} onClick={()=>cambiar(false)}>Clientes</button><button aria-pressed={personal} onClick={()=>cambiar(true)}>Personal</button></div><h2>{personal?'Asistencia del equipo':'Recepción de clientes'}</h2><p>{sedes.find(s=>s.id===sede)?.nombre}</p>{qr?<img src={qr} width="360" height="360" alt={personal?'QR de asistencia':'QR de clientes'}/>:<p role="status">{error?'No se pudo generar el QR. Abre el formulario con el enlace.':'Preparando QR…'}</p>}<p>{personal?'Registra tu entrada o salida con Google':'Escanea para registrar tu vehículo'}</p><div><a href={url} target="_blank" rel="noreferrer">Abrir formulario</a>{qr&&<a href={qr} download={`qr-${personal?'equipo':'clientes'}-${sede}.png`}>Descargar QR</a>}</div></section>
}
