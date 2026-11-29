// Iconos SVG propios (trazo estilo Lucide), sin dependencias externas.
type P = { size?: number; className?: string }
const base = (d: React.ReactNode) => ({ size = 18, className }: P) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}
    strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">{d}</svg>
)
export const IRayo = base(<path d="M13 2 4 14h7l-1 8 9-12h-7z" />)
export const IPanel = base(<><rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" /></>)
export const IMapa = base(<><path d="m9 4-6 2v14l6-2 6 2 6-2V4l-6 2z" /><path d="M9 4v14M15 6v14" /></>)
export const IApagon = base(<><path d="M9 18h6M10 22h4" /><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z" /><path d="m3 3 18 18" /></>)
export const IAlerta = base(<><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" /><path d="M12 9v4M12 17h.01" /></>)
export const IRobo = base(<><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3M11 8v3l2 2" /></>)
export const ISobrecarga = base(<><path d="M3 3v18h18" /><path d="m7 15 4-4 3 3 6-7" /><path d="M16 7h4v4" /></>)
export const IZonas = base(<><path d="M3 21h18M5 21V8l7-5 7 5v13" /><path d="M9 21v-6h6v6" /></>)
export const IFactura = base(<><path d="M6 2h12v20l-3-2-3 2-3-2-3 2z" /><path d="M9 7h6M9 11h6M9 15h4" /></>)
export const IModelo = base(<><path d="M12 2a4 4 0 0 0-4 4v1a4 4 0 0 0-3 6.5A4 4 0 0 0 8 20h1M12 2a4 4 0 0 1 4 4v1a4 4 0 0 1 3 6.5A4 4 0 0 1 16 20h-1M12 2v20" /></>)
export const IRecargar = base(<><path d="M21 12a9 9 0 1 1-3-6.7L21 8" /><path d="M21 3v5h-5" /></>)
export const IMenu = base(<path d="M3 6h18M3 12h18M3 18h18" />)
export const ICerrar = base(<path d="M18 6 6 18M6 6l12 12" />)
export const ICapas = base(<><path d="m12 2 10 5-10 5L2 7z" /><path d="m2 12 10 5 10-5M2 17l10 5 10-5" /></>)
export const ICheck = base(<path d="M20 6 9 17l-5-5" />)
export const IInfo = base(<><circle cx="12" cy="12" r="10" /><path d="M12 16v-4M12 8h.01" /></>)
export const IDescargar = base(<><path d="M12 3v12M7 10l5 5 5-5" /><path d="M5 21h14" /></>)
export const ICopiar = base(<><rect x="9" y="9" width="12" height="12" rx="2" /><path d="M5 15V5a2 2 0 0 1 2-2h10" /></>)
