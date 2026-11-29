"""Descarga datos REALES de apagones del Organismo Coordinador del SENI (oc.do).

Fuente: servicio público que alimenta la página https://www.oc.do/Servicios/Reporte/PotenciaNoServida
Cada día trae, para cada distribuidora (EDENORTE, EDESUR, EDEESTE) y cada causa
(mantenimiento, sobrecarga, salida de transmisión, déficit de generación...), los MW
que NO se sirvieron en cada una de las 24 horas. Es decir: cuánta carga estuvo apagada.

Se guarda en formato largo (una fila por día, hora, distribuidora y causa) en
data/oc/potencia_no_servida.csv. Si se corta, al volver a ejecutarlo continúa donde se quedó.

Uso:
    python -m etl.oc_potencia_no_servida --desde 2022-01-01 --hasta 2026-11-28
"""

import argparse
import csv
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

URL = "https://apps.oc.org.do/wsOCWebsiteChart/Service.asmx/GetPotenciaNoServidaFiltroJSon"
SALIDA = Path(__file__).resolve().parent.parent / "data" / "oc" / "potencia_no_servida.csv"
COLUMNAS = ["fecha", "hora", "distribuidora", "causa", "mw"]
_local = threading.local()

NOMBRES_CORTOS = {
    "EDENORTE DOMINICANA, S.A.": "EDENORTE",
    "EDESUR DOMINICANA, S.A.": "EDESUR",
    "EMPRESA DISTRIBUIDORA DE ELECTRICIDAD DEL ESTE, S.A.": "EDEESTE",
}


def descargar_dia(dia: date, sesion: requests.Session, intentos: int = 4) -> list[dict]:
    """Devuelve las filas (formato largo) de un día. Lanza excepción si falla tras varios intentos."""
    for intento in range(intentos):
        try:
            r = sesion.get(URL, params={"IDEmpresa": 0, "Fecha": dia.isoformat()}, timeout=30)
            r.raise_for_status()
            datos = r.json()["GetPotenciaNoServida"]
            filas = []
            for registro in datos:
                distribuidora = NOMBRES_CORTOS.get(registro["EMPRESA"], registro["EMPRESA"])
                for hora in range(1, 25):
                    valor = registro.get(str(hora))
                    mw = float(valor) if valor not in (None, "") else 0.0
                    # la hora 1 del OC es el periodo 00:00-01:00 → la guardamos como hora 0
                    filas.append({
                        "fecha": dia.isoformat(),
                        "hora": hora - 1,
                        "distribuidora": distribuidora,
                        "causa": registro["NOMBRE"].strip(),
                        "mw": round(mw, 3),
                    })
            return filas
        except Exception:
            if intento == intentos - 1:
                raise
            time.sleep(2 * (intento + 1))
    return []


def dias_ya_descargados() -> set[str]:
    if not SALIDA.exists():
        return set()
    with SALIDA.open(newline="", encoding="utf-8") as f:
        return {fila["fecha"] for fila in csv.DictReader(f)}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--desde", default="2022-01-01")
    p.add_argument("--hasta", default=(date.today() - timedelta(days=1)).isoformat())
    p.add_argument("--pausa", type=float, default=0.3, help="segundos entre peticiones de cada hilo")
    p.add_argument("--hilos", type=int, default=4, help="peticiones simultáneas (no subir mucho)")
    args = p.parse_args()

    desde = datetime.strptime(args.desde, "%Y-%m-%d").date()
    hasta = datetime.strptime(args.hasta, "%Y-%m-%d").date()
    hechos = dias_ya_descargados()
    pendientes = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]
    pendientes = [d for d in pendientes if d.isoformat() not in hechos]
    print(f"Días pendientes: {len(pendientes)} (ya descargados: {len(hechos)})", flush=True)

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not SALIDA.exists()
    fallidos = []
    candado = threading.Lock()

    def trabajar(dia: date) -> list[dict]:
        sesion = getattr(_local, "sesion", None)
        if sesion is None:
            sesion = _local.sesion = requests.Session()
            sesion.headers["User-Agent"] = "Geoportar-RD/1.0 (investigacion academica)"
        filas = descargar_dia(dia, sesion)
        time.sleep(args.pausa)
        return filas

    with SALIDA.open("a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            escritor.writeheader()
        # pocas conexiones simultáneas para no saturar el servidor del OC
        with ThreadPoolExecutor(max_workers=args.hilos) as pool:
            futuros = {pool.submit(trabajar, d): d for d in pendientes}
            for i, fut in enumerate(as_completed(futuros), 1):
                dia = futuros[fut]
                try:
                    filas = fut.result()
                    with candado:
                        escritor.writerows(filas)
                        f.flush()
                except Exception as e:
                    fallidos.append(dia.isoformat())
                    print(f"  ✗ {dia}: {e}", flush=True)
                if i % 100 == 0 or i == len(pendientes):
                    print(f"  {i}/{len(pendientes)} días", flush=True)
    print(f"Listo. Fallidos: {len(fallidos)} {sorted(fallidos)[:10]}", flush=True)


if __name__ == "__main__":
    main()
