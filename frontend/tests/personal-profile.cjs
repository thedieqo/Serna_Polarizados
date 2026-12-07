const {JSDOM}=require('jsdom');const assert=require('node:assert/strict');const path=require('node:path');const root=path.resolve(__dirname,'..');const esbuild=require(path.join(root,'node_modules/esbuild'));
(async()=>{
 const dom=new JSDOM('<div id="app"></div>',{url:'https://qa.test',runScripts:'dangerously'}),w=dom.window;
 let lists=0,photos=0,details=0;const writes=[];w.URL.createObjectURL=()=> 'blob:foto';w.URL.revokeObjectURL=()=>{};
 const person={id:'1',nombre:'Persona QA',nombre_corto:'Persona QA',email:'sede@example.test',perfil:'auxiliar_administrativo',sede:'el-carmen',estado:'pendiente',revision:1,foto:true,foto_mini:'data:image/jpeg;base64,/9j/',listo_para_activar:true,telefono:'3000000000',capacidades:[],datos:{nombres:'Persona',apellidos:'QA',documento:'12345678',telefono:'3000000000'},archivos:['foto'],faltantes:[]};
 const catalogo={gerente:true,sedes:[{id:'el-carmen',nombre:'El Carmen'}],perfiles:{auxiliar_administrativo:'Auxiliar administrativo'},capacidades:[]};
 w.api={get:async url=>{if(url.endsWith('/catalogo'))return {data:{gerente:true,sedes:[{id:'el-carmen',nombre:'El Carmen'}],perfiles:{auxiliar_administrativo:'Auxiliar administrativo'},capacidades:[]}};if(url.endsWith('/archivos/foto')){photos++;return {data:new w.Blob(['photo'])}};if(url.endsWith('/empleados')){lists++;return {data:{catalogo,empleados:[person],hay_mas:false}}}details++;return {data:person}}};
 const result=await esbuild.build({stdin:{resolveDir:root,contents:`import React from 'react';import {createRoot} from 'react-dom/client';import PersonalPage from './src/pages/PersonalPage';const root=createRoot(document.getElementById('app'));window.mount=()=>root.render(<PersonalPage sedeInicial="el-carmen"/>);window.unmount=()=>root.render(null);window.mount();`,loader:'tsx'},bundle:true,write:false,format:'iife',plugins:[{name:'mock',setup(b){b.onResolve({filter:/(services\/api|^\.\/api)$/},()=>({path:'api',namespace:'mock'}));b.onResolve({filter:/context\/AuthContext$/},()=>({path:'auth',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},a=>({contents:a.path==='api'?'export default window.api':"export const useAuth=()=>({email:'gerencia@example.test',rol:'gerencia'})",loader:'js'}));b.onLoad({filter:/\.css$/},()=>({contents:'',loader:'text'}))}}]});
 w.eval(result.outputFiles[0].text);const wait=()=>new Promise(r=>setTimeout(r,100));await wait();await wait();
 assert.equal(lists,1);assert.equal(photos,0);assert(w.document.body.textContent.includes('Lista para activar'));
 w.document.querySelector('.personal-abrir').click();await wait();await wait();
 assert.equal(lists,1,'Opening a profile does not reload the list');assert.equal(photos,0,'Inline preview avoids separate downloads');assert.equal(details,0,'Manager profile opens with data already authorized in the list');
 async function fill(el,value){Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype,'value').set.call(el,value);el.dispatchEvent(new w.Event('input',{bubbles:true}));await wait()}
 const correo=w.document.querySelector('.personal-correo input[type=email]');assert(correo);assert(!correo.readOnly);assert(w.document.querySelector('.personal-resumen'));const editor=correo.closest('details');assert(editor);assert(!editor.open);assert.equal(editor.querySelector('summary').textContent,'Editar información');editor.open=true;
 const nombres=[...w.document.querySelectorAll('label')].find(l=>l.textContent==='Nombres').querySelector('input');
 await fill(nombres,'Nombre sin guardar');await fill(correo,'real@example.test');
 w.api.put=async(url,data)=>{writes.push({url,data});Object.assign(person,{email:data.email,revision:person.revision+1});return {data:person}};
 const saveCorreo=[...w.document.querySelectorAll('button')].find(b=>b.textContent==='Guardar correo');assert(!saveCorreo.disabled);assert(!saveCorreo.closest('fieldset').disabled);
 saveCorreo.click();await wait();await wait();
 assert.equal(writes.length,1);assert.equal(writes[0].data.email,'real@example.test');assert.equal(writes[0].data.perfil,person.perfil);
 assert.equal(w.document.querySelector('.personal-correo input[type=email]').value,'real@example.test');assert.equal(nombres.value,'Nombre sin guardar','Saving email preserves unsaved profile edits');
 await fill(nombres,'Persona');
 const activate=[...w.document.querySelectorAll('button')].find(b=>b.textContent==='Activar empleado');assert(activate);assert.equal(activate.disabled,false,'Ready profile can be activated without extra note');
 assert(w.document.body.textContent.includes('EPS (opcional)'));
 w.unmount();await wait();w.api.get=()=>new Promise(()=>{});w.mount();await wait();assert(w.document.querySelector('.personal-abrir'),'Recent directory remains visible during background refresh');
 console.log('Personal: foto reutilizada, apertura sin recarga, campos opcionales y activación clara verificados.');dom.window.close();
})().catch(e=>{console.error(e);process.exit(1)});
