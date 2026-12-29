const {JSDOM}=require('jsdom'),assert=require('node:assert/strict'),path=require('node:path')
const root=path.resolve(__dirname,'..'), esbuild=require(root+'/node_modules/esbuild')
;(async()=>{
 const dom=new JSDOM('<div id="app"></div>',{url:'https://qa.test',runScripts:'dangerously'})
 const w=dom.window
 w.sessionStorage.setItem('serna-sede','el-carmen')
 const producto='Polarizado Ultra Hd'
 const r={id:'11111111-1111-4111-8111-111111111111',datos:{nombre:'Cliente Prueba',telefono:'3001234567',vehiculo:'Vehículo de prueba',placa:'ABC123',productos:[producto],medios:['transferencia'],total_cop:120000}}
 const catalogos={vidrios:[{id:'parabrisas',label:'Parabrisas'}],instaladores:[{id:'uno',label:'Uno',vidrios:['parabrisas']}],opacidades:[{id:'20',label:'20%'}],tecnologias:[{id:'hd',label:'HD'}],tipos_factura:[{id:'normal',label:'Normal'}],productos:[{label:producto,id:'ultra',tarifable:true}],piezas_exhibidas:[{id:'pieza1',etiqueta:'Pieza exhibida',tecnologia_id:'hd',opacidad_id:'20',material:'polarizado',sku:'hd:20:polarizado'}]}
 w.api={get:async url=>({data:url.endsWith('pendientes')?{registros:[r]}:url.endsWith('catalogos')?catalogos:url.includes('fotos')?{fotos:[]}:{registros:[]}}),post:async(url,data)=>{w.enviado=data;throw {detail:'Fin de prueba'}}}
 const bundle=await esbuild.build({stdin:{resolveDir:root,loader:'tsx',contents:"import React from 'react';import {createRoot} from 'react-dom/client';import P from './src/pages/NuevaInstalacionPage';createRoot(document.getElementById('app')).render(<P/>)"},bundle:true,write:false,format:'iife',loader:{'.css':'empty'},define:{'import.meta.env':'{}'},plugins:[{name:'datos',setup(b){b.onResolve({filter:/(services\/api|^\.\/api)$/},()=>({path:'api',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:"export default window.api;export const API_BASE_URL='https://qa.test'"}))}}]})
 w.eval(bundle.outputFiles[0].text)
 const wait=()=>new Promise(resolve=>setTimeout(resolve,100))
 const btn=t=>[...w.document.querySelectorAll('button')].find(b=>b.textContent.includes(t))
 await wait();btn('Continuar con el registro').click();await wait()
 const text=w.document.body.textContent
 for(const dato of ['Cliente Prueba','ABC123','3001234567','Tecnología de factura','Añadir desde el celular'])assert(text.includes(dato),dato)
 assert(!w.document.querySelector('input[type=email]'))
 assert(!text.includes('Agregar medio de pago'))
 w.document.querySelector('.intake-confirm input').click()
 for(const value of ['pieza1','uno','20']){
 const select=w.document.querySelector('option[value="'+value+'"]').parentElement
 select.value=value;select.dispatchEvent(new w.Event('change',{bubbles:true}));await wait()
 }
 for(const name of ['ancho_cm','largo_cm']){
 const input=w.document.querySelector('input[name="'+name+'"]')
 Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype,'value').set.call(input,'40')
 input.dispatchEvent(new w.Event('input',{bubbles:true}));await wait()
 }
 btn('Generar resumen').click();await wait()
 assert.equal(w.enviado.detalles[0].ancho_cm,40)
 assert.equal(w.enviado.detalles[0].opacidad_factura_id,'20')
 assert.equal(w.enviado.detalles[0].producto_factura,producto)
 assert.equal(w.enviado.pagos.length,0)
 assert.equal(w.enviado.detalles[0].producto_solicitado,producto)
 assert.equal(w.enviado.detalles[0].material_sku,'hd:20:polarizado')
 assert.equal(w.enviado.detalles[0].instalador_id,'uno')
 assert(w.enviado.fecha)
 w.close()
 console.log('QR, datos visibles, tecnología, material real y asignación sin cobro verificados.')
})().catch(e=>{console.error(e);process.exit(1)})
