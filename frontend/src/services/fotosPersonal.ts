import api from './api'
import {limpiarPersonal} from './personalCache'
// Private in-memory cache, shared by the card and open profile. Never persisted.
const fotos = new Map<string, Promise<string>>()
const urls = new Set<string>()
let generation = 0
export function limpiarFotosPersonal() {
 limpiarPersonal()
 generation++
 urls.forEach(url => URL.revokeObjectURL(url)); urls.clear(); fotos.clear()
}
export function fotoPersonal(key:string, id:string) {
 if (!fotos.has(key)) {
  const actual = generation
  const request = api.get(`/personal/empleados/${id}/archivos/foto`, {responseType:'blob'}).then(r => {
   if (actual !== generation) throw new Error('Sesión cambiada')
   const url = URL.createObjectURL(r.data); urls.add(url); return url
  }).catch(e => { if(actual===generation) fotos.delete(key); throw e })
  fotos.set(key, request)
 }
 return fotos.get(key)!
}
export async function prepararFoto(file:File):Promise<File> {
 if (!['image/jpeg','image/png'].includes(file.type)) throw {detail:'Selecciona una foto JPG o PNG. Si es HEIC, expórtala como JPG.'}
 if(file.size>20*1024*1024) throw {detail:'Selecciona una foto de hasta 20 MB.'}
 const url=URL.createObjectURL(file)
 try {
  const img=new Image()
  await new Promise<void>((resolve,reject)=>{img.onload=()=>resolve();img.onerror=()=>reject({detail:'No pudimos leer esa foto. Prueba con otra imagen JPG o PNG.'});img.src=url})
  const scale=Math.min(1,640/Math.max(img.width,img.height))
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale))
  const ctx=canvas.getContext('2d');if(!ctx)throw {detail:'No pudimos preparar la foto.'}
  ctx.fillStyle='#ffffff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,0,0,canvas.width,canvas.height)
  const blob=await new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject({detail:'No pudimos preparar la foto.'}),'image/jpeg',0.85))
  return new File([blob],'foto.jpg',{type:'image/jpeg'})
 } finally { URL.revokeObjectURL(url) }
}
