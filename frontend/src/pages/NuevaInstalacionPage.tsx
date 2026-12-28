import { Archivos, comprimir } from '../components/Evidencias'
import AsignarGarantia from '../components/AsignarGarantia'
import { useEffect, useRef, useState } from 'react'
import api from '../services/api'
import InstalacionForm from '../components/InstalacionForm'
import { cop, mediosPago } from '../components/CobroResumen'
import type { RecepcionCliente } from './RecepcionesPage'
import './recepcion.css'
type Proceso = {
  garantia?: boolean
  id: number
  placa: string
  nombre: string
  revision: number
  pendientes: string[]
  cobro: { total_cop?: number; saldo_cop?: number; pagado_cop?: number }
}
function Abono({ p, actualizar }: { p: Proceso; actualizar: () => void }) {
  const [medio, setMedio] = useState('efectivo'),
    [monto, setMonto] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    lock = useRef(false)
  const [archivo, setArchivo] = useState<File>()
  async function guardar(e: React.FormEvent) {
    e.preventDefault()
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try {
      await api.put(`/instalaciones/operacion/${p.id}/pagos`, {
        revision: p.revision,
        comprobante:
          medio === 'transferencia' && archivo
            ? await comprimir(archivo)
            : undefined,
        pagos: [{ medio, monto_cop: Number(monto) }],
      })
      setMonto('')
      setArchivo(undefined)
      actualizar()
    } catch (e) {
      const d = (e as { detail?: unknown }).detail
      setError(
        typeof d === 'string'
          ? d
          : 'No se pudo registrar el pago. Actualiza antes de reintentar.',
      )
    } finally {
      setBusy(false)
      lock.current = false
    }
  }
  return (
    <details>
      <summary>Registrar pago</summary>
      <form onSubmit={(e) => void guardar(e)}>
        <select
          aria-label="Medio de pago"
          disabled={busy}
          value={medio}
          onChange={(e) => {
            setMedio(e.target.value)
            setArchivo(undefined)
          }}
        >
          {Object.entries(mediosPago).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <input
          placeholder="Valor recibido (COP)"
          aria-label="Valor recibido"
          required
          type="number"
          min="1"
          step="1"
          max={p.cobro.saldo_cop}
          value={monto}
          onChange={(e) => setMonto(e.target.value)}
          disabled={busy}
        />
        {medio === 'transferencia' && (
          <label>
            Comprobante opcional
            <input
              disabled={busy}
              type="file"
              accept="image/*"
              onChange={(e) => setArchivo(e.target.files?.[0])}
            />
          </label>
        )}
        <button disabled={busy}>Guardar pago recibido</button>
      </form>
      {error && <p role="alert">{error}</p>}
    </details>
  )
}
export default function NuevaInstalacionPage() {
  const [iniciada, setIniciada] = useState('')
  const destino = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (iniciada) destino.current?.scrollIntoView?.({ block: 'center' })
  }, [iniciada])
  const [lista, setLista] = useState<RecepcionCliente[]>([]),
    [procesos, setProcesos] = useState<Proceso[]>([]),
    [elegida, setElegida] = useState<RecepcionCliente | null>(null),
    [manual, setManual] = useState(false),
    [error, setError] = useState(''),
    [loading, setLoading] = useState(true),
    [rev, setRev] = useState(0),
    [pagina, setPagina] = useState(0),
    [paginaProceso, setPaginaProceso] = useState(0),
    [mas, setMas] = useState(false),
    [masProceso, setMasProceso] = useState(false)
  useEffect(() => {
    let vivo = true,
      ocupado = false
    async function cargar() {
      if (ocupado) return
      ocupado = true
      try {
        const [r, p] = await Promise.all([
          api.get('/recepcion/pendientes', { params: { offset: pagina * 20 } }),
          api.get('/instalaciones/operacion/en-proceso', {
            params: { offset: paginaProceso * 20 },
          }),
        ])
        if (vivo) {
          setLista(r.data.registros)
          setMas(r.data.hay_mas)
          setProcesos(p.data.registros)
          setMasProceso(p.data.hay_mas)
          setError('')
        }
      } catch {
        if (vivo) setError('No se pudo actualizar. Vuelve a intentar.')
      } finally {
        ocupado = false
        if (vivo) setLoading(false)
      }
    }
    setLoading(true)
    void cargar()
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void cargar()
    }, 5000)
    const foco = () => void cargar()
    window.addEventListener('focus', foco)
    return () => {
      vivo = false
      clearInterval(timer)
      window.removeEventListener('focus', foco)
    }
  }, [rev, pagina, paginaProceso])
  if (elegida?.datos.tipo === 'garantia')
    return (
      <AsignarGarantia
        id={elegida.id}
        datos={elegida.datos}
        onClose={() => {
          setElegida(null)
          setRev((n) => n + 1)
        }}
      />
    )
  if (elegida || manual)
    return (
      <InstalacionForm
        key={elegida?.id || 'manual'}
        recepcion={elegida || undefined}
        onIniciada={() => {
          setIniciada(elegida?.datos.placa || '')
          setElegida(null)
          setPaginaProceso(0)
          setPagina(0)
          setRev((n) => n + 1)
        }}
        onCancel={() => {
          setElegida(null)
          setManual(false)
          setPaginaProceso(0)
          setRev((n) => n + 1)
        }}
      />
    )
  return (
    <section className="intake">
      <div className="intake-row">
        <h2>Nueva instalación</h2>
        <button onClick={() => setManual(true)}>Registrar sin QR</button>
      </div>
      {error && (
        <p role="alert">
          {error}{' '}
          <button onClick={() => setRev((n) => n + 1)}>Actualizar</button>
        </p>
      )}
      <h3>Pendientes de completar</h3>
      {loading ? (
        <p role="status">Cargando…</p>
      ) : (
        !lista.length && !error && <p>Sin registros pendientes del QR.</p>
      )}
      {lista.map((r) => (
        <article key={r.id} className="intake-row">
          <div>
            <h3>{r.datos.placa}</h3>
            <p>
              {r.datos.nombre} ·{' '}
              {r.datos.tipo === 'garantia' ? 'Garantía' : r.datos.vehiculo}
              {r.datos.telefono && ' · ' + r.datos.telefono}
            </p>
          </div>
          <button
            onClick={() => {
              setIniciada('')
              setElegida(r)
            }}
          >
            Continuar con el registro
          </button>
        </article>
      ))}
      {(pagina > 0 || mas) && (
        <div className="intake-row">
          <button
            disabled={!pagina || loading}
            onClick={() => setPagina((p) => p - 1)}
          >
            Anterior
          </button>
          <button
            disabled={!mas || loading}
            onClick={() => setPagina((p) => p + 1)}
          >
            Siguiente
          </button>
        </div>
      )}
      <div className="intake-section" ref={destino}>
        <h3>En proceso</h3>
        {iniciada && <p role="status">Instalación de {iniciada} iniciada.</p>}
        {!loading && !procesos.length && !error && (
          <p>No hay instalaciones en proceso.</p>
        )}
        {procesos.map((p) => {
          const pagoPendiente = (p.cobro.saldo_cop || 0) > 0
          const ordenPendiente = p.pendientes.length > 0
          return (
            <article key={p.id}>
              <div className="intake-row">
                <div>
                  <h3>{p.placa}</h3>
                  <p>
                    {p.nombre} · SP{p.id}
                  </p>
                </div>
                <span>
                  {p.garantia
                    ? 'Garantía · sin cobro'
                    : pagoPendiente
                      ? 'Pago pendiente'
                      : 'Pago completo'}
                </span>
              </div>
              <p>
                {ordenPendiente
                  ? `Orden de servicio pendiente${p.pendientes[0]?.startsWith('Orden de servicio pendiente') ? '' : ': ' + p.pendientes.join(', ')}`
                  : 'Orden de servicio completa'}
              </p>
              {pagoPendiente && <p>Saldo: {cop(p.cobro.saldo_cop || 0)}</p>}
              <Archivos id={p.id} />
              {pagoPendiente && (
                <Abono
                  key={p.revision}
                  p={p}
                  actualizar={() => setRev((n) => n + 1)}
                />
              )}
            </article>
          )
        })}
        {(paginaProceso > 0 || masProceso) && (
          <div className="intake-row">
            <button
              disabled={!paginaProceso || loading}
              onClick={() => setPaginaProceso((p) => p - 1)}
            >
              Anterior
            </button>
            <button
              disabled={!masProceso || loading}
              onClick={() => setPaginaProceso((p) => p + 1)}
            >
              Siguiente
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
