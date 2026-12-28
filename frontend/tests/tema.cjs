const { JSDOM } = require('jsdom')
const assert = require('node:assert/strict')
const esbuild = require('esbuild')
const root = require('node:path').resolve(__dirname, '..')

async function probar() {
  const build = await esbuild.build({
    stdin: { resolveDir: root, loader: 'tsx', contents: `
      import React from 'react'
      import {createRoot} from 'react-dom/client'
      import Portal from './src/components/acceso/PortalAcceso'
      import {PersonalQR} from './src/pages/Operacion'
      import Registro from './src/pages/RegistroClientePage'
      const App = location.pathname === '/' ? Portal : location.pathname === '/asistencia' ? PersonalQR : Registro
      createRoot(document.getElementById('root')).render(<App/>)
    ` },
    define: {'import.meta.env': '{}'}, bundle:true, write:false, format:'iife',
    loader: {'.css':'empty'},
    plugins:[{name:'sin-red',setup(b) {
      b.onResolve({filter:/^axios$/},()=>({path:'axios',namespace:'mock'}))
      b.onLoad({filter:/.*/,namespace:'mock'},()=>({contents:
        'export default { get:async()=>({data:{productos:[]}}),create:()=>({interceptors:{request:{use(){}},response:{use(){}}}}) }'
      }))
    }}]
  })
  let tema='oscuro'
  const wait=()=>new Promise(resolve=>setTimeout(resolve,80))
  for (const ruta of ['/registro-cliente','/','/asistencia']) {
    const dom=new JSDOM('<div id="root"></div>',{url:'https://qa.test'+ruta,runScripts:'dangerously'})
    const w=dom.window
    try {
      w.localStorage.setItem('bp-registro',tema)
      w.eval(build.outputFiles[0].text)
      await wait()
      const html=w.document.documentElement
      assert.equal(html.dataset.tema,tema)
      assert.equal(w.document.querySelectorAll('.bp-tema').length,1)
      const boton=w.document.querySelector('.bp-tema')
      tema=tema==='oscuro'?'claro':'oscuro'
      assert.equal(boton.getAttribute('aria-label'),'Usar tema '+tema)
      boton.click()
      await wait()
      assert.equal(html.dataset.tema,tema)
      assert.equal(w.localStorage.getItem('bp-registro'),tema)
      console.log(ruta,tema)
    } finally { w.close() }
  }
}
probar().catch(e=>{console.error(e);process.exitCode=1})
