import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import api, { API_BASE_URL } from '../services/api'
import SelectorTema from './Tema'
import './evidencias.css'

export async function comprimir(file: File) {
  if (file.size > 25000000) throw Error('Elige una foto de menos de 25 MB.')
  const img = await createImageBitmap(file)
  const escala = Math.min(1, 1600 / Math.max(img.width, img.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(img.width * escala)
  canvas.height = Math.round(img.height * escala)
  const ctx = canvas.getContext('2d')!
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
  img.close()
  for (const calidad of [0.85, 0.7, 0.55, 0.4]) {
    const valor = canvas.toDataURL('image/jpeg', calidad).split(',')[1]
    if (valor.length <= 1200000) return valor
  }
  throw Error('Elige una imagen más pequeña.')
}

export default function Camara() {
  const [mensaje, msg] = useState(''),
    [busy, b] = useState(false)
  const [datos] = useState(() => new URLSearchParams(location.hash.slice(1)))
  async function enviar(files: File[]) {
    b(true)
    const errores: string[] = []
    for (const [indice, file] of files.entries()) {
      msg(`Subiendo foto ${indice + 1} de ${files.length}…`)
      try {
        const foto = await comprimir(file)
        const r = await fetch(
          API_BASE_URL +
            '/captura/' +
            encodeURIComponent(datos.get('s') || '') +
            '/' +
            encodeURIComponent(datos.get('id') || ''),
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ foto, token: datos.get('t') }),
            referrerPolicy: 'no-referrer',
            credentials: 'omit',
          },
        )
        if (!r.ok) {
          const d = await r.json()
          throw Error(
            typeof d.detail === 'string'
              ? d.detail
              : 'Revisa el QR o selecciona otra foto.',
          )
        }
      } catch (e) {
        errores.push(
          file.name +
            ' · ' +
            (e instanceof Error ? e.message : 'No se pudo subir.'),
        )
      }
    }
    b(false)
    msg(
      `Fotos guardadas: ${files.length - errores.length} de ${files.length}. ${errores.join(' ')}`,
    )
  }
  return (
    <main className="captura-bp">
      <SelectorTema />
      <strong>BlackPol</strong>
      <h1>Fotos del vehículo</h1>
      {['Tomar foto', 'Elegir varias fotos de la galería'].map((texto, i) => (
        <label key={texto}>
          {texto}
          <input
            type="file"
            disabled={busy}
            accept="image/*"
            multiple={i === 1}
            capture={i ? undefined : 'environment'}
            onChange={(e) => {
              const f = Array.from(e.target.files || [])
              e.target.value = ''
              if (f.length) void enviar(f)
            }}
          />
        </label>
      ))}
      <p role="status">{mensaje}</p>
    </main>
  )
}

function Foto({ foto, titulo }: { foto: string; titulo: string }) {
  const [grande, abrir] = useState(false)
  return (
    <button
      type="button"
      className="foto-bp"
      aria-expanded={grande}
      onClick={() => abrir(!grande)}
    >
      <img src={'data:image/jpeg;base64,' + foto} alt={titulo} />
      {titulo}
    </button>
  )
}

export function FotosIngreso({ id }: { id: string }) {
  const [qr, set] = useState(''),
    [lista, fotos] = useState<string[]>([]),
    [aviso, msg] = useState(''),
    [busy, b] = useState(false)
  const ruta = '/operacion/fotos/' + id
  useEffect(() => {
    let vivo = true,
      leyendo = false
    async function leer() {
      if (leyendo) return
      leyendo = true
      try {
        const { data } = await api.get(ruta, {
          params: { desde: lista.length || -1 },
        })
        if (vivo && data.fotos) fotos(data.fotos)
      } catch {
        if (vivo) msg('No se pudieron consultar las fotos.')
      } finally {
        leyendo = false
      }
    }
    void leer()
    const timer = qr ? setInterval(leer, 4000) : undefined
    const caduca = qr
      ? setTimeout(() => {
          set('')
          msg('El QR venció. Puedes generar otro.')
        }, 600000)
      : undefined
    return () => {
      vivo = false
      clearInterval(timer)
      clearTimeout(caduca)
    }
  }, [ruta, qr, lista.length])
  async function generar() {
    b(true)
    msg('')
    try {
      const { data } = await api.post(ruta)
      const hash = new URLSearchParams({
        s: sessionStorage.getItem('serna-sede') || '',
        id,
        t: data.token,
      })
      set(
        await QRCode.toDataURL(location.origin + '/fotos#' + hash, {
          width: 480,
          margin: 4,
        }),
      )
    } catch {
      msg('No se pudo generar el QR. Vuelve a intentarlo.')
    } finally {
      b(false)
    }
  }
  return (
    <section className="evidencias-bp">
      <h4>Fotos del vehículo · {lista.length}/6</h4>
      {lista.length < 6 && (
        <button
          type="button"
          disabled={busy}
          onClick={() => (qr ? set('') : void generar())}
        >
          {qr ? 'Ocultar QR' : 'Añadir desde el celular'}
        </button>
      )}
      {qr && lista.length < 6 && (
        <div>
          <img className="qr-foto" src={qr} alt="QR para añadir fotos" />
          <p>
            Escanea y sube las fotos antes de iniciar la instalación. El QR dura
            10 minutos.
          </p>
        </div>
      )}
      <p role="status">{aviso}</p>
      {lista.map((foto, i) => (
        <Foto key={i} foto={foto} titulo={'Vehículo ' + (i + 1)} />
      ))}
    </section>
  )
}

type Adjuntos = {
  fotos: string[]
  comprobantes: { foto: string; monto: number; fecha: string }[]
}
export function Archivos({ id }: { id: number }) {
  const [datos, set] = useState<Adjuntos>(),
    [error, msg] = useState('')
  return (
    <details
      className="evidencias-bp"
      onToggle={(e) => {
        if (e.currentTarget.open && !datos) {
          msg('Cargando…')
          api
            .get('/operacion/adjuntos/' + id)
            .then((r) => {
              set(r.data)
              msg('')
            })
            .catch(() => msg('Cierra y vuelve a abrir para reintentar.'))
        }
      }}
    >
      <summary>Fotos y comprobantes</summary>
      {error}
      {datos && !datos.fotos.length && !datos.comprobantes.length && (
        <p>Sin adjuntos.</p>
      )}
      {datos?.fotos.map((foto, i) => (
        <Foto key={i} foto={foto} titulo={'Vehículo ' + (i + 1)} />
      ))}
      {datos?.comprobantes.map((r) => (
        <Foto
          key={r.fecha}
          foto={r.foto}
          titulo={'Transferencia · $' + r.monto.toLocaleString('es-CO')}
        />
      ))}
    </details>
  )
}
