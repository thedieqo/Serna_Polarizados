const {JSDOM}=require('jsdom'),assert=require('node:assert/strict');const root=require('node:path').resolve(__dirname,'..');const esbuild=require(root+'/node_modules/esbuild');
(async()=>{const d=new JSDOM('<div id="app"></div>',{url:'https://qa.test',runScripts:'dangerously'}),w=d.window;
w.api={get:async url=>({data:url==='/gerencia/gestion/resumen'?{sedes:[{id:'el-carmen',nombre:'El Carmen',operativa:true}],equipo_por_sede:[]}:url.endsWith('/direccion')?{direccion:'Calle 22 # 5-35, El Carmen, Ibagué, Tolima',ubicacion:'https://maps.app.goo.gl/6yghnomFCeuq9RiZ7',revision:1}:url.endsWith('/resumen')?{ventas_cop:1620000,instalaciones_mes:2,sin_precio:0,garantias_mes:1,pendientes:3,mes:'2026-11'}:{registros:[{id:'qa',titulo:'Internet de noviembre',categoria:'internet',vencimiento:'2026-11-30',completado:false,revision:1}],hay_mas:false}})};
const r=await esbuild.build({stdin:{contents:`import React from 'react';import{createRoot}from'react-dom/client';import P from './src/pages/GerenciaPage';import Tema from './src/components/Tema';const root=createRoot(document.getElementById('app'));window.render=()=>root.render(React.createElement(React.Fragment,null,React.createElement(Tema),React.createElement(P,{seleccionarSede:async s=>sessionStorage.setItem('serna-sede',s)})));window.unmount=()=>root.render(null);window.render()`,resolveDir:root},bundle:true,write:false,format:'iife',define:{'import.meta.env':'{}'},loader:{'.css':'empty'},plugins:[{name:'mock',setup(b){b.onResolve({filter:/context\/AuthContext$/},()=>({path:'auth',namespace:'mock'}));b.onResolve({filter:/services\/api$/},()=>({path:'api',namespace:'mock'}));b.onResolve({filter:/soporte\/Conversacion$/},()=>({path:'error',namespace:'mock'}));b.onResolve({filter:/RecepcionesPage$|PersonalPage$|InstalacionesPage$|VentasPage$|InventarioPage$/},()=>({path:'page',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},a=>({contents:a.path==='auth'?"export const useAuth=()=>({email:'qa@example.com',rol:'gerencia'})":a.path==='api'?'export default window.api':a.path==='error'?'export const errorSoporte=e=>String(e)':'export default ()=>null',loader:'js'}))}}]});w.eval(r.outputFiles[0].text);const wait=()=>new Promise(r=>setTimeout(r,80));await wait();
const theme=()=>w.document.querySelector('.bp-tema')
assert.equal(w.document.documentElement.dataset.tema,'claro')
theme().click();await wait()
assert.equal(w.localStorage.getItem('bp-registro'),'oscuro')
w.document.querySelector('.gerencia-sede-card').click();await wait()
const modulos=[...w.document.querySelectorAll('.sede-modulos button')]
assert.equal(modulos.length,6)
modulos.find(b=>b.textContent.includes('Pendientes')).click();await wait()
const draft=w.document.querySelector('[aria-label="Nuevo pendiente"]')
assert(draft)
draft.value='Borrador'
theme().click();await wait()
assert.equal(w.document.documentElement.dataset.tema,'claro')
assert.equal(w.document.querySelector('[aria-label="Nuevo pendiente"]').value,'Borrador')
assert(w.document.body.textContent.includes('Internet de noviembre'))
w.unmount();await wait();const seen=[];const observer=new w.MutationObserver(()=>seen.push(w.document.body.textContent));observer.observe(w.document.body,{childList:true,subtree:true});w.render();await wait();await wait();observer.disconnect();assert(seen.every(t=>!t.includes('Crear sede')),'Restaurar sede no muestra primero la lista');assert(w.document.body.textContent.includes('Internet de noviembre'),'Recupera sede y apartado');[...w.document.querySelectorAll('button')].find(b=>b.textContent.includes('Todas las sedes')).click();await wait();w.unmount();await wait();w.render();await wait();assert(w.document.querySelector('.gerencia-sede-card'),'Conserva lista al regresar a todas las sedes');assert(!w.document.querySelector('.panel-sede'));console.log('Gerencia: lista, sede, apartado, regreso y restauración verificados.');w.close()})().catch(e=>{console.error(e);process.exit(1)});
