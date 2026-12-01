// Short-lived private memory only. Scoped by user, role, branch and filters.
const entries=new Map<string,{at:number;value:unknown}>()
export function leerPersonal<T>(key:string):T|undefined {
 const item=entries.get(key)
 if(!item||Date.now()-item.at>30000){entries.delete(key);return undefined}
 return item.value as T
}
export function guardarPersonal(key:string,value:unknown){
 if(entries.size>=20)entries.delete(entries.keys().next().value!)
 entries.set(key,{at:Date.now(),value})
}
export function limpiarPersonal(){entries.clear()}
