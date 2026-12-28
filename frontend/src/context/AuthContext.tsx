import {limpiarFotosPersonal} from '../services/fotosPersonal'
import {accesoInicial} from '../lib/accesoInicial'
import {createContext,useCallback,useContext,useEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import type {Session} from '@supabase/supabase-js'
import api from '../services/api'
import {supabase,supabaseConfigured} from '../lib/supabase'

export type PerfilAutorizado={rol:string;sedes:{id:string;nombre:string}[]}
type Accesos={email:string;perfiles:PerfilAutorizado[];authorization_code:string|null}
type SessionStatus={rol:string|null;authorized:boolean;authorization_code:string|null}
type AuthContextValue={rol:string|null;loading:boolean;configured:boolean;session:Session|null;email:string|null;authorized:boolean;error:string|null;perfiles:PerfilAutorizado[];signIn:()=>Promise<void>;signOut:()=>Promise<void>;entrar:(rol:string,sede:string)=>Promise<void>;reintentar:()=>Promise<void>}
const AuthContext=createContext<AuthContextValue|null>(null)
const OAUTH_KEYS=['code','state','error','error_description','error_code','sb']
function limpiarOAuth(){
 const url=new URL(window.location.href);let tocado=false
 OAUTH_KEYS.forEach(k=>{if(url.searchParams.has(k)){url.searchParams.delete(k);tocado=true}})
 if(url.hash){const h=new URLSearchParams(url.hash.replace(/^#/,''));OAUTH_KEYS.forEach(k=>{if(h.has(k)){h.delete(k);tocado=true}});url.hash=h.toString()}
 const hash=url.hash.replace(/^#/,'')
 if(tocado)window.history.replaceState({},'',url.pathname+(url.searchParams.toString()?'?'+url.searchParams:'')+(hash?'#'+hash:''))
}
function errorOAuth(){
 const q=new URLSearchParams(window.location.search),h=new URLSearchParams(window.location.hash.replace(/^#/,''))
 const code=q.get('error_code')||h.get('error_code')
 const desc=q.get('error_description')||h.get('error_description')||q.get('error')||h.get('error')
 if(!code&&!desc)return ''
 if(code==='bad_oauth_state')return 'El enlace de acceso expiró o ya se usó. Vuelve a intentar el ingreso con Google.'
 if(code==='access_denied'||desc==='access_denied')return 'Cancelaste el inicio de sesión con Google. Puedes intentarlo de nuevo.'
 return 'No pudimos completar el inicio de sesión con Google. Intenta nuevamente.'
}
function describeError(e:unknown):string {
 const d=(e as {detail?:unknown})?.detail
 if(typeof d==='string')return d
 return (d as {message?:string})?.message||'No pudimos verificar tu acceso. Intenta nuevamente.'
}
export function AuthProvider({children}:{children:ReactNode}){
 const [rol,setRol]=useState<string|null>(null),[loading,setLoading]=useState(true),[session,setSession]=useState<Session|null>(null),[email,setEmail]=useState<string|null>(null),[authorized,setAuthorized]=useState(false),[error,setError]=useState<string|null>(null),[perfiles,setPerfiles]=useState<PerfilAutorizado[]>([])
 const revision=useRef(0)
 const loadAccesses=useCallback(async()=>{
  const actual=++revision.current
  setLoading(true);setError(null)
  try{
   const {data}=await api.get<Accesos>('/auth/accesos',{timeout:60000})
   if(actual!==revision.current)return
   setEmail(data.email);setPerfiles(data.perfiles);setAuthorized(false);setRol(null)
   if(!data.perfiles.length){setError(data.authorization_code==='CORREO_NO_VERIFICADO'?'Tu correo aún no está verificado.':'Tu cuenta no tiene acceso asignado. Contacta al responsable de BlackPol.');return}
   const inicial=accesoInicial(data.email,data.perfiles,sessionStorage.getItem('serna-rol'),sessionStorage.getItem('serna-sede'))
   if(!inicial){sessionStorage.removeItem('serna-rol');sessionStorage.removeItem('serna-sede');return}
   const {rol:r,sede:s}=inicial
   sessionStorage.setItem('serna-rol',r!);sessionStorage.setItem('serna-sede',s!)
   const respuesta=await api.get<SessionStatus>('/auth/session',{timeout:60000})
   if(actual!==revision.current)return
   setAuthorized(respuesta.data.authorized&&Boolean(respuesta.data.rol));setRol(respuesta.data.rol)
   if(!respuesta.data.authorized)setError('Tu acceso cambió. Contacta al responsable de BlackPol o utiliza otra cuenta.')
  }catch(e){if(actual===revision.current){setAuthorized(false);setRol(null);setPerfiles([]);setError(describeError(e))}}
  finally{if(actual===revision.current)setLoading(false)}
 },[])
 useEffect(()=>{
  if(!supabase){setLoading(false);return}
  let active=true
  const client=supabase
  const reset=()=>{limpiarFotosPersonal();revision.current++;setSession(null);setEmail(null);setRol(null);setPerfiles([]);setAuthorized(false);setLoading(false);setError(null)}
  let identity:string|null=null
  let eventReceived=false
  const receive=(next:Session|null)=>{
   setSession(next)
   if(next)limpiarOAuth()
   if(!next){identity=null;reset();return}
   // Supabase emite SIGNED_IN también al recuperar el foco. Un token nuevo
   // no cambia el usuario ni debe desmontar su espacio de trabajo.
   if(identity===next.user.id)return
   limpiarFotosPersonal()
   identity=next.user.id
   revision.current++
   setAuthorized(false);setRol(null);setPerfiles([])
   setTimeout(()=>{if(active&&identity===next.user.id)void loadAccesses()},0)
  }
  const avisoOAuth=errorOAuth();if(avisoOAuth){setError(avisoOAuth);setLoading(false);limpiarOAuth()}
  void client.auth.getSession().then(({data,error:e})=>{if(!active||eventReceived)return;if(e){setLoading(false);setError(avisoOAuth||'No pudimos recuperar tu sesión. Intenta iniciar sesión nuevamente.');return}receive(data.session)})
  const {data}=client.auth.onAuthStateChange((_event,next)=>{
   if(!active)return
   eventReceived=true
   receive(next)
  })
  const expired=()=>{reset();setError('La sesión expiró. Inicia sesión nuevamente.')}
  window.addEventListener('auth:expired',expired)
  return()=>{active=false;revision.current++;data.subscription.unsubscribe();window.removeEventListener('auth:expired',expired)}
 },[loadAccesses])
 const signIn=useCallback(async()=>{
  if(!supabase)return
  sessionStorage.removeItem('serna-rol');sessionStorage.removeItem('serna-sede');setError(null);setLoading(true)
  try{const {error:e}=await supabase.auth.signInWithOAuth({provider:'google',options:{redirectTo:`${window.location.origin}/`,queryParams:{prompt:'select_account'}}});if(e){setError('No se pudo abrir Google. Intenta nuevamente.');setLoading(false)}}catch{setError('No se pudo abrir Google. Revisa tu conexión.');setLoading(false)}
 },[])
 const signOut=useCallback(async()=>{
  if(!supabase)return
  revision.current++
  const {error:e}=await supabase.auth.signOut()
  if(e){setError('No se pudo cerrar la sesión. Intenta nuevamente.');return}
  sessionStorage.removeItem('serna-rol');sessionStorage.removeItem('serna-sede')
  setSession(null);setEmail(null);setRol(null);setPerfiles([]);setAuthorized(false);setError(null)
 },[])
 const entrar=useCallback(async(r:string,s:string)=>{
  if(!perfiles.some(p=>p.rol===r&&p.sedes.some(v=>v.id===s)))throw new Error('Acceso no disponible')
  // Validar el destino antes de cambiar el contexto global. La pantalla actual
  // permanece montada y un error no la devuelve al inicio.
  const actual=++revision.current
  const {data}=await api.get<SessionStatus>('/auth/session',{timeout:60000,headers:{'X-Rol':r,'X-Sede':s}})
  if(actual!==revision.current)throw new Error('La sesión cambió')
  if(!data.authorized||data.rol!==r)throw new Error('Acceso no disponible')
  sessionStorage.setItem('serna-rol',r);sessionStorage.setItem('serna-sede',s)
  setRol(r);setAuthorized(true);setError(null)
 },[perfiles])
 const value=useMemo(()=>({rol,loading,configured:supabaseConfigured,session,email,authorized,error,perfiles,signIn,signOut,entrar,reintentar:loadAccesses}),[rol,loading,session,email,authorized,error,perfiles,signIn,signOut,entrar,loadAccesses])
 return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
export function useAuth(){const c=useContext(AuthContext);if(!c)throw new Error('useAuth debe usarse dentro de AuthProvider');return c}
