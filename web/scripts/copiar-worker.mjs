// Copia el worker de MapLibre a public/ para servirlo como archivo estático.
// Vite no detecta la URL relativa con la que MapLibre lo busca, ni en desarrollo ni al compilar.
import { copyFileSync, mkdirSync } from 'node:fs'
mkdirSync('public/maplibre', { recursive: true })
copyFileSync('node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs', 'public/maplibre/maplibre-gl-worker.mjs')
