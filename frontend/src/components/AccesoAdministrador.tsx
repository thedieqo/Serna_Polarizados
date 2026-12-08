import {useEffect,useState} from 'react'
import api from '../services/api'
import {mensajeError} from '../pages/TrabajoPage'
export default function AccesoAdministrador({sede}:{sede:string}){
 const [email,setEmail]=useState(''),[revision,setRevision]=useState(0),[error,setError]=useState(''),[ok,setOk]=useState(''),[busy,setBusy]=useState(false)
 useEffect(()=>{setOk('');setError('');api.get('/caja/acceso').then(r=>{setEmail(r.data.email);setRevision(r.data.revision)}).catch(e=>setError(mensajeError(e)))},[sede])
 async function guardar(e:React.FormEvent){e.preventDefault();if(busy)return;setBusy(true);setError('');setOk('');try{const r=await api.put('/caja/acceso',{email,revision});setRevision(r.data.revision);setOk('Acceso de administrador actualizado.')}catch(e){setError(mensajeError(e))}finally{setBusy(false)}}
 return <section className="intake acceso-administrador"><form onSubmit={guardar}><label>Correo de acceso del administrador<input required type="email" maxLength={254} value={email} onChange={e=>setEmail(e.target.value)}/></label><button disabled={busy}>Guardar correo</button></form>{error&&<p role="alert">{error}</p>}{ok&&<p role="status">{ok}</p>}</section>
}
