const {JSDOM}=require('jsdom'),assert=require('node:assert/strict'),path=require('node:path');
const root=path.resolve(__dirname,'..'),esbuild=require(root+'/node_modules/esbuild');
(async()=>{
 const dom=new JSDOM('<div id="app"></div>',{url:'https://qa.test/registro-cliente',runScripts:'dangerously'}),w=dom.window;let calls=[];
 w.api={get:async()=>({data:{productos:[{label:'Polarizado Ultra Hd'}]}}),post:async(url,data)=>{calls.push({url,data});if(calls.length===1)throw Error('network');return {data:{recibido:true}}}};
 const built=await esbuild.build({stdin:{resolveDir:root,contents:"import React from 'react';import{createRoot}from'react-dom/client';import P from './src/pages/RegistroClientePage';createRoot(document.getElementById('app')).render(<P/>);",loader:'tsx'},bundle:true,write:false,format:'iife',define:{'import.meta.env.VITE_API_BASE_URL':JSON.stringify('https://api.test/api/v1')},plugins:[{name:'mock',setup(b){b.onResolve({filter:/^axios$/},()=>({path:'api',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:'export default window.api',loader:'js'}));b.onLoad({filter:/\.css$/},()=>({contents:'',loader:'text'}))}}]});w.eval(built.outputFiles[0].text);const wait=()=>new Promise(r=>setTimeout(r,60));await wait();
 const inputs=w.document.querySelectorAll('input:not([type=checkbox])');
 async function fill(i,v){Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype,'value').set.call(inputs[i],v);inputs[i].dispatchEvent(new w.Event('input',{bubbles:true}));await wait()}
 await fill(0,'cliente prueba');await fill(1,'12.345.678');await fill(2,'qa@example.com');await fill(3,'3001234567');await fill(4,'nissan versa');await fill(5,'vgp 76g');await fill(6,'300000');
 const check=text=>[...w.document.querySelectorAll('label')].find(x=>x.textContent===text).querySelector('input').click();
 check('Polarizado Ultra Hd');check('Efectivo');check('Transferencia');await wait();
 const submit=()=>w.document.querySelector('form').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));submit();await wait();assert(w.document.body.textContent.includes('Tus datos siguen aquí'));submit();await wait();
 assert.equal(calls.length,2);assert.equal(calls[0].data.id,calls[1].data.id);assert.equal(calls[1].data.nombre,'Cliente Prueba');assert.equal(calls[1].data.documento,'12345678');assert.equal(calls[1].data.placa,'VGP76G');assert.equal(calls[1].data.telefono,'3001234567');assert.equal(calls[1].data.total_cop,300000);assert.deepEqual([...calls[1].data.medios],['efectivo','transferencia']);assert(w.document.body.textContent.includes('Recibimos tus datos'));console.log('QR: normalización, pago mixto y reintento sin duplicar verificados.');dom.window.close();
})().catch(e=>{console.error(e);process.exit(1)});
