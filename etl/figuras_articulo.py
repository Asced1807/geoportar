"""Figuras y tablas adicionales del artículo (v2).

  1. Sobrecarga de distribución: energía anual por distribuidora y perfil mes × hora (2021-2026).
  2. Eventos de colapso del SENI (11-nov-2025 y 23-feb-2026) tal como aparecen en la PNS oficial.
  3. Mapa del área de estudio: 12 sectores de Santo Domingo Oeste + infraestructura eléctrica
     mapeada en OpenStreetMap (data/osm/infra_electrica_sdo.json, descargado con Overpass).

Uso:
    python -m etl.figuras_articulo
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PNS = RAIZ / "data" / "oc" / "potencia_no_servida.csv"
OSM = RAIZ / "data" / "osm" / "infra_electrica_sdo.json"
SECTORES = RAIZ / "data" / "sectores" / "santo_domingo_oeste.geojson"
FIG = RAIZ / "docs" / "figuras"
TAB = RAIZ / "data" / "tabulado"
COLOR = {"EDENORTE": "#2e86de", "EDESUR": "#e67e22", "EDEESTE": "#27ae60"}
MESES = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]


def sobrecarga(df: pd.DataFrame) -> None:
    s = df[df["causa"] == "Sobrecarga - Distribución"].copy()
    s["anio"] = s["fecha"].dt.year
    anual = s.groupby(["anio", "distribuidora"])["mw"].sum().unstack(fill_value=0) / 1000
    anual.round(2).to_csv(TAB / "sobrecarga_distribucion_anual_gwh.csv")

    r = s[s["anio"] >= 2021]
    mh = r.groupby([r["fecha"].dt.month, "hora"])["mw"].sum().unstack(fill_value=0)
    mh = mh.reindex(index=range(1, 13), columns=range(24), fill_value=0) / 1000
    mh.round(3).to_csv(TAB / "sobrecarga_distribucion_mes_hora_gwh.csv")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.2), gridspec_kw={"width_ratios": [1, 1.35]})
    base = np.zeros(len(anual))
    for d in ["EDENORTE", "EDESUR", "EDEESTE"]:
        if d in anual:
            a1.bar(anual.index, anual[d], bottom=base, color=COLOR[d], label=d)
            base += anual[d].to_numpy()
    a1.set_ylabel("GWh"); a1.set_title("Energía cortada por sobrecarga\nde distribución, por año", fontsize=9)
    a1.legend(fontsize=7); a1.set_xticks(anual.index); a1.tick_params(axis="x", rotation=45)
    im = a2.imshow(mh.to_numpy(), aspect="auto", cmap="inferno_r", origin="upper")
    a2.set_yticks(range(12), MESES); a2.set_xticks(range(0, 24, 3)); a2.set_xlabel("Hora del día")
    a2.set_title("Sobrecarga de distribución, mes × hora\n(2021–2026, GWh acumulados)", fontsize=9)
    a2.grid(False)
    fig.colorbar(im, ax=a2, fraction=0.046, pad=0.03)
    fig.tight_layout(); fig.savefig(FIG / "sobrecarga_distribucion.png"); plt.close(fig)


def eventos(df: pd.DataFrame) -> None:
    filas = []
    for d in ["2025-11-10", "2025-11-11", "2025-11-12", "2026-02-22", "2026-02-23", "2026-02-24"]:
        x = df[df["fecha"] == d]
        h = x.groupby("hora")["mw"].sum()
        filas.append({"fecha": d, "ens_gwh": round(x["mw"].sum() / 1000, 2), "pns_max_mw": round(h.max(), 0),
                      "horas_10mw": int((h >= 10).sum())})
    pd.DataFrame(filas).to_csv(TAB / "eventos_colapso_pns.csv", index=False)


def mapa() -> None:
    if not OSM.exists():
        print("Sin datos OSM: se omite el mapa"); return
    osm = json.loads(OSM.read_text())
    sect = json.loads(SECTORES.read_text())
    fig, ax = plt.subplots(figsize=(7.0, 5.6))
    nombres = []
    for i, f in enumerate(sect["features"], 1):
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for p in polys:
            xy = np.array(p[0])
            ax.fill(xy[:, 0], xy[:, 1], color="#f6d7b0", ec="#a04000", lw=0.8, zorder=1)
            c = xy.mean(axis=0)
            ax.text(c[0], c[1], str(i), fontsize=7, weight="bold", ha="center", va="center", zorder=6,
                    bbox={"boxstyle": "circle,pad=0.15", "fc": "white", "ec": "#a04000", "lw": 0.6})
        nombres.append(f"{i}. {f['properties']['name']}")
    conteo = {"line": 0, "minor_line": 0, "substation": 0, "tower": 0, "pole": 0, "transformer": 0}
    for e in osm["elements"]:
        t = e.get("tags", {}).get("power")
        if t in conteo:
            conteo[t] += 1
        if e["type"] == "way" and "geometry" in e:
            xy = np.array([[p["lon"], p["lat"]] for p in e["geometry"]])
            if t in ("line", "minor_line", "cable"):
                ax.plot(xy[:, 0], xy[:, 1], color="#c0392b", lw=1.1 if t == "line" else 0.6, zorder=3)
            elif t == "substation":
                ax.fill(xy[:, 0], xy[:, 1], color="#6c3483", zorder=4)
        elif e["type"] == "node" and t == "tower":
            ax.plot(e["lon"], e["lat"], "^", ms=1.8, color="#c0392b", zorder=3)
        elif e["type"] == "node" and t in ("pole", "transformer"):
            ax.plot(e["lon"], e["lat"], "o", ms=2.5, color="black", zorder=4)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    ax.legend(handles=[
        Patch(color="#f6d7b0", ec="#a04000", label="Sectores del estudio (SDO)"),
        Line2D([], [], color="#c0392b", lw=1.1, label=f"Líneas de transmisión ({conteo['line']})"),
        Line2D([], [], marker="^", color="#c0392b", lw=0, ms=4, label=f"Torres ({conteo['tower']})"),
        Patch(color="#6c3483", label=f"Subestaciones ({conteo['substation']})"),
        Line2D([], [], marker="o", color="black", lw=0, ms=4,
               label=f"Postes/transformadores de distribución ({conteo['pole'] + conteo['transformer']})"),
    ], fontsize=6.5, loc="lower left", framealpha=0.9)
    ax.set_xlim(-70.075, -69.935); ax.set_ylim(18.405, 18.535)
    ax.text(1.02, 1.0, "\n".join(nombres), transform=ax.transAxes, fontsize=7, va="top")
    ax.set_xlabel("Longitud"); ax.set_ylabel("Latitud"); ax.set_aspect(1 / np.cos(np.radians(18.47)))
    ax.set_title("Área de estudio e infraestructura eléctrica mapeada (OpenStreetMap)", fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIG / "mapa_area_estudio.png", dpi=200); plt.close(fig)
    (TAB / "osm_conteo_infraestructura.json").write_text(json.dumps(
        {**conteo, "osm_base": osm.get("osm3s", {}).get("timestamp_osm_base")}, indent=2))
    print(conteo)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 150, "font.size": 8, "axes.grid": True, "grid.alpha": 0.3})
    df = pd.read_csv(PNS, parse_dates=["fecha"])
    sobrecarga(df)
    eventos(df)
    mapa()


if __name__ == "__main__":
    main()
