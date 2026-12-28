import { useEffect, useState } from 'react'

type Tema = 'claro' | 'oscuro'
const clave = 'bp-registro' // Conserva la preferencia del formulario original.
const raiz = document.documentElement

function aplicar(tema: Tema) {
  raiz.dataset.tema = tema
  return tema
}

function preferencia(): Tema {
  try {
    const guardado = localStorage.getItem(clave)
    if (guardado === 'claro' || guardado === 'oscuro') return guardado
  } catch { /* La navegación privada puede bloquear el almacenamiento. */ }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'oscuro' : 'claro'
}

aplicar(preferencia())

export default function SelectorTema() {
  const [tema, actualizar] = useState(raiz.dataset.tema)
  const siguiente = tema === 'oscuro' ? 'claro' : 'oscuro'
  const etiqueta = 'Usar tema ' + siguiente
  useEffect(() => {
    function sincronizar(evento: StorageEvent) {
      if (evento.key === clave || evento.key === null) actualizar(aplicar(preferencia()))
    }
    window.addEventListener('storage', sincronizar)
    return () => window.removeEventListener('storage', sincronizar)
  }, [])
  function cambiar() {
    actualizar(aplicar(siguiente))
    try { localStorage.setItem(clave, siguiente) } catch { /* Solo en esta pestaña. */ }
  }
  return (
    <button type="button" className="bp-tema" aria-label={etiqueta} title={etiqueta} onClick={cambiar}>
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
        <circle cx="12" cy="12" r="9" />
        <path fill="currentColor" d="M12 3a9 9 0 0 0 0 18Z" />
      </svg>
    </button>
  )
}
