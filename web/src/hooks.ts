import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'

// Caché en memoria compartida entre páginas: navegar no repite peticiones (TTL corto).
const cache = new Map<string, { t: number; data: unknown }>()
const TTL = 60_000

export function useApi<T>(path: string | null, ttl = TTL) {
  const [data, setData] = useState<T | null>(() => {
    const c = path ? cache.get(path) : undefined
    return c && Date.now() - c.t < ttl ? (c.data as T) : null
  })
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(!data && !!path)
  const vivo = useRef(true)

  const cargar = useCallback(async (forzar = false) => {
    if (!path) return
    const c = cache.get(path)
    if (!forzar && c && Date.now() - c.t < ttl) { setData(c.data as T); setLoading(false); return }
    setLoading(true); setError(null)
    try {
      const d = await api.get<T>(path)
      cache.set(path, { t: Date.now(), data: d })
      if (vivo.current) setData(d)
    } catch (e) {
      if (vivo.current) setError(e instanceof Error ? e.message : String(e))
    } finally {
      if (vivo.current) setLoading(false)
    }
  }, [path, ttl])

  useEffect(() => { vivo.current = true; cargar(); return () => { vivo.current = false } }, [cargar])
  return { data, error, loading, recargar: () => cargar(true) }
}

export function invalidar(prefijo: string) {
  for (const k of cache.keys()) if (k.startsWith(prefijo)) cache.delete(k)
}
