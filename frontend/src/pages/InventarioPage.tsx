import { useEffect, useRef, useState } from 'react'
import { Envios } from './Operacion'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'
import './inventario.css'
type Material = {
  sku: string
  tecnologia: string
  opacidad_id: string
  material: string
  consumido_m: number
}
type Pieza = {
  id: string
  ingreso_id: string
  sku: string
  caja: number
  parte: number
  ancho_mm: number
  inicial_cm: number | null
  saldo_cm: number | null
  estado: string
  revision: number
}
type Ingreso = {
  id: string
  created_at: string
  datos: {
    marca?: string
    referencia_caja?: string
    tipo: string
    cantidad: number
    ancho_m: string
    largo_m: string | null
    partes: string[]
  }
}
type Evento = {
  id: string
  tipo: string
  cantidad_cm: number
  por: string
  created_at: string
  datos: { motivo?: string }
}
const medida = (cm: number | null) =>
  cm === null
    ? 'Saldo desconocido'
    : new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 }).format(
        cm / 100,
      ) + ' m'
function errorDe(e: unknown) {
  const d = (e as { detail?: unknown }).detail
  return typeof d === 'string' ? d : 'Revisa las medidas y vuelve a intentarlo.'
}
function ExhibirCaja({
  piezas,
  actualizar,
}: {
  piezas: Pieza[]
  actualizar: () => void
}) {
  const [seleccion, setSeleccion] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const disponibles = piezas.filter(
    (p) => p.estado === 'bodega' && p.saldo_cm !== 0,
  )
  if (!disponibles.length) return null
  const completa = piezas.length === 1
  const elegidas = completa
    ? disponibles
    : disponibles.filter((p) => seleccion.includes(p.id))
  async function exhibir() {
    if (busy || !elegidas.length) return
    setBusy(true)
    try {
      await api.post(
        '/inventario/cajas/exhibir',
        elegidas.map(({ id, revision }) => ({ id, revision })),
      )
      actualizar()
    } catch (e) {
      setError(errorDe(e))
      setBusy(false)
    }
  }
  return (
    <section className="stock-display">
      {completa ? (
        <span>Rollo completo · {medida(disponibles[0].saldo_cm)}</span>
      ) : (
        <fieldset disabled={busy}>
          <legend>Selecciona las partes que vas a exhibir</legend>
          {disponibles.map((p) => (
            <label key={p.id}>
              <input
                type="checkbox"
                checked={seleccion.includes(p.id)}
                onChange={(e) =>
                  setSeleccion(
                    e.target.checked
                      ? [...seleccion, p.id]
                      : seleccion.filter((id) => id !== p.id),
                  )
                }
              />
              Parte {p.parte} · {p.ancho_mm / 10} cm × {medida(p.saldo_cm)}
            </label>
          ))}
        </fieldset>
      )}
      <button
        disabled={busy || !elegidas.length}
        onClick={() => void exhibir()}
      >
        {busy
          ? 'Exhibiendo…'
          : completa
            ? 'Exhibir rollo completo'
            : elegidas.length === 1
              ? 'Exhibir 1 parte'
              : elegidas.length
                ? 'Exhibir ' + elegidas.length + ' partes'
                : 'Exhibir selección'}
      </button>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

function Parte({
  p,
  admin,
  actualizar,
}: {
  p: Pieza
  admin: boolean
  actualizar: () => void
}) {
  const [hist, setHist] = useState<Evento[] | null>(null),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [accion, setAccion] = useState(''),
    [valor, setValor] = useState(''),
    [motivo, setMotivo] = useState('')
  const lock = useRef(false)
  async function guardar(tipo: string) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try {
      await api.put('/inventario/cajas/' + p.id, {
        revision: p.revision,
        tipo,
        ...(tipo !== 'exhibir' ? { metros: valor } : {}),
        motivo,
      })
      setAccion('')
      setHist(null)
      actualizar()
    } catch (e) {
      setError(errorDe(e))
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  return (
    <div className="stock-piece">
      <header>
        <div>
          <strong>
            Parte {p.parte} · {p.ancho_mm / 1000} m de ancho
          </strong>
          <small>
            {p.estado === 'bodega' ? 'En bodega' : 'Exhibida'} ·{' '}
            {p.id.slice(0, 8)}
          </small>
        </div>
        <b>{medida(p.saldo_cm)}</b>
      </header>
      {admin && (
        <div className="stock-actions">
          {p.estado !== 'bodega' && (
            <button
              onClick={() => {
                setAccion('consumo')
                setValor('')
                setMotivo('')
              }}
            >
              Registrar consumo
            </button>
          )}
          <button
            onClick={() => {
              setAccion('correccion')
              setValor(p.saldo_cm === null ? '' : String(p.saldo_cm / 100))
              setMotivo('')
            }}
          >
            Corregir largo
          </button>
        </div>
      )}
      {accion && (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            void guardar(accion)
          }}
        >
          <label>
            {accion === 'consumo' ? 'Metros utilizados' : 'Largo restante (m)'}
            <input
              type="number"
              step="0.01"
              min={accion === 'consumo' ? '0.01' : '0'}
              max="1000"
              value={valor}
              required
              onChange={(e) => setValor(e.target.value)}
            />
          </label>
          <label>
            Motivo
            <input
              required={accion === 'correccion'}
              maxLength={300}
              value={motivo}
              onChange={(e) => setMotivo(e.target.value)}
            />
          </label>
          <button disabled={busy}>Guardar</button>
          <button type="button" onClick={() => setAccion('')}>
            Cancelar
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      <details
        onToggle={(e) => {
          if (e.currentTarget.open && !hist)
            api
              .get('/inventario/cajas/' + p.id + '/historial')
              .then((r) => setHist(r.data))
              .catch(() => setError('No se pudo cargar el historial.'))
        }}
      >
        <summary>Ver movimientos</summary>
        {hist?.map((h) => (
          <p key={h.id}>
            {new Date(h.created_at).toLocaleDateString('es-CO', {
              timeZone: 'America/Bogota',
            })}{' '}
            ·{' '}
            {{
              ingreso: 'Ingreso',
              exhibir: 'Salida de bodega a uso',
              consumo: 'Consumo',
              correccion: 'Corrección de largo',
            }[h.tipo] || h.tipo}
            {h.cantidad_cm !== 0 ? ' · ' + medida(h.cantidad_cm) : ''}
            <small>
              {h.por}
              {h.datos.motivo ? ' · ' + h.datos.motivo : ''}
            </small>
          </p>
        ))}
      </details>
    </div>
  )
}
export default function InventarioPage() {
  const [exhibidas, setExhibidas] = useState<number[]>([])
  const [familia, setFamilia] = useState(''),
    [tecnologia, setTecnologia] = useState('')
  const { rol } = useAuth(),
    admin = rol === 'administrador'
  const [materiales, setMateriales] = useState<Material[]>([]),
    [piezas, setPiezas] = useState<Pieza[]>([]),
    [ingresos, setIngresos] = useState<Ingreso[]>([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(''),
    [rev, setRev] = useState(0),
    [nuevo, setNuevo] = useState(false),
    [busy, setBusy] = useState(false),
    [sku, setSku] = useState(''),
    [tipo, setTipo] = useState('entero'),
    [ancho, setAncho] = useState('1.50'),
    [partes, setPartes] = useState(['0.50', '0.50', '0.50']),
    [abierto, setAbierto] = useState(false),
    [filtro, setFiltro] = useState('')
  const clave = useRef(crypto.randomUUID()),
    lock = useRef(false)
  useEffect(() => {
    let vivo = true
    setLoading(true)
    setError('')
    Promise.all([api.get('/inventario/'), api.get('/inventario/cajas')])
      .then(([m, c]) => {
        if (vivo) {
          setMateriales(m.data.items)
          setPiezas(c.data.piezas)
          setIngresos(c.data.ingresos)
        }
      })
      .catch(() => {
        if (vivo)
          setError(
            'No se pudo cargar el inventario. Actualiza para intentar otra vez.',
          )
      })
      .finally(() => {
        if (vivo) setLoading(false)
      })
    return () => {
      vivo = false
    }
  }, [rev])
  async function ingresar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    const f = new FormData(e.currentTarget)
    try {
      let elegido = sku
      if (sku === 'nuevo') {
        const r = await api.post('/inventario/cajas/catalogo', {
          nombre: f.get('nombre'),
          opacidad: Number(f.get('opacidad')),
          material: f.get('material'),
        })
        elegido = r.data.sku
      }
      await api.post(admin ? '/inventario/cajas' : '/operacion/envios', {
        id: clave.current,
        sku: elegido,
        ...(admin
          ? {
              marca: String(f.get('marca')).trim(),
              referencia_caja: String(f.get('referencia')).trim(),
            }
          : {}),
        cantidad: Number(f.get('cantidad')),
        ancho_m: ancho,
        ...(admin
          ? {
              tipo,
              partes: tipo === 'entero' ? [ancho] : partes,
              largo_m: f.get('largo') || null,
              abierto,
              partes_exhibidas: abierto
                ? tipo === 'entero'
                  ? [1]
                  : exhibidas.filter((i) => i <= partes.length)
                : [],
            }
          : {}),
      })
      clave.current = crypto.randomUUID()
      setNuevo(false)
      setRev((n) => n + 1)
    } catch (e) {
      setError(errorDe(e))
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  const disponibles = materiales.filter((m) => m.material === familia)
  const nombre = (sku: string) => {
    const m = materiales.find((m) => m.sku === sku)
    if (!m) return sku
    const label =
      sku.startsWith('high_definition_premium:') &&
      m.material === 'pelicula_seguridad'
        ? 'Seguridad HD'
        : m.tecnologia
    const tipo = m.material === 'polarizado' ? 'Polarizado' : 'Seguridad'
    return [
      label,
      m.opacidad_id + ' %',
      label.toLowerCase().includes(tipo.toLowerCase()) ? '' : tipo,
    ]
      .filter(Boolean)
      .join(' · ')
  }
  const [vista, elegirVista] = useState<'bodega' | 'exhibido' | 'agotado'>(
    'bodega',
  )
  const cajas = new Map<string, Pieza[]>()
  const porIngreso = new Map(ingresos.map((i) => [i.id, i]))
  for (const pieza of piezas) {
    if (filtro && pieza.sku !== filtro) continue
    const clave = pieza.ingreso_id + '-' + pieza.caja
    if (!cajas.has(clave)) cajas.set(clave, [])
    cajas.get(clave)!.push(pieza)
  }
  const grupos = new Map<
    string,
    { clave: string; todas: Pieza[]; visibles: Pieza[] }[]
  >()
  let bodega = 0,
    exhibido = 0,
    agotado = 0
  for (const [clave, todas] of cajas) {
    const almacenadas = todas.filter(
      (p) => p.estado === 'bodega' && p.saldo_cm !== 0,
    )
    const activas = todas.filter(
      (p) => ['exhibido', 'exhibida'].includes(p.estado) && p.saldo_cm !== 0,
    )
    const vacias = todas.filter((p) => p.saldo_cm === 0)
    if (almacenadas.length) bodega++
    exhibido += activas.length
    agotado += vacias.length
    const visibles =
      vista === 'bodega' ? almacenadas : vista === 'exhibido' ? activas : vacias
    if (!visibles.length) continue
    const sku = todas[0].sku
    if (!grupos.has(sku)) grupos.set(sku, [])
    grupos.get(sku)!.push({ clave, todas, visibles })
  }
  const actualizar = () => setRev((n) => n + 1)
  return (
    <section className="stock">
      <header className="stock-heading">
        <h2>Inventario</h2>
        <div>
          {(admin || rol === 'gerencia') && (
            <button onClick={() => setNuevo(!nuevo)}>
              {nuevo ? 'Cerrar' : admin ? 'Ingresar caja' : 'Enviar rollos'}
            </button>
          )}
          <button disabled={loading} onClick={() => setRev((n) => n + 1)}>
            Actualizar
          </button>
        </div>
      </header>
      <Envios
        key={rev}
        admin={admin}
        nombre={nombre}
        actualizar={() => setRev((n) => n + 1)}
      />
      {nuevo && (
        <form className="stock-entry" onSubmit={(e) => void ingresar(e)}>
          <h3>{admin ? 'Ingreso de material' : 'Envío a la sede'}</h3>
          <fieldset disabled={busy}>
            {admin ? (
              <>
                <label>
                  Referencia de caja
                  <input
                    name="referencia"
                    placeholder="Ej. C-01"
                    required
                    maxLength={50}
                    pattern=".*\S.*"
                  />
                </label>
                <label>
                  Marca
                  <input
                    name="marca"
                    required
                    maxLength={60}
                    pattern=".*\S.*"
                  />
                </label>
                <label>
                  Material
                  <select
                    required
                    value={familia}
                    onChange={(e) => {
                      setFamilia(e.target.value)
                      setTecnologia('')
                      setSku(e.target.value === 'nuevo' ? 'nuevo' : '')
                    }}
                  >
                    <option value="">Seleccionar</option>
                    <option value="polarizado">Polarizado</option>
                    <option value="pelicula_seguridad">
                      Película de seguridad
                    </option>
                    <option value="nuevo">Agregar tecnología a la sede</option>
                  </select>
                </label>
                {familia !== 'nuevo' && (
                  <>
                    <label>
                      Tecnología de la sede
                      <select
                        required
                        disabled={!familia}
                        value={tecnologia}
                        onChange={(e) => {
                          setTecnologia(e.target.value)
                          setSku('')
                        }}
                      >
                        <option value="">Seleccionar</option>
                        {Array.from(
                          new Set(disponibles.map((m) => m.tecnologia)),
                        )
                          .sort()
                          .map((t) => (
                            <option key={t}>{t}</option>
                          ))}
                      </select>
                    </label>
                    <label>
                      Opacidad
                      <select
                        required
                        disabled={!tecnologia}
                        value={sku}
                        onChange={(e) => setSku(e.target.value)}
                      >
                        <option value="">Seleccionar</option>
                        {disponibles
                          .filter((m) => m.tecnologia === tecnologia)
                          .sort(
                            (a, b) =>
                              Number(a.opacidad_id) - Number(b.opacidad_id),
                          )
                          .map((m) => (
                            <option key={m.sku} value={m.sku}>
                              {m.opacidad_id} %
                            </option>
                          ))}
                      </select>
                    </label>
                  </>
                )}
              </>
            ) : (
              <label>
                Material
                <select
                  required
                  value={sku}
                  onChange={(e) => setSku(e.target.value)}
                >
                  <option value="">Seleccionar</option>
                  {materiales.map((m) => (
                    <option key={m.sku} value={m.sku}>
                      {nombre(m.sku)}
                    </option>
                  ))}
                  <option value="nuevo">Agregar material al catálogo</option>
                </select>
              </label>
            )}
            {sku === 'nuevo' && (
              <>
                <label>
                  Nombre
                  <input name="nombre" required minLength={2} maxLength={80} />
                </label>
                <label>
                  Opacidad (%)
                  <input
                    name="opacidad"
                    type="number"
                    min="0"
                    max="100"
                    required
                  />
                </label>
                <label>
                  Tipo de material
                  <select name="material">
                    <option value="polarizado">Polarizado</option>
                    <option value="pelicula_seguridad">
                      Película de seguridad
                    </option>
                  </select>
                </label>
              </>
            )}
            <label>
              Cantidad de cajas
              <input
                name="cantidad"
                type="number"
                min="1"
                max="100"
                defaultValue="1"
                required
              />
            </label>
            <label>
              Ancho de la caja (m)
              <input
                type="number"
                step="0.001"
                min="0.001"
                max="5"
                required
                value={ancho}
                onChange={(e) => setAncho(e.target.value)}
              />
            </label>
            {admin && (
              <>
                <label>
                  Presentación
                  <select
                    value={tipo}
                    onChange={(e) => setTipo(e.target.value)}
                  >
                    <option value="entero">Entero</option>
                    <option value="partido">Partido</option>
                  </select>
                </label>
                {tipo === 'partido' && (
                  <>
                    <label>
                      Número de partes
                      <input
                        type="number"
                        min="2"
                        max="12"
                        value={partes.length}
                        onChange={(e) => {
                          const n = Number(e.target.value)
                          if (n >= 2 && n <= 12)
                            setPartes(
                              Array.from(
                                { length: n },
                                (_, i) => partes[i] || '',
                              ),
                            )
                        }}
                      />
                    </label>
                    {partes.map((p, i) => (
                      <label key={i}>
                        Ancho parte {i + 1} (m)
                        <input
                          type="number"
                          step="0.001"
                          min="0.001"
                          max="5"
                          required
                          value={p}
                          onChange={(e) =>
                            setPartes(
                              partes.map((v, j) =>
                                j === i ? e.target.value : v,
                              ),
                            )
                          }
                        />
                      </label>
                    ))}
                  </>
                )}
                <label>
                  Estado
                  <select
                    value={String(abierto)}
                    onChange={(e) => setAbierto(e.target.value === 'true')}
                  >
                    <option value="false">Caja nueva en bodega</option>
                    <option value="true">Material abierto en uso</option>
                  </select>
                </label>
                {abierto && tipo === 'partido' && (
                  <div>
                    <p>Partes que se exhiben de cada caja</p>
                    {partes.map((_, i) => (
                      <label key={i}>
                        <input
                          type="checkbox"
                          checked={exhibidas.includes(i + 1)}
                          onChange={(e) =>
                            setExhibidas((v) =>
                              e.target.checked
                                ? [...v, i + 1]
                                : v.filter((n) => n !== i + 1),
                            )
                          }
                        />
                        Parte {i + 1}
                      </label>
                    ))}
                  </div>
                )}
                <label>
                  Metros de material por caja (m)
                  {abierto && <small>Opcional si no se conoce</small>}
                  <input
                    name="largo"
                    type="number"
                    min="0.01"
                    max="1000"
                    step="0.01"
                    required={!abierto}
                  />
                </label>
              </>
            )}
            <button disabled={busy}>
              {busy
                ? 'Guardando…'
                : admin
                  ? 'Guardar ingreso'
                  : 'Enviar a la sede'}
            </button>
          </fieldset>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      {loading ? (
        <p role="status">Cargando inventario…</p>
      ) : (
        <>
          <div className="stock-overview">
            <div
              className="stock-views"
              role="group"
              aria-label="Estado del material"
            >
              <button
                aria-pressed={vista === 'bodega'}
                onClick={() => elegirVista('bodega')}
              >
                Bodega · {bodega} {bodega === 1 ? 'caja' : 'cajas'}
              </button>
              <button
                aria-pressed={vista === 'exhibido'}
                onClick={() => elegirVista('exhibido')}
              >
                Material exhibido · {exhibido}
              </button>
              {(agotado > 0 || vista === 'agotado') && (
                <button
                  aria-pressed={vista === 'agotado'}
                  onClick={() => elegirVista('agotado')}
                >
                  Agotado · {agotado}
                </button>
              )}
            </div>
            <select
              aria-label="Filtrar material"
              value={filtro}
              onChange={(e) => setFiltro(e.target.value)}
            >
              <option value="">Todos los materiales</option>
              {materiales
                .filter((m) => piezas.some((p) => p.sku === m.sku))
                .map((m) => (
                  <option key={m.sku} value={m.sku}>
                    {nombre(m.sku)}
                  </option>
                ))}
            </select>
          </div>
          <div className="stock-groups" key={vista}>
            {Array.from(grupos)
              .sort(([a], [b]) =>
                nombre(a).localeCompare(nombre(b), 'es', { numeric: true }),
              )
              .map(([sku, lotes]) => {
                const cantidad =
                  vista === 'bodega'
                    ? lotes.length
                    : lotes.reduce((total, l) => total + l.visibles.length, 0)
                const unidad = vista === 'bodega' ? 'caja' : 'pieza'
                return (
                  <details className="stock-box" key={sku}>
                    <summary>
                      <strong>{nombre(sku)}</strong>
                      <span>
                        {cantidad} {unidad}
                        {cantidad !== 1 ? 's' : ''}
                      </span>
                    </summary>
                    {lotes.map(({ clave, todas, visibles }) => {
                      const p = visibles[0],
                        i = porIngreso.get(p.ingreso_id)
                      const referencia =
                        i?.datos.referencia_caja ||
                        p.ingreso_id.slice(0, 8).toUpperCase()
                      const puedeExhibir = admin && vista === 'bodega'
                      const piezasDetalle = visibles.map((parte) => (
                        <Parte
                          key={parte.id}
                          p={parte}
                          admin={admin}
                          actualizar={actualizar}
                        />
                      ))
                      return (
                        <div className="stock-lot" key={clave}>
                          <small>
                            {[
                              i?.datos.marca,
                              referencia,
                              i && i.datos.cantidad > 1 ? 'Caja ' + p.caja : '',
                              i
                                ? new Date(i.created_at).toLocaleDateString(
                                    'es-CO',
                                  )
                                : '',
                            ]
                              .filter(Boolean)
                              .join(' · ')}
                          </small>
                          {puedeExhibir ? (
                            <>
                              <ExhibirCaja
                                piezas={todas}
                                actualizar={actualizar}
                              />
                              <details>
                                <summary>Historial y ajustes</summary>
                                {piezasDetalle}
                              </details>
                            </>
                          ) : (
                            piezasDetalle
                          )}
                        </div>
                      )
                    })}
                  </details>
                )
              })}
            {!grupos.size && (
              <p className="stock-empty">
                {vista === 'bodega'
                  ? 'Sin cajas en bodega'
                  : vista === 'exhibido'
                    ? 'Sin material exhibido'
                    : 'Sin material agotado'}
              </p>
            )}
          </div>
          <details className="stock-history">
            <summary>Consumo acumulado por material</summary>
            {materiales
              .filter((m) => m.consumido_m > 0)
              .map((m) => (
                <p key={m.sku}>
                  {nombre(m.sku)}{' '}
                  <b>{medida(Math.round(m.consumido_m * 100))}</b>
                </p>
              ))}
          </details>
        </>
      )}
    </section>
  )
}
