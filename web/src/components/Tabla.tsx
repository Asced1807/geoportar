import { AllCommunityModule, ModuleRegistry, colorSchemeDarkBlue, themeQuartz, type ColDef, type GridOptions } from 'ag-grid-community'
import { AgGridReact } from 'ag-grid-react'
import { useMemo, useRef } from 'react'
import { IDescargar } from './Iconos'

ModuleRegistry.registerModules([AllCommunityModule])

const tema = themeQuartz.withPart(colorSchemeDarkBlue).withParams({
  backgroundColor: '#151c2a', headerBackgroundColor: '#111723', oddRowBackgroundColor: '#172030',
  borderColor: '#263247', foregroundColor: '#e6ebf3', headerTextColor: '#9aa8bd', accentColor: '#f59e0b',
  fontFamily: 'Inter, system-ui, sans-serif', fontSize: 13, headerFontSize: 12.5, rowHeight: 38, headerHeight: 40,
  wrapperBorderRadius: 0, rowHoverColor: '#1e2a40', selectedRowBackgroundColor: 'rgba(245,158,11,.14)',
})

const textoES = {
  page: 'Página', of: 'de', to: 'a', next: 'Siguiente', previous: 'Anterior', first: 'Primera', last: 'Última',
  pageSizeSelectorLabel: 'Filas por página:', noRowsToShow: 'Sin datos', loadingOoo: 'Cargando…',
  filterOoo: 'Filtrar…', equals: 'Igual a', notEqual: 'Distinto de', contains: 'Contiene', notContains: 'No contiene',
  startsWith: 'Empieza por', endsWith: 'Termina en', lessThan: 'Menor que', greaterThan: 'Mayor que',
  lessThanOrEqual: 'Menor o igual', greaterThanOrEqual: 'Mayor o igual', inRange: 'Entre', blank: 'Vacío',
  notBlank: 'No vacío', andCondition: 'Y', orCondition: 'O', applyFilter: 'Aplicar', resetFilter: 'Restablecer',
  clearFilter: 'Limpiar', searchOoo: 'Buscar…', selectAll: 'Seleccionar todo', ariaRowSelect: 'Seleccionar fila',
}

export function Tabla<T>({ filas, columnas, alto = 460, onFila, buscar, exportar, opciones }: {
  filas: T[] | null; columnas: ColDef<T>[]; alto?: number | string; onFila?: (f: T) => void
  buscar?: string; exportar?: string; opciones?: GridOptions<T>
}) {
  const ref = useRef<AgGridReact<T>>(null)
  const defCol = useMemo<ColDef>(() => ({ sortable: true, filter: true, resizable: true, flex: 1, minWidth: 110 }), [])
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {exportar && (
        <div className="fila" style={{ justifyContent: 'flex-end', padding: '8px 12px', borderBottom: '1px solid var(--borde)' }}>
          <button className="boton chico" onClick={() => ref.current?.api.exportDataAsCsv({ fileName: `${exportar}.csv` })}>
            <IDescargar size={15} /> Exportar CSV
          </button>
        </div>
      )}
      <div style={{ height: alto }}>
        <AgGridReact<T>
          ref={ref} theme={tema} rowData={filas ?? undefined} columnDefs={columnas} defaultColDef={defCol}
          localeText={textoES} loading={filas == null} quickFilterText={buscar} animateRows
          pagination paginationPageSize={50} paginationPageSizeSelector={[25, 50, 100, 500]}
          onRowClicked={onFila ? (e) => e.data && onFila(e.data) : undefined}
          rowStyle={onFila ? { cursor: 'pointer' } : undefined}
          {...opciones}
        />
      </div>
    </div>
  )
}
