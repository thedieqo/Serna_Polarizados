const {JSDOM}=require('jsdom');const assert=require('node:assert/strict');const path=require('node:path');const root=path.resolve(__dirname,'..');const esbuild=require(path.join(root,'node_modules/esbuild'));
(async()=>{
 const dom=new JSDOM('<div id="app"></div>',{url:'https://qa.test',runScripts:'dangerously'}),w=dom.window;
 let lists=0,photos=0;w.URL.createObjectURL=()=> 'blob:foto';w.URL.revokeObjectURL=()=>{};
 const person={id:'1',nombre:'Persona QA',nombre_corto:'Persona QA',email:'sede@example.test',perfil:'auxiliar_administrativo',sede:'el-carmen',estado:'pendiente',revision:1,foto:true,listo_para_activar:true,telefono:'3000000000',capacidades:[],datos:{nombres:'Persona',apellidos:'QA',documento:'12345678',telefono:'3000000000'},archivos:['foto'],faltantes:[]};
 w.api={get:async url=>{if(url.endsWith('/catalogo'))return {data:{gerente:true,sedes:[{id:'el-carmen',nombre:'El Carmen'}],perfiles:{auxiliar_administrativo:'Auxiliar administrativo'},capacidades:[]}};if(url.endsWith('/archivos/foto')){photos++;return {data:new w.Blob(['photo'])}};if(url.endsWith('/empleados')){lists++;return {data:{empleados:[person],hay_mas:false}}}return {data:person}}};
 const result=await esbuild.build({stdin:{resolveDir:root,contents:`import React from 'react';import {createRoot} from 'react-dom/client';import PersonalPage from './src/pages/PersonalPage';createRoot(document.getElementById('app')).render(<PersonalPage sedeInicial="el-carmen"/>);`,loader:'tsx'},bundle:true,write:false,format:'iife',plugins:[{name:'mock',setup(b){b.onResolve({filter:/(services\/api|^\.\/api)$/},()=>({path:'api',namespace:'mock'}));b.onResolve({filter:/context\/AuthContext$/},()=>({path:'auth',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},a=>({contents:a.path==='api'?'export default window.api':"export const useAuth=()=>({email:'gerencia@example.test',rol:'gerencia'})",loader:'js'}));b.onLoad({filter:/\.css$/},()=>({contents:'',loader:'text'}))}}]});
 w.eval(result.outputFiles[0].text);const wait=()=>new Promise(r=>setTimeout(r,100));await wait();await wait();
 assert.equal(lists,1);assert.equal(photos,1);assert(w.document.body.textContent.includes('Lista para activar'));
 w.document.querySelector('.personal-abrir').click();await wait();await wait();
 assert.equal(lists,1,'Opening a profile does not reload the list');assert.equal(photos,1,'Profile reuses card photo');
 const activate=[...w.document.querySelectorAll('button')].find(b=>b.textContent==='Activar empleado');assert(activate);assert.equal(activate.disabled,false,'Ready profile can be activated without extra note');
 assert(w.document.body.textContent.includes('EPS (opcional)'));
 console.log('Personal: foto reutilizada, apertura sin recarga, campos opcionales y activación clara verificados.');dom.window.close();
})().catch(e=>{console.error(e);process.exit(1)});
