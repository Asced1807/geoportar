"""Análisis complementario para el artículo: incertidumbre, ablación del clima y figuras.

  1. Intervalos de confianza al 95 % (bootstrap por bloques de días) de AUC-ROC, AUC-PR y Brier,
     y de la diferencia modelo − climatología.
  2. Ablación: mismo modelo SIN variables de clima (mide cuánto aporta el clima).
  3. Figuras de calibración e importancia de variables.

Uso (después de ml.entrenar_apagones):
    python -m ml.analisis_apagones --desde 2020-07-01 --corte 2025-07-01
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from ml import apagones_dataset as ds

RAIZ = Path(__file__).resolve().parent.parent
TAB = RAIZ / "data" / "tabulado"
FIG = RAIZ / "docs" / "figuras"


def bootstrap(pred: pd.DataFrame, n: int = 500, semilla: int = 42) -> dict:
    """Remuestrea DÍAS completos (respeta la dependencia entre horas del mismo día)."""
    rng = np.random.default_rng(semilla)
    pred = pred.assign(dia=pd.to_datetime(pred["momento"]).dt.normalize())
    grupos = {d: g for d, g in pred.groupby("dia")}
    dias = np.array(list(grupos))
    res = {k: [] for k in ["auc_m", "auc_c", "pr_m", "pr_c", "br_m", "br_c"]}
    for _ in range(n):
        m = pd.concat([grupos[d] for d in rng.choice(dias, size=len(dias), replace=True)])
        y = m["y"].to_numpy()
        if len(set(y)) < 2:
            continue
        res["auc_m"].append(roc_auc_score(y, m["p_modelo"])); res["auc_c"].append(roc_auc_score(y, m["p_clim"]))
        res["pr_m"].append(average_precision_score(y, m["p_modelo"])); res["pr_c"].append(average_precision_score(y, m["p_clim"]))
        res["br_m"].append(brier_score_loss(y, m["p_modelo"])); res["br_c"].append(brier_score_loss(y, m["p_clim"]))
    a = {k: np.array(v) for k, v in res.items()}
    ic = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    return {
        "auc_roc_modelo": ic(a["auc_m"]), "auc_roc_clim": ic(a["auc_c"]), "dif_auc_roc": ic(a["auc_m"] - a["auc_c"]),
        "auc_pr_modelo": ic(a["pr_m"]), "auc_pr_clim": ic(a["pr_c"]), "dif_auc_pr": ic(a["pr_m"] - a["pr_c"]),
        "brier_modelo": ic(a["br_m"]), "brier_clim": ic(a["br_c"]), "dif_brier": ic(a["br_m"] - a["br_c"]),
        "replicas": int(len(a["auc_m"])),
    }


def ablacion_sin_clima(desde: str, corte: str) -> dict:
    datos = ds.preparar()
    datos = datos[datos["momento"] >= desde].dropna(subset=["apagon"])
    datos = datos.dropna(subset=[c for c in ds.FEATURES if not c.startswith(("frac_", "mw_media_30d"))])
    sin_clima = [f for f in ds.FEATURES if f not in ds.COLUMNAS_CLIMA + ["lluvia_24h", "rafaga_max_24h"]]
    tr, te = datos[datos["momento"] < corte], datos[datos["momento"] >= corte]
    m = HistGradientBoostingClassifier(
        learning_rate=0.05, max_iter=600, max_leaf_nodes=31, min_samples_leaf=80, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.15, n_iter_no_change=30,
        categorical_features=[sin_clima.index("dist_cod")], random_state=42)
    m.fit(tr[sin_clima].to_numpy(float), tr["apagon"].to_numpy(int))
    p = m.predict_proba(te[sin_clima].to_numpy(float))[:, 1]
    y = te["apagon"].to_numpy(int)
    return {"auc_roc": round(float(roc_auc_score(y, p)), 4), "auc_pr": round(float(average_precision_score(y, p)), 4),
            "brier": round(float(brier_score_loss(y, p)), 4), "n_features": len(sin_clima)}


def figuras() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 150, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
    cal = pd.read_csv(TAB / "eval_calibracion.csv")
    fig, ax = plt.subplots(figsize=(3.6, 3.4))
    ax.plot([0, 1], [0, 1], "--", color="gray", lw=1, label="Calibración perfecta")
    ax.plot(cal["prob_media"], cal["frecuencia_real"], "o-", color="#e67e22", label="Modelo")
    ax.set_xlabel("Probabilidad predicha"); ax.set_ylabel("Frecuencia observada")
    ax.set_title("Calibración (periodo de prueba)"); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / "calibracion.png"); plt.close(fig)

    imp = pd.read_csv(TAB / "eval_importancia.csv").head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(5, 3.4))
    ax.barh(imp["variable"], imp["importancia"], xerr=imp["desv"], color="#2e86de")
    ax.set_xlabel("Pérdida de AUC-ROC al permutar"); ax.set_title("Importancia de variables")
    fig.tight_layout(); fig.savefig(FIG / "importancia.png"); plt.close(fig)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--desde", default="2020-07-01")
    p.add_argument("--corte", default="2025-07-01")
    args = p.parse_args()
    pred = pd.read_csv(TAB / "eval_predicciones_test.csv.gz")
    res = {"bootstrap_ic95": bootstrap(pred), "ablacion_sin_clima": ablacion_sin_clima(args.desde, args.corte)}
    (TAB / "analisis_extra.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    figuras()
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
