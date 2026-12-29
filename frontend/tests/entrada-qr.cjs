const assert=require('node:assert/strict')
const {JSDOM}=require('jsdom')
const esbuild=require('esbuild')
const root=require('node:path').resolve(__dirname,'..')
async function probar(){
 const {window:w}=new JSDOM('<main></main>',{url:'https://qa.test/asistencia?sede=cali',runScripts:'dangerously'})
 w.sessionStorage.setItem('qr-personal','cali')
 w.sessionStorage.setItem('entrada-cali','a'.repeat(32))
 let entrada=null,envios=0
 w.api={get:async()=>({data:{nombre:'Ana',hora:'08:00',perfil:'instalador',entrada}}),request:async({url,data})=>{
   assert.equal(url,'/personal-qr/cali/marca/entrada')
   assert.equal(data.latitud,4)
   assert.equal(data.codigo,'a'.repeat(32))
   envios++;entrada={hora:'07:59'}
 }}
 const bundle=await esbuild.build({stdin:{resolveDir:root,loader:'tsx',contents:"import React from 'react';import {createRoot} from 'react-dom/client';import {PersonalQR} from './src/pages/Operacion';createRoot(document.querySelector('main')).render(<PersonalQR/>)"},bundle:true,write:false,format:'iife',loader:{'.css':'empty'},define:{'import.meta.env':'{}'},plugins:[{name:'dobles',setup(b){
  b.onResolve({filter:/services\/api|lib\/supabase/},()=>({path:'mock',namespace:'mock'}))
  b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:"export default window.api;export const supabase={auth:{getSession:async()=>({data:{session:{}}})}}"}))
 }}]})
 const wait=()=>new Promise(r=>setTimeout(r,180))
 w.eval(bundle.outputFiles[0].text)
 await wait()
 const marcar=()=>[...w.document.querySelectorAll('button')].find(b=>b.textContent==='Registrar entrada')
 w.navigator.geolocation={getCurrentPosition:(_,fallo)=>fallo()}
 marcar().click();await wait()
 assert.equal(envios,0)
 w.navigator.geolocation.getCurrentPosition=ok=>ok({coords:{latitude:4,longitude:-75,accuracy:10}})
 marcar().click();await wait()
 assert.equal(envios,1)
 assert.match(w.document.body.textContent,/Entrada registrada · 07:59/)
 assert(!marcar()&&!w.document.body.textContent.includes('Registrar salida'))
 w.close()
 console.log('Entrada QR y permiso de ubicación verificados')
}
probar().catch(e=>{console.error(e);process.exitCode=1})
