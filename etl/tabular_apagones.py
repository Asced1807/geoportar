"""Tabula los datos reales de potencia no servida (OC) y genera tablas y figuras.

Salidas en data/tabulado/ (CSV) y docs/figuras/ (PNG), usadas por la API y por el artículo.

Uso:
    python -m etl.tabular_apagones
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from ml import apagones_dataset as ds

RAIZ = Path(__file__).resolve().parent.parent
TAB = RAIZ / "data" / "tabulado"
FIG = RAIZ / "docs" / "figuras"
COLORES = {"EDENORTE": "#2e86de", "EDESUR": "#e67e22", "EDEESTE": "#27ae60"}
NOMBRE_FAMILIA = {"mantenimiento": "Mantenimiento", "generacion": "Generación / déficit",
                  "transmision": "Transmisión", "distribucion": "Distribución"}


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 150, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})

    # Calidad de la descarga: días incompletos
    conteo = ds.dias_completos()
    incompletos = conteo[conteo != 1008]
    pd.DataFrame({"fecha": incompletos.index, "filas": incompletos.values}).to_csv(TAB / "calidad_dias_incompletos.csv", index=False)

    pns = ds.cargar_pns()
    pns["anio"] = pns["momento"].dt.year
    pns["mes"] = pns["momento"].dt.month
    pns["apagon"] = (pns["mw_total"] >= ds.UMBRAL_MW).astype(int)

    # 1. Resumen anual por distribuidora (MWh no servidos ≈ suma de MW horarios)
    anual = pns.groupby(["anio", "distribuidora"]).agg(
        mwh_no_servidos=("mw_total", "sum"),
        horas_con_apagon=("apagon", "sum"),
        horas_registradas=("apagon", "size"),
        mw_max_hora=("mw_total", "max"),
    ).reset_index()
    anual["pct_horas_apagon"] = (100 * anual["horas_con_apagon"] / anual["horas_registradas"]).round(2)
    anual.round(1).to_csv(TAB / "resumen_anual.csv", index=False)

    # 2. Participación por familia de causa
    causas = pns.groupby("anio")[ds.FAMILIAS].sum()
    causas_pct = (100 * causas.div(causas.sum(axis=1), axis=0)).round(1)
    causas_pct.to_csv(TAB / "causas_pct_anual.csv")
    causas_dist = pns.groupby("distribuidora")[ds.FAMILIAS].sum()
    (100 * causas_dist.div(causas_dist.sum(axis=1), axis=0)).round(1).to_csv(TAB / "causas_pct_distribuidora.csv")

    # 3. Perfil horario y mensual (probabilidad de apagón)
    horario = pns.groupby(["distribuidora", "hora"])["apagon"].mean().unstack(0).round(4)
    horario.to_csv(TAB / "perfil_horario.csv")
    mensual = pns.groupby(["distribuidora", "mes"])["apagon"].mean().unstack(0).round(4)
    mensual.to_csv(TAB / "perfil_mensual.csv")
    serie = pns.set_index("momento").groupby("distribuidora")["mw_total"].resample("MS").sum().unstack(0)
    serie.round(1).to_csv(TAB / "serie_mensual_mwh.csv")

    # ── Figuras ──
    fig, ax = plt.subplots(figsize=(7, 3))
    for d in ds.DISTRIBUIDORAS:
        if d in serie:
            ax.plot(serie.index, serie[d] / 1000, label=d, color=COLORES[d], lw=1.2)
    ax.set_ylabel("GWh no servidos / mes")
    ax.set_title("Energía no servida mensual por distribuidora (OC-SENI)")
    ax.legend()
    fig.tight_layout(); fig.savefig(FIG / "serie_mensual.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3))
    (causas_pct.rename(columns=NOMBRE_FAMILIA)).plot(kind="bar", stacked=True, ax=ax, width=0.8,
                                                      color=["#8e44ad", "#c0392b", "#2980b9", "#16a085"])
    ax.set_ylabel("% de la energía no servida"); ax.set_xlabel("")
    ax.set_title("Causas de la potencia no servida por año")
    ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(1, 1))
    fig.tight_layout(); fig.savefig(FIG / "causas_anual.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3))
    for d in ds.DISTRIBUIDORAS:
        if d in horario:
            ax.plot(horario.index, 100 * horario[d], marker="o", ms=3, label=d, color=COLORES[d])
    ax.set_xlabel("Hora del día"); ax.set_ylabel(f"% de horas con ≥{ds.UMBRAL_MW:.0f} MW no servidos")
    ax.set_xticks(range(0, 24, 2)); ax.set_title("Perfil horario de apagones")
    ax.legend()
    fig.tight_layout(); fig.savefig(FIG / "perfil_horario.png"); plt.close(fig)

    edesur = pns[pns["distribuidora"] == "EDESUR"]
    mapa = edesur.groupby(["mes", "hora"])["apagon"].mean().unstack(1)
    fig, ax = plt.subplots(figsize=(7, 3))
    im = ax.imshow(100 * mapa, aspect="auto", cmap="YlOrRd", origin="lower")
    ax.set_yticks(range(12)); ax.set_yticklabels(["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
    ax.set_xticks(range(0, 24, 2)); ax.set_xlabel("Hora del día"); ax.set_ylabel("Mes")
    ax.set_title("EDESUR: % de horas con apagón por mes y hora"); ax.grid(False)
    fig.colorbar(im, ax=ax, label="%")
    fig.tight_layout(); fig.savefig(FIG / "mapa_mes_hora_edesur.png"); plt.close(fig)

    print("Días incompletos:", len(incompletos))
    print(anual.round(1).to_string(index=False))
    print("\nCausas (% por año):\n", causas_pct.to_string())


if __name__ == "__main__":
    main()
