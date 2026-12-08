import {useEffect,useState} from 'react'
import QRCode from 'qrcode'
import {sedes} from '../lib/sedes'
import './recepcion.css'
export type RecepcionCliente={id:string;datos:{tipo?:string;vidrio?:string;motivo?:string;descripcion?:string;nombre:string;documento:string;tipo_documento:string;email:string;telefono?:string|null;vehiculo:string;placa:string;productos:string[];total_cop:number;medios:string[]}}
export default function RecepcionesPage(){
 const sede=sessionStorage.getItem('serna-sede')||'el-carmen',url=`${window.location.origin}/registro-cliente?sede=${encodeURIComponent(sede)}`
 const [qr,setQr]=useState(''),[error,setError]=useState(false)
 useEffect(()=>{let vivo=true;QRCode.toDataURL(url,{width:720,margin:4,errorCorrectionLevel:'M'}).then(q=>{if(vivo)setQr(q)}).catch(()=>{if(vivo)setError(true)});return()=>{vivo=false}},[url])
 return <section className="recepcion-qr"><h2>Recepción de clientes</h2><p>{sedes.find(s=>s.id===sede)?.nombre}</p>{qr?<img src={qr} width="360" height="360" alt="Escanea para registrar los datos de ingreso del vehículo"/>:<p role="status">{error?'No se pudo generar el QR. Abre el formulario con el enlace.':'Preparando QR…'}</p>}<p>Escanea para registrar tu vehículo</p><div><a href={url} target="_blank" rel="noreferrer">Abrir formulario</a>{qr&&<a href={qr} download={`qr-${sede}.png`}>Descargar QR</a>}</div></section>
}
