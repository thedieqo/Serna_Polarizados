import GarantiaQR from '../components/GarantiaQR'
import { sedes } from '../lib/sedes'
import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import './registroCliente.css'
const medios: Record<string, string> = {
  efectivo: 'Efectivo',
  transferencia: 'Transferencia',
  tarjeta_debito: 'Tarjeta débito',
  tarjeta_credito: 'Tarjeta crédito',
  sistecredito: 'Sistecrédito',
}
const titulo = (v: string) =>
  v.replace(/\S+/g, (x) => x[0].toUpperCase() + x.slice(1).toLowerCase())
const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
export default function RegistroClientePage() {
  const [garantia, setGarantia] = useState(false)
  const sede =
      new URLSearchParams(window.location.search).get('sede') || 'el-carmen',
    sedeNombre = sedes.find((s) => s.id === sede)?.nombre
  const [datos, setDatos] = useState({
      nombre: '',
      tipo_documento: 'Cédula',
      documento: '',
      email: '',
      telefono: '',
      vehiculo: '',
      placa: '',
      total: '',
    }),
    [catalogo, setCatalogo] = useState<string[]>([]),
    [productos, setProductos] = useState<string[]>([]),
    [pagos, setPagos] = useState<string[]>([]),
    [busy, setBusy] = useState(false),
    [enviado, setEnviado] = useState(false),
    [error, setError] = useState('')
  const id = useRef(crypto.randomUUID()),
    pendiente = useRef(false)
  useEffect(() => {
    axios
      .get(base + '/recepcion/catalogo-productos')
      .then((r) =>
        setCatalogo((r.data.productos || []).map((p: any) => p.label)),
      )
      .catch(() =>
        setCatalogo([
          'Polarizado nano cerámico',
          'Película nano cerámico',
          'Polarizado High definition',
          'Película High definition',
          'Polarizado Ultra Hd',
          'Película Ultra Hd',
          'Polarizado IRX',
          'Película IRX',
          'Polarizado Color Stable 3M',
          'Película Color Stable 3M',
          'Polarizado Ceramic IR 3M',
          'Película Ceramic IR 3M',
          'Laminado Semi-blindaje',
          'PPF',
          'Wrap',
          'Winshield',
        ]),
      )
  }, [])
  const cambiar = (k: keyof typeof datos, v: string) =>
    setDatos((d) => ({ ...d, [k]: v }))
  async function enviar(e: React.FormEvent) {
    e.preventDefault()
    if (pendiente.current) return
    if (!productos.length || !pagos.length) {
      setError('Selecciona los productos y al menos un medio de pago.')
      return
    }
    pendiente.current = true
    setBusy(true)
    setError('')
    try {
      await axios.post(
        (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1') +
          '/recepcion/publica',
        {
          id: id.current,
          sede,
          nombre: titulo(datos.nombre.trim()),
          tipo_documento: datos.tipo_documento,
          documento: datos.documento,
          email: datos.email.trim(),
          telefono: datos.telefono,
          vehiculo: titulo(datos.vehiculo.trim()),
          placa: datos.placa,
          productos,
          total_cop: Number(datos.total),
          medios: pagos,
        },
        { timeout: 60000 },
      )
      setEnviado(true)
    } catch {
      setError(
        'No pudimos confirmar el envío. Tus datos siguen aquí; puedes reintentar.',
      )
    } finally {
      setBusy(false)
      pendiente.current = false
    }
  }
  const [oscuro, tema] = useState(
    () => localStorage.getItem('bp-registro') === 'oscuro',
  )
  const grupos = ['Polarizado', 'Película', 'Otros'].map((nombre) => ({
    nombre,
    items: catalogo.filter(
      (x) => (x.match(/^(Polarizado|Película) /)?.[1] || 'Otros') === nombre,
    ),
  }))
  return (
    <main className="registro-cliente" data-oscuro={oscuro}>
      <header>
        <strong>
          <svg width="30" height="24" viewBox="0 0 30 24" aria-hidden="true">
            <path
              fill="currentColor"
              d="M1 22V3Q8 2 14 4L6 22ZM10 22L17 5Q26 10 29 22Z"
            />
          </svg>
          BlackPol
        </strong>
        {!enviado && (
          <button
            type="button"
            onClick={() => {
              setGarantia(!garantia)
              window.scrollTo?.(0, 0)
            }}
          >
            {garantia ? 'Volver al registro' : 'Garantía'}
          </button>
        )}
        <button
          type="button"
          aria-label={oscuro ? 'Usar tema claro' : 'Usar tema oscuro'}
          onClick={() => {
            localStorage.setItem('bp-registro', oscuro ? 'claro' : 'oscuro')
            tema(!oscuro)
          }}
        >
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path fill="currentColor" d="M12 3a9 9 0 0 0 0 18Z" />
          </svg>
        </button>
      </header>
      <div className="registro-cuerpo">
        <aside>
          <p>{sedeNombre || 'Sede no válida'}</p>
          <h1>{garantia ? 'Garantía' : 'Registro de servicio'}</h1>
          <svg
            className="cristal"
            viewBox="0 0 320 106"
            fill="none"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="tinte" x2="1" y2=".3">
                <stop stopColor="#233d39" />
                <stop offset=".52" stopColor="#52756d" />
                <stop offset="1" stopColor="#adbbb4" />
              </linearGradient>
            </defs>
            <path
              d="M3 76L37 66Q93 23 138 18Q199 10 274 33L313 58M18 84Q200 89 307 71"
              stroke="currentColor"
              opacity=".48"
            />
            <path
              fill="url(#tinte)"
              fillRule="evenodd"
              d="M53 67Q115 17 171 24L153 67ZM161 67L177 24Q222 25 260 36L281 56Q240 64 161 67ZM97 67L113 33L122 30L105 67ZM217 64L233 30L239 31L224 63Z"
            />
          </svg>
        </aside>
        {garantia ? (
          <GarantiaQR sede={sede} />
        ) : (
          <>
            {enviado ? (
              <section role="status">
                <h2>Recibimos tus datos</h2>
                <p>
                  Acércate al administrador para confirmar tu servicio y tu
                  pago.
                </p>
                <button onClick={() => window.location.reload()}>
                  Registrar otro vehículo
                </button>
              </section>
            ) : (
              <form onSubmit={(e) => void enviar(e)}>
                <fieldset disabled={busy}>
                  <h2>Tus datos</h2>
                  <label>
                    Nombre completo
                    <input
                      required
                      maxLength={120}
                      autoComplete="name"
                      value={datos.nombre}
                      onBlur={() => cambiar('nombre', titulo(datos.nombre))}
                      onChange={(e) => cambiar('nombre', e.target.value)}
                    />
                  </label>
                  <div className="registro-grid">
                    <label>
                      Tipo de documento
                      <select
                        value={datos.tipo_documento}
                        onChange={(e) =>
                          cambiar('tipo_documento', e.target.value)
                        }
                      >
                        {['Cédula', 'NIT', 'Cédula de extranjería'].map((x) => (
                          <option key={x}>{x}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Número de documento
                      <input
                        required
                        inputMode="numeric"
                        pattern="[0-9]{5,15}"
                        maxLength={15}
                        value={datos.documento}
                        onChange={(e) =>
                          cambiar(
                            'documento',
                            e.target.value.replace(/\D/g, ''),
                          )
                        }
                      />
                    </label>
                  </div>
                  <div className="registro-grid">
                    <label>
                      Correo electrónico
                      <input
                        required
                        type="email"
                        maxLength={254}
                        autoComplete="email"
                        value={datos.email}
                        onChange={(e) => cambiar('email', e.target.value)}
                      />
                    </label>
                    <label>
                      Teléfono
                      <input
                        required
                        type="tel"
                        inputMode="numeric"
                        pattern="[0-9]{7,15}"
                        maxLength={15}
                        autoComplete="tel"
                        value={datos.telefono}
                        onChange={(e) =>
                          cambiar('telefono', e.target.value.replace(/\D/g, ''))
                        }
                      />
                    </label>
                  </div>
                  <h2>Tu vehículo</h2>
                  <div className="registro-grid">
                    <label>
                      Marca y modelo
                      <input
                        required
                        maxLength={120}
                        list="modelos"
                        placeholder="Nissan Versa"
                        value={datos.vehiculo}
                        onBlur={() =>
                          cambiar('vehiculo', titulo(datos.vehiculo))
                        }
                        onChange={(e) => cambiar('vehiculo', e.target.value)}
                      />
                      <datalist id="modelos">
                        {[
                          'Nissan Versa',
                          'Chevrolet Onix',
                          'Chevrolet Spark',
                          'Renault Logan',
                          'Renault Sandero',
                          'Toyota Corolla',
                          'Toyota Hilux',
                          'Kia Picanto',
                          'Mazda 2',
                          'Mazda 3',
                        ].map((x) => (
                          <option key={x} value={x} />
                        ))}
                      </datalist>
                    </label>
                    <label>
                      Placa
                      <input
                        required
                        pattern="[A-Z0-9]{6}"
                        maxLength={6}
                        placeholder="VGP76G"
                        value={datos.placa}
                        onChange={(e) =>
                          cambiar(
                            'placa',
                            e.target.value
                              .toUpperCase()
                              .replace(/[^A-Z0-9]/g, '')
                              .slice(0, 6),
                          )
                        }
                      />
                    </label>
                  </div>
                  <h2>Productos</h2>
                  {grupos
                    .filter((g) => g.items.length)
                    .map((g) => (
                      <details key={g.nombre}>
                        <summary>
                          {g.nombre}
                          <span>
                            {g.items.filter((x) => productos.includes(x))
                              .length || ''}
                          </span>
                        </summary>
                        <div className="registro-opciones">
                          {g.items.map((x) => (
                            <label key={x}>
                              <input
                                type="checkbox"
                                checked={productos.includes(x)}
                                onChange={(e) =>
                                  setProductos((p) =>
                                    e.target.checked
                                      ? [...p, x]
                                      : p.filter((v) => v !== x),
                                  )
                                }
                              />
                              {x}
                            </label>
                          ))}
                        </div>
                      </details>
                    ))}
                  <h2>Pago</h2>
                  <label>
                    Total (COP)
                    <input
                      required
                      inputMode="numeric"
                      placeholder="$ 0"
                      value={
                        datos.total
                          ? '$ ' + Number(datos.total).toLocaleString('es-CO')
                          : ''
                      }
                      onChange={(e) =>
                        cambiar(
                          'total',
                          e.target.value.replace(/\D/g, '').slice(0, 10),
                        )
                      }
                    />
                  </label>
                  <p>Elige uno o varios medios de pago.</p>
                  <div className="registro-opciones">
                    {Object.entries(medios).map(([k, v]) => (
                      <label key={k}>
                        <input
                          type="checkbox"
                          checked={pagos.includes(k)}
                          onChange={(e) =>
                            setPagos((p) =>
                              e.target.checked
                                ? [...p, k]
                                : p.filter((x) => x !== k),
                            )
                          }
                        />
                        {v}
                      </label>
                    ))}
                  </div>
                  <p>
                    Usaremos estos datos para gestionar tu servicio y su
                    garantía.
                  </p>
                  {error && <p role="alert">{error}</p>}
                  <button type="submit" disabled={!sedeNombre}>
                    {busy ? 'Enviando…' : 'Enviar registro'}
                  </button>
                </fieldset>
              </form>
            )}
          </>
        )}
      </div>
    </main>
  )
}
