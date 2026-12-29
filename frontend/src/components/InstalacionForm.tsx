import {FotosIngreso} from './Evidencias'
import './instalacionForm.css'
import type {RecepcionCliente} from '../pages/RecepcionesPage'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { CatalogosResponse } from '../types/catalogos'
import type {
  DetalleVidrioInput,
  Referido,
  RegistroInstalacionCreate,
  RegistroInstalacionPreview,
  RegistroInstalacionResult,
} from '../types/instalacion'
import CobroResumen, { mediosPago } from './CobroResumen'
import { instalacionesService } from '../services/instalaciones'
import api from '../services/api'
import { cobroEnVivo } from '../lib/cobroEnVivo'
import { motivoBloqueoGuardado } from '../lib/estadoGuardado'

function emptyDetalle(): DetalleVidrioInput {
  return {
    vidrio_id: '',
    panel: null,
    producto_solicitado: '',
    tecnologia_id: '',
    opacidad_id: '',
    instalador_id: '',
    pelicula_seguridad: false,
    pieza_id: '',
    material_sku: '',
  }
}
const skuDe = (d: DetalleVidrioInput) => d.tecnologia_id && d.opacidad_id ? `${d.tecnologia_id}:${d.opacidad_id}:${d.pelicula_seguridad ? 'pelicula_seguridad' : 'polarizado'}` : ''

function getErrorMessage(err: any): string {
  const detail = err?.response?.data?.detail ?? err?.detail
  if (typeof detail === 'string') return detail
  if (typeof detail?.message === 'string') return detail.message
  if (Array.isArray(detail)) {
    if (detail.some((item: any) => item.type === 'extra_forbidden')) return 'El servidor no reconoce los campos nuevos de este formulario. Actualiza el servidor y vuelve a generar el resumen. Tus datos siguen en pantalla.'
    return detail.map((item: any) => item.msg || JSON.stringify(item)).join('; ')
  }
  return err?.message || 'Error inesperado'
}

function formatearCOP(valor: number | null): string {
  if (valor === null) return 'Precio pendiente de definir'
  return new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 0,
  }).format(valor)
}

