import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import api from '../services/api'
import './recepcion.css'

export default function EntradaQR() {
  const [imagen, setImagen] = useState('')
  const [aviso, setAviso] = useState('Preparando QR…')
  useEffect(() => {
    let vivo = true,
      timer: number,
      vence: number
    async function renovar() {
      const inicio = Date.now()
      try {
        const { data } = await api.post('/operacion/qr-entrada')
        const url = new URL('/asistencia', location.origin)
        url.searchParams.set('sede', data.sede)
        url.hash = 'entrada=' + data.codigo
        const png = await QRCode.toDataURL(url.href, {
          width: 720,
          margin: 4,
          errorCorrectionLevel: 'M',
        })
        if (!vivo) return
        clearTimeout(vence)
        setImagen(png)
        const ms = Math.max(500, data.renueva_ms - (Date.now() - inicio))
        vence = window.setTimeout(() => {
          setImagen('')
          setAviso('Renovando QR…')
        }, ms + 5000)
        timer = window.setTimeout(renovar, ms)
      } catch {
        if (!vivo) return
        setImagen('')
        setAviso('No se pudo renovar el QR. Reintentando…')
        timer = window.setTimeout(renovar, 8000)
      }
    }
    void renovar()
    return () => {
      vivo = false
      clearTimeout(timer)
      clearTimeout(vence)
    }
  }, [])
  return (
    <section className="recepcion-qr">
      <h2>Entrada de empleados</h2>
      {imagen ? (
        <img
          src={imagen}
          width="360"
          height="360"
          alt="QR temporal de entrada"
        />
      ) : (
        <p role="status">{aviso}</p>
      )}
      <p>
        Escanea con tu celular y usa el correo de Google de tu ficha. El código
        cambia cada 45 segundos.
      </p>
    </section>
  )
}
