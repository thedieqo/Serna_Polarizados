const {JSDOM}=require('jsdom');const assert=require('node:assert/strict');const path=require('node:path');
const root=path.resolve(__dirname,'..');const esbuild=require(path.join(root,'node_modules/esbuild'));
(async()=>{
 const dom=new JSDOM('',{url:'https://qa.test',runScripts:'dangerously'}),w=dom.window;
 const result=await esbuild.build({stdin:{resolveDir:root,contents:`import api from './src/services/api';import {fotoPersonal,limpiarFotosPersonal} from './src/services/fotosPersonal';window.api=api;window.fotoPersonal=fotoPersonal;window.limpiarFotosPersonal=limpiarFotosPersonal;`,loader:'ts'},bundle:true,write:false,format:'iife',define:{'import.meta.env':'{}'},plugins:[{name:'auth',setup(b){b.onResolve({filter:/lib\/supabase$/},()=>({path:'auth',namespace:'mock'}));b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:'export const supabase=null;',loader:'js'}))}}]});
 w.eval(result.outputFiles[0].text);let calls=0;
 const fail=config=>{throw {config,request:{},code:'ECONNABORTED'}};
 w.api.defaults.adapter=async config=>{calls++;if(calls===1)return fail(config);return {data:{ok:true},status:200,headers:{},config}};
 assert.equal((await w.api.get('/auth/accesos',{timeout:60000})).data.ok,true);assert.equal(calls,2);
 calls=0;w.api.defaults.adapter=async config=>{calls++;return fail(config)};
 await assert.rejects(w.api.post('/instalaciones',{}));assert.equal(calls,1,'Writes are not replayed');
 calls=0;w.api.defaults.adapter=async config=>{calls++;throw {config,response:{status:403,data:{detail:'Acceso denegado'}}}};
 await assert.rejects(w.api.get('/private'));assert.equal(calls,1,'Authorization failure is not retried');
 let made=0,revoked=0;w.URL.createObjectURL=()=>`blob:${++made}`;w.URL.revokeObjectURL=()=>revoked++;
 calls=0;w.api.defaults.adapter=async config=>{calls++;return {data:new w.Blob(['photo']),status:200,headers:{},config}};
 const [a,b]=await Promise.all([w.fotoPersonal('user:gerencia:sede:id:1','id'),w.fotoPersonal('user:gerencia:sede:id:1','id')]);assert.equal(a,b);assert.equal(calls,1);
 w.limpiarFotosPersonal();assert.equal(revoked,1);await w.fotoPersonal('other:administrador:sede:id:1','id');assert.equal(calls,2);
 console.log('Ingreso: reintento de lecturas, escrituras sin duplicar, permisos y fotos privadas verificados.');dom.window.close();
})().catch(e=>{console.error(e);process.exit(1)});