export default function InstalacionForm({ onCancel, recepcion, onIniciada }: { onIniciada?:()=>void; onCancel?: () => void; recepcion?: RecepcionCliente }) {
  const [catalogos, setCatalogos] = useState<CatalogosResponse | null>(null)
  const [cliente, setCliente] = useState({
    documento: recepcion?'RESERVADO':'',
    nombre: recepcion?.datos.nombre || '',
    telefono: recepcion?.datos.telefono || '',
    email: recepcion?.datos.email || '',
  })
  const [vehiculo, setVehiculo] = useState({
    placa: recepcion?.datos.placa || '',
    marca: recepcion?.datos.vehiculo || '',
    descripcion: '',
  })
  const [pagos, setPagos] = useState([{ medio: 'efectivo', monto: '' }])
  const [valorConfirmado,setValorConfirmado]=useState(false)
  const [totalAcordado,setTotalAcordado]=useState(String(recepcion?.datos.total_cop||''))
  const [tipoDescuento, setTipoDescuento] = useState<'ninguno' | 'referido' | 'agenda' | 'especial'>('ninguno')
  const [placaReferido, setPlacaReferido] = useState('')
  const [referido, setReferido] = useState<Referido | null>(null)
  const [consultandoReferido, setConsultandoReferido] = useState(false)
  const [motivoDescuento, setMotivoDescuento] = useState('')
  const [tipoFactura, setTipoFactura] = useState('normal')
  const [fecha, setFecha] = useState(()=>recepcion?new Date(Date.now()-5*3600000).toISOString().slice(0,16):'')
  const [retiroMaterial, setRetiroMaterial] = useState(false)
  const [observaciones, setObservaciones] = useState('')
  const [detalles, setDetalles] = useState<DetalleVidrioInput[]>([emptyDetalle()])
  const [loadingCatalogos, setLoadingCatalogos] = useState(true)
  const [loadingPreview, setLoadingPreview] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [preview, setPreview] = useState<RegistroInstalacionPreview | null>(null)
  const [guardando, setGuardando] = useState(false)
  const [resultado, setResultado] = useState<RegistroInstalacionResult | null>(null)
  const guardandoRef = useRef(false)

  const cobroTarifas = cobroEnVivo(detalles, catalogos?.tarifas, tipoDescuento, pagos.map(p => Number(p.monto || 0)))
  const pagadoActual=pagos.reduce((s,p)=>s+Number(p.monto||0),0)
  const cobroActual=recepcion?{completo:Number(totalAcordado)>0,subtotal:Number(totalAcordado),descuento:0,total:Number(totalAcordado),pagado:pagadoActual,saldo:Number(totalAcordado)-pagadoActual}:cobroTarifas
  useEffect(() => {
    let activo = true
    setReferido(null)
    if (tipoDescuento !== 'referido' || !placaReferido.trim()) { setConsultandoReferido(false); return }
    setConsultandoReferido(true)
    const timer = setTimeout(() => {
      api.get<Referido>(`/instalaciones/referidos/${encodeURIComponent(placaReferido.trim())}`)
        .then(r => { if (activo) setReferido(r.data) })
        .catch(() => { if (activo) setReferido({disponible:false, placa:placaReferido, motivo:'No se pudo verificar el referido. Revisa la conexión.'}) })
        .finally(() => { if (activo) setConsultandoReferido(false) })
    }, 400)
    return () => { activo = false; clearTimeout(timer) }
  }, [tipoDescuento, placaReferido])

  useEffect(() => {
    let activo = true

    const cargar = async () => {
      const [catalogosResult] = await Promise.allSettled([
        instalacionesService.getCatalogos(),
      ])

      if (!activo) return

      if (catalogosResult.status === 'fulfilled') {
        const data = catalogosResult.value
        setCatalogos(data)
        setDetalles([
          {
            vidrio_id: data.vidrios[0]?.id || '',
            producto_solicitado: recepcion?.datos.productos.length===1?recepcion.datos.productos[0]:'',
            panel: null,
            tecnologia_id: data.tecnologias[0]?.id || '',
            opacidad_id: data.opacidades[0]?.id || '',
            instalador_id: '',
          },
        ])
      } else {
        setError(getErrorMessage(catalogosResult.reason))
      }

      setLoadingCatalogos(false)
    }

    cargar()
    return () => {
      activo = false
    }
  }, [])

  const catalogosListos = Boolean(
    catalogos &&
      catalogos.vidrios.length &&
      catalogos.tecnologias.length &&
      catalogos.opacidades.length &&
      catalogos.tipos_factura.length,
  )
  const campoDeshabilitado = !catalogosListos || loadingPreview || guardando

  const panelesPara = (vidrioId: string): string[] =>
    catalogos?.vidrios.find((vidrio) => vidrio.id === vidrioId)?.paneles || []

  const limpiarResumen = () => {
    setPreview(null)
    setResultado(null)
  }

  const updateDetalle = (indice: number, patch: Partial<DetalleVidrioInput>) => {
    setDetalles((prev) =>
      prev.map((detalle, i) => {
        if (i !== indice) return detalle
        const next = { ...detalle, ...patch, ...(patch.vidrio_id ? {instalador_id: ''} : {}) }
        if (patch.producto_solicitado !== undefined) {
          const p = catalogos?.productos?.find(x => x.label === patch.producto_solicitado)
          // keep requested separate; do not force physical material
          if (!next.pieza_id && p?.tecnologia_id) next.tecnologia_id = p.tecnologia_id
          if (!next.pieza_id && p?.material) next.pelicula_seguridad = p.material === 'pelicula_seguridad'
        }
        if (patch.pieza_id !== undefined) {
          const pieza = catalogos?.piezas_exhibidas?.find(x => x.id === patch.pieza_id)
          if (pieza) {
            next.tecnologia_id = pieza.tecnologia_id
            next.opacidad_id = pieza.opacidad_id
            next.pelicula_seguridad = pieza.material === 'pelicula_seguridad'
            next.material_sku = pieza.sku
          } else {
            next.pieza_id = ''
            next.material_sku = ''
          }
        }
        return next
      }),
    )
    limpiarResumen()
  }

  const actualizarInstaladores = async () => {
    try { const data=await instalacionesService.getCatalogos();setCatalogos(data);limpiarResumen() }
    catch(e){setError(getErrorMessage(e))}
  }

  const agregarDetalle = () => {
    const primer = catalogos?.productos?.find(p => p.tecnologia_id) || null
    setDetalles((prev) => [
      ...prev,
      {
        vidrio_id: catalogos?.vidrios[0]?.id || '',
        panel: null,
        producto_solicitado: recepcion?(recepcion.datos.productos.length===1?recepcion.datos.productos[0]:''):primer?.label || '',
        tecnologia_id: primer?.tecnologia_id || catalogos?.tecnologias[0]?.id || '',
        opacidad_id: catalogos?.opacidades[0]?.id || '',
        instalador_id: '',
        pelicula_seguridad: primer?.material === 'pelicula_seguridad',
        pieza_id: '',
        material_sku: '',
      },
    ])
    limpiarResumen()
  }

  const buildPayload = (): RegistroInstalacionCreate => ({
    ...(recepcion?{recepcion_id:recepcion.id,total_acordado_cop:Number(totalAcordado)}:{}),
    cliente: {
      documento: cliente.documento,
      nombre: cliente.nombre,
      telefono: cliente.telefono || null,
      email: cliente.email || null,
    },
    vehiculo: {
      placa: vehiculo.placa,
      marca: vehiculo.marca,
      descripcion: vehiculo.descripcion || null,
    },
    tipo_factura: tipoFactura,
    tipo_descuento: tipoDescuento,
    referido_placa: tipoDescuento === 'referido' ? placaReferido : null,
    motivo_descuento: tipoDescuento === 'especial' ? motivoDescuento : null,
    pagos: recepcion ? [] : pagos.filter(p => Number(p.monto) > 0).map(p => ({ medio: p.medio, monto_cop: Number(p.monto) })),
    fecha: fecha ? new Date(fecha+'-05:00').toISOString() : null,
    retiro_material_anterior: retiroMaterial,
    observaciones: observaciones || null,
    estado: 'programado',
    iniciar_proceso: true,
    detalles: detalles.flatMap<DetalleVidrioInput>((detalle) => {
      const sku = detalle.material_sku || skuDe(detalle)
      const factura = detalle.producto_factura || detalle.producto_solicitado
      const comercial = catalogos?.productos?.find(p=>p.label===factura)
      const personalizado = sku?.startsWith('material-')
      const base = { ...detalle, producto_factura: factura || null,
        ...(personalizado ? {tecnologia_id: comercial?.tecnologia_id || '', opacidad_id: detalle.opacidad_factura_id || ''} : {}), producto_solicitado: detalle.producto_solicitado || null, pieza_id: detalle.pieza_id || null, material_sku: sku || null }
      return detalle.vidrio_id === 'cuatro_laterales'
        ? ['laterales_delanteros', 'laterales_traseros'].map(vidrio => ({ ...base, vidrio_id: vidrio, panel: null, grupo: 'cuatro_laterales' as const }))
        : [{ ...base, panel: detalle.panel || null, grupo: null }]
    }),
  })

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (guardandoRef.current || loadingPreview) return
    if (resultado) {
      setError('Esta instalación ya está guardada. Modifica el formulario para registrar otra.')
      return
    }
    setError(null)
    limpiarResumen()

    if (!catalogosListos) {
      setError('Los catálogos de la instalación no están disponibles.')
      return
    }

    const payload = buildPayload()

    setLoadingPreview(true)
    try {
      setPreview(await instalacionesService.preview(payload))
    } catch (err: any) {
      setError(getErrorMessage(err))
    } finally {
      setLoadingPreview(false)
    }
  }

  const handleGuardar = async () => {
    if (
      guardandoRef.current ||
      resultado ||
      Boolean(razonesGuardado)
    ) {
      return
    }
    guardandoRef.current = true
    setError(null)
    setGuardando(true)
    try {
      setResultado(await instalacionesService.registrar(buildPayload()))
      if(recepcion)(onIniciada??onCancel)?.()
    } catch (err: any) {
      setError(getErrorMessage(err))
    } finally {
      guardandoRef.current = false
      setGuardando(false)
    }
  }

  const razonesGuardado = recepcion&&!valorConfirmado ? "Confirma el valor de la instalación." : motivoBloqueoGuardado(preview, loadingPreview, guardando, Boolean(resultado))

  return (
    <div className={`installation-form bg-white shadow rounded-lg p-6${recepcion?' installation-form-qr':''}`}>
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
        <div>
          <h3 className="text-lg font-medium text-gray-900">Nueva instalación</h3>

        </div>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="self-start text-sm text-blue-700 hover:text-blue-900"
          >
            Cerrar
          </button>
        )}
      </div>

      {loadingCatalogos && (
        <div className="mt-4 p-3 bg-slate-50 border border-slate-200 rounded-md">
          <p className="text-sm text-slate-600">Cargando catálogos...</p>
        </div>
      )}

      {error && (
        <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-md">
          <p className="text-sm text-red-800">{error}</p>
        </div>
      )}

      <form onSubmit={handleSubmit} onChange={limpiarResumen} className="mt-6 space-y-6">
        {recepcion&&<section className="intake-client"><div className="intake-client-heading"><h3>{recepcion.datos.nombre}</h3><strong>{recepcion.datos.placa}</strong></div><dl>{[
          ['Vehículo',recepcion.datos.vehiculo],
          ['Celular',recepcion.datos.telefono||'No informado'],
          ['Productos',recepcion.datos.productos.join(', ')],['Valor informado',formatearCOP(recepcion.datos.total_cop)]
        ].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></section>}

        <fieldset disabled={loadingPreview || guardando} className="space-y-6">
        {!recepcion&&<>
        <section>
          <h4 className="text-sm font-semibold text-gray-900 mb-3">Propietario</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Documento</label>
              <input
                required
                readOnly={Boolean(recepcion)}
                value={cliente.documento}
                onChange={(e) => setCliente({ ...cliente, documento: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Nombre</label>
              <input
                required
                readOnly={Boolean(recepcion)}
                value={cliente.nombre}
                onChange={(e) => setCliente({ ...cliente, nombre: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Teléfono</label>
              <input
                readOnly={Boolean(recepcion)} placeholder={recepcion?'No informado':undefined} value={cliente.telefono}
                onChange={(e) => setCliente({ ...cliente, telefono: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Correo electrónico</label>
              <input
                type="email"
                readOnly={Boolean(recepcion)}
                value={cliente.email}
                onChange={(e) => setCliente({ ...cliente, email: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>

          </div>
        </section>

        <section className="border-t border-gray-200 pt-6">
          <h4 className="text-sm font-semibold text-gray-900 mb-3">Vehículo</h4>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Placa</label>
              <input
                required
                readOnly={Boolean(recepcion)}
                value={vehiculo.placa}
                onChange={(e) => setVehiculo({ ...vehiculo, placa: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Marca</label>
              <input
                required
                readOnly={Boolean(recepcion)}
                value={vehiculo.marca}
                onChange={(e) => setVehiculo({ ...vehiculo, marca: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Descripción</label>
              <input
                readOnly={Boolean(recepcion)} value={vehiculo.descripcion}
                onChange={(e) => setVehiculo({ ...vehiculo, descripcion: e.target.value })}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
          </div>
        </section>

        </>}
        <section className="border-t border-gray-200 pt-6 space-y-4">
          <h4 className="text-sm font-semibold text-gray-900">{recepcion?'Valor y factura':'Valor y pagos'}</h4>
          {recepcion&&<div className="intake-value"><label>Valor final (COP)<input aria-label="Valor final" type="number" min="1" max="1000000000" step="1" required value={totalAcordado} onChange={e=>{setTotalAcordado(e.target.value);setValorConfirmado(false);limpiarResumen()}}/></label><label className="intake-confirm"><input type="checkbox" required checked={valorConfirmado} onChange={e=>setValorConfirmado(e.target.checked)}/>Confirmo el valor de {formatearCOP(Number(totalAcordado))}</label></div>}

          {!recepcion&&<label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={tipoDescuento !== 'ninguno'} onChange={e => setTipoDescuento(e.target.checked ? 'referido' : 'ninguno')} />Aplicar descuento</label>}
          {tipoDescuento !== 'ninguno' && <div className="space-y-3">
            <label className="block text-sm">Tipo de descuento<select disabled={Boolean(recepcion)} value={tipoDescuento} onChange={e => setTipoDescuento(e.target.value as typeof tipoDescuento)} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2"><option value="referido">Referido · 5 %</option><option value="agenda">Agenda · 10 %</option><option value="especial">Fecha especial · 15 %</option></select></label>
            <p className="text-xs text-gray-500">Se aplica un solo descuento sobre el subtotal.</p>
            {tipoDescuento === 'referido' && <div>
              <label className="text-sm">Placa de quien refiere<input required maxLength={20} value={placaReferido} onChange={e => setPlacaReferido(e.target.value.toUpperCase())} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2" /></label>
              <p role="status" className="text-sm mt-2">{consultandoReferido ? 'Verificando placa…' : referido ? `${referido.nombre ? referido.nombre + ' · ' : ''}${referido.motivo}` : 'Ingresa una placa con una instalación previa de polarizado.'}</p>
              <p className="text-xs text-gray-500 mt-1">Un referido por cliente. Se consume al guardar la instalación, no al consultar.</p>
            </div>}
            {tipoDescuento === 'especial' && <label className="block text-sm">Ocasión de la promoción<input required maxLength={250} value={motivoDescuento} onChange={e => setMotivoDescuento(e.target.value)} placeholder="Ejemplo: Navidad" className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2" /></label>}
          </div>}
          {!recepcion&&<>
          <div className="rounded-lg border border-gray-300 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3" aria-live="polite">
            {!recepcion&&<div><p className="text-sm">Total de la instalación</p><strong>{formatearCOP(cobroActual.completo ? cobroActual.subtotal : null)}</strong></div>}
            {!recepcion&&<div><p className="text-sm">Descuento</p><strong>{formatearCOP(cobroActual.completo ? cobroActual.descuento : null)}</strong></div>}
            <div><p className="text-sm">Total a pagar</p><strong>{formatearCOP(cobroActual.completo ? cobroActual.total : null)}</strong></div>
            <div><p className="text-sm">Pagos registrados</p><strong>{formatearCOP(cobroActual.pagado)}</strong></div>
            <div><p className="text-sm">{cobroActual.saldo < 0 ? 'Exceso en pagos' : 'Falta por pagar'}</p><strong>{formatearCOP(cobroActual.completo ? Math.abs(cobroActual.saldo) : null)}</strong></div>
          </div>
          {tipoDescuento === 'referido' && !referido?.disponible && <p className="text-xs text-gray-500">El total con 5 % está sujeto a validar el referido al guardar.</p>}
          {pagos.map((p, i) => <div key={i} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="text-sm">Medio de pago<select value={p.medio} onChange={e => setPagos(prev => prev.map((v, n) => n === i ? { ...v, medio: e.target.value } : v))} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2">{Object.entries(mediosPago).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
            <label className="text-sm">Monto en COP<input type="number" min="0" max="1000000000" step="1" value={p.monto} onChange={e => setPagos(prev => prev.map((v, n) => n === i ? { ...v, monto: e.target.value } : v))} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2" /></label>
            <button type="button" disabled={pagos.length === 1} onClick={() => { setPagos(prev => prev.filter((_, n) => n !== i)); limpiarResumen() }} className="text-sm text-red-800 disabled:opacity-50">Quitar pago</button>
          </div>)}
          <button type="button" disabled={pagos.length >= 20} onClick={() => { setPagos(prev => [...prev, { medio: 'transferencia', monto: '' }]); limpiarResumen() }} className="text-sm text-blue-700">+ Agregar medio de pago</button></>}
            <div>
              <label className="block text-sm font-medium text-gray-700">Tipo de factura</label>
              <select
                required
                disabled={campoDeshabilitado}
                value={tipoFactura}
                onChange={(e) => setTipoFactura(e.target.value)}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border disabled:bg-gray-100"
              >
                <option value="">Seleccionar tipo</option>
                {catalogos?.tipos_factura.map((tipo) => (
                  <option key={tipo.id} value={tipo.id}>{tipo.label}</option>
                ))}
              </select>
            </div>
          <p className="text-xs text-gray-500">La factura electrónica se emite en Siigo.</p>
        </section>

        <section className="border-t border-gray-200 pt-6">
          <div className="flex items-center justify-between gap-3 mb-3">
            <div>
              <h4 className="text-sm font-semibold text-gray-900">Vidrios y material real</h4>
              <p className="text-xs text-gray-500 mt-1">Elige la pieza exhibida que se usará en cada vidrio.</p>
            </div>
            <div className="flex gap-3">
              <button type="button" className="text-sm text-blue-700 disabled:text-gray-400" disabled={loadingPreview||guardando} onClick={()=>void actualizarInstaladores()}>Actualizar</button>
              <button type="button" onClick={agregarDetalle} disabled={campoDeshabilitado} className="text-sm text-blue-700 hover:text-blue-900 disabled:text-gray-400">+ Agregar vidrio</button>
            </div>
          </div>
          <div className="space-y-3">
            {detalles.map((detalle, indice) => {
              const paneles = panelesPara(detalle.vidrio_id)
              const productoSel = catalogos?.productos?.find(p => p.label === (detalle.producto_factura || detalle.producto_solicitado))
              const precioPendiente = productoSel && !productoSel.tarifable
              return (
                <article key={indice} className="rounded-xl border border-gray-200 p-4 bg-transparent">
                  <div className="flex items-center justify-between gap-3 mb-3">
                    <p className="text-sm font-medium text-gray-900">Vidrio {indice + 1}</p>
                    <button type="button" disabled={detalles.length === 1 || campoDeshabilitado} onClick={() => { setDetalles((prev) => prev.filter((_, i) => i !== indice)); limpiarResumen() }} className="text-sm text-red-700 disabled:text-gray-300">Quitar</button>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <label className="text-sm">Vidrio
                      <select required disabled={campoDeshabilitado} value={detalle.vidrio_id} onChange={(e) => updateDetalle(indice, { vidrio_id: e.target.value, panel: null })} className="mt-1 block w-full rounded-md border-gray-300 px-3 py-2 border disabled:bg-gray-100">
                        <option value="">Seleccionar</option>
                        <option value="cuatro_laterales">Cuatro laterales</option>
                        {catalogos?.vidrios.map((vidrio) => <option key={vidrio.id} value={vidrio.id}>{vidrio.label}</option>)}
                      </select>
                    </label>
                    <label className="text-sm">{recepcion ? "Tecnología del QR" : "Tecnología de factura"}
                      <select required={!!recepcion} disabled={campoDeshabilitado} value={detalle.producto_solicitado || ''} onChange={(e) => updateDetalle(indice, { producto_solicitado: e.target.value })} className="mt-1 block w-full rounded-md border-gray-300 px-3 py-2 border disabled:bg-gray-100">
                        <option value="">Seleccionar tecnología</option>
                        {catalogos?.productos?.filter(p=>!recepcion||recepcion.datos.productos.includes(p.label)).map((p) => <option key={p.id} value={p.label}>{p.label}</option>)}
                      </select>
                    </label>
                    {recepcion && <label className="text-sm">Tecnología de factura
                      <select required disabled={campoDeshabilitado} className="mt-1 block w-full rounded-md border px-3 py-2"
                        value={detalle.producto_factura ?? 'mantener'}
                        onChange={e=>updateDetalle(indice,{producto_factura:e.target.value==='mantener'?null:e.target.value})}>
                        <option value="mantener">Mantener tecnología</option>
                        <optgroup label="Cambiar tecnología">
                          {catalogos?.productos?.filter(p=>p.label!==detalle.producto_solicitado).map(p=><option key={p.id} value={p.label}>{p.label}</option>)}
                        </optgroup>
                      </select>
                    </label>}
                    <label className="text-sm">Opacidad de factura
                      <select required disabled={campoDeshabilitado} className="mt-1 block w-full rounded-md border px-3 py-2"
                        value={detalle.opacidad_factura_id || ''} onChange={e=>updateDetalle(indice,{opacidad_factura_id:e.target.value})}>
                        <option value="">Seleccionar</option>
                        {catalogos?.opacidades.map(o=><option key={o.id} value={o.id}>{o.label}</option>)}
                      </select>
                    </label>
                    {paneles.length > 0 && <label className="text-sm">Panel
                      <select required disabled={campoDeshabilitado} value={detalle.panel || ''} onChange={(e) => updateDetalle(indice, { panel: e.target.value || null })} className="mt-1 block w-full rounded-md border-gray-300 px-3 py-2 border disabled:bg-gray-100">
                        <option value="">Seleccionar</option>
                        {paneles.map((panel) => <option key={panel} value={panel}>{panel}</option>)}
                      </select>
                    </label>}
                    <label className="text-sm md:col-span-2">Pieza de inventario
                      <select required disabled={campoDeshabilitado} value={detalle.pieza_id || ''} onChange={(e) => updateDetalle(indice, { pieza_id: e.target.value })} className="mt-1 block w-full rounded-md border-gray-300 px-3 py-2 border disabled:bg-gray-100">
                        <option value="">Seleccionar pieza exhibida</option>
                        {(catalogos?.piezas_exhibidas || []).map((p) => <option key={p.id} value={p.id}>{p.etiqueta}</option>)}
                      </select>
                    </label>
                    <div className="text-sm">
                      <p className="text-gray-500">Tecnología real</p>
                      <p className="mt-1 px-3 py-2 border border-gray-200 rounded-md bg-gray-50 min-h-[42px]">{!detalle.pieza_id ? "Por elegir" : (catalogos?.tecnologias||[]).find(t=>t.id===detalle.tecnologia_id)?.label || detalle.tecnologia_id}</p>
                    </div>
                    <div className="text-sm">
                      <p className="text-gray-500">Opacidad real</p>
                      <p className="mt-1 px-3 py-2 border border-gray-200 rounded-md bg-gray-50 min-h-[42px]">{detalle.pieza_id && detalle.opacidad_id ? `${detalle.opacidad_id}%` : 'Se define con el material'}</p>
                    </div>
                    {['cuatro_laterales', 'laterales_delanteros', 'laterales_traseros'].includes(detalle.vidrio_id) && <label className="text-sm">Película de seguridad
                      <select value={detalle.pelicula_seguridad ? 'si' : 'no'} disabled={!!detalle.pieza_id || campoDeshabilitado} onChange={e => updateDetalle(indice, { pelicula_seguridad: e.target.value === 'si' })} className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 disabled:bg-gray-100">
                        <option value="no">Sin película de seguridad</option>
                        <option value="si">Con película de seguridad</option>
                      </select>
                    </label>}
                    {(['ancho_cm','largo_cm'] as const).map(campo=>{
                      const pieza = catalogos?.piezas_exhibidas?.find(p=>p.id===detalle.pieza_id)
                      const ancho = campo==='ancho_cm'
                      return <label key={campo} className="text-sm">{ancho?'Ancho':'Largo'} por vidrio (cm)
                        <input type="number" name={campo} required disabled={campoDeshabilitado}
                          min={ancho?0.1:1} step={ancho?0.1:1} max={ancho?(pieza?.ancho_mm || 5000)/10:pieza?.saldo_cm ?? 100000}
                          className="mt-1 block w-full rounded-md border px-3 py-2" value={detalle[campo] ?? ''}
                          onChange={e=>updateDetalle(indice,{[campo]:e.target.value?Number(e.target.value):undefined})}/>
                      </label>
                    })}
                    <label className="text-sm">Instalador
                      <select onFocus={()=>void actualizarInstaladores()} required disabled={campoDeshabilitado} value={detalle.instalador_id} onChange={(e) => updateDetalle(indice, { instalador_id: e.target.value })} className="mt-1 block w-full rounded-md border-gray-300 px-3 py-2 border disabled:bg-gray-100">
                        <option value="">Seleccionar</option>
                        {catalogos?.instaladores.filter(i=>i.vidrios?.includes(detalle.vidrio_id)).map((instalador) => <option key={instalador.id} value={instalador.id}>{instalador.label}</option>)}
                      </select>
                    </label>
                  </div>
                  <div className="mt-2 text-xs text-gray-500 space-y-1">
                    {precioPendiente && <p>Producto solicitado sin tarifa automática; confirma el valor final.</p>}
                    {!((catalogos?.piezas_exhibidas||[]).length) && <p>No hay material exhibido disponible en esta sede. <a className="text-blue-700 underline" href="/inventario">Ir a Inventario</a></p>}
                    {detalle.pieza_id && (catalogos?.piezas_exhibidas||[]).find(p=>p.id===detalle.pieza_id)?.saldo_cm == null && <p>Pieza con saldo desconocido.</p>}
                  </div>
                </article>
              )
            })}
          </div>
        </section>
        <section className="border-t border-gray-200 pt-6">
          <h4 className="text-sm font-semibold text-gray-900 mb-3">Recepción del vehículo</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Fecha y hora de instalación</label>
              <input
                type="datetime-local"
                required={Boolean(recepcion)}
                value={fecha}
                onChange={(e) => {
                  setFecha(e.target.value)
                  limpiarResumen()
                }}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              />
            </div>
            <div className="flex items-end">
              <label className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  checked={retiroMaterial}
                  onChange={(e) => {
                    setRetiroMaterial(e.target.checked)
                    limpiarResumen()
                  }}
                  className="rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                />
                <span className="text-sm font-medium text-gray-700">Retiro de material anterior</span>
              </label>
            </div>
          </div>
          <div className="mt-4">
            <label className="block text-sm font-medium text-gray-700">Estado del vehículo al recibirlo</label>
            <textarea aria-label="Estado del vehículo al recibirlo" placeholder="Rayones, golpes u otros detalles"
              rows={3}
              value={observaciones}
              onChange={(e) => {
                setObservaciones(e.target.value)
                limpiarResumen()
              }}
              className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
            />
          </div>
          {recepcion&&<FotosIngreso id={recepcion.id}/>}
        </section>


        <div className="flex flex-col sm:flex-row gap-3 border-t border-gray-200 pt-6">
          <button
            type="submit"
            disabled={campoDeshabilitado || Boolean(resultado)}
            className="inline-flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-700 hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-600 disabled:opacity-50"
          >
            {loadingPreview ? 'Generando resumen...' : 'Generar resumen'}
          </button>
          <button
            type="button"
            onClick={handleGuardar}
            disabled={Boolean(razonesGuardado)}
            title={razonesGuardado || 'Guardar instalación'}
            aria-describedby="estado-guardado"
            className="inline-flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-green-700 hover:bg-green-800 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-600 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {guardando ? 'Guardando...' : resultado ? 'Guardado' : recepcion?'Iniciar instalación':'Guardar instalación'}
          </button>
        </div>
        <p id="estado-guardado" role="status" className="text-sm text-slate-600">
          {razonesGuardado || 'Resumen validado. Puedes guardar la instalación.'}
        </p>
        {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
        </fieldset>
      </form>

      {preview && (
        <details className="mt-6 border-t border-gray-200 pt-6">
          <summary>Ver resumen de la instalación</summary>
          {recepcion&&detalles.map((d,i)=><p key={i}>Vidrio {i+1} · QR: {d.producto_solicitado} · Factura: {d.producto_factura || d.producto_solicitado} {d.opacidad_factura_id}% · {d.ancho_cm} × {d.largo_cm} cm por vidrio · Material: {catalogos?.piezas_exhibidas?.find(x=>x.id===d.pieza_id)?.etiqueta}</p>)}
          <p className="text-sm text-gray-600 mt-1">Vista previa generada; no se guardó información.</p>

          <dl className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="font-medium text-gray-700">Cliente</dt>
              <dd className="text-gray-900">{preview.cliente.nombre}</dd>
            </div>
            <div>
              <dt className="font-medium text-gray-700">Vehículo</dt>
              <dd className="text-gray-900">{preview.vehiculo.placa} - {preview.vehiculo.marca}</dd>
            </div>
            <div>
              <dt className="font-medium text-gray-700">Tipo de factura</dt>
              <dd className="text-gray-900">{preview.tipo_factura}</dd>
            </div>
            <div>
              <dt className="font-medium text-gray-700">Vidrios</dt>
              <dd className="text-gray-900">{preview.cantidad_vidrios}</dd>
            </div>
          </dl>

          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Vidrio</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Panel</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Material real</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Opacidad</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Instalador</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {preview.detalles.map((detalle, indice) => (
                  <tr key={indice}>
                    <td className="px-3 py-2">{detalle.vidrio}</td>
                    <td className="px-3 py-2">{detalle.panel || '-'}</td>
                    <td className="px-3 py-2">{detalle.tecnologia}</td>
                    <td className="px-3 py-2">{detalle.opacidad}</td>
                    <td className="px-3 py-2">{detalle.instalador}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-4">
            <h4 className="text-sm font-semibold text-gray-900">Desglose de precios</h4>
            <table className="mt-2 min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Concepto</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Detalle</th>
                  <th className="px-3 py-2 text-left font-medium text-gray-600">Importe</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {preview.desglose.conceptos.map((concepto, indice) => (
                  <tr key={indice}>
                    <td className="px-3 py-2">{concepto.concepto}</td>
                    <td className="px-3 py-2">{concepto.detalle}</td>
                    <td className="px-3 py-2">{formatearCOP(concepto.importe_cop)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-sm font-semibold text-gray-900">
              {preview.desglose.total_cop === null
                ? preview.desglose.etiqueta_total
                : `${preview.desglose.etiqueta_total}: ${formatearCOP(preview.desglose.total_cop)}`}
            </p>
            <p className="mt-1 text-xs text-gray-500">
            </p>
          </div>

          <CobroResumen desglose={preview.desglose} />
          <div className="mt-4 p-3 bg-slate-50 border border-slate-200 rounded-md text-sm text-slate-700">
            <p>Tecnologías: {preview.tecnologias_utilizadas.join(', ')}</p>
            <p>
              Guardado:{' '}
              {razonesGuardado || 'habilitado'}
            </p>
          </div>
        </details>
      )}

      {resultado && (
        <div className="mt-6 p-4 bg-green-50 border border-green-200 rounded-md text-sm text-green-900">
          <p className="font-semibold">Instalación guardada correctamente.</p>
          <p>
            En proceso · SP{resultado.instalacion_id} · Vidrios guardados:{' '}
            {resultado.detalles_guardados}
          </p>
          <p>
            Cliente {resultado.cliente_reutilizado ? 'reutilizado' : 'creado'} · Vehículo{' '}
            {resultado.vehiculo_reutilizado ? 'reutilizado' : 'creado'}.
          </p>
        </div>
      )}
    </div>
  )
}
