"""Entrena y evalúa el modelo de predicción de apagones con datos REALES (OC + Open-Meteo).

Validación temporal: se entrena con el pasado y se evalúa con un periodo posterior que el
modelo nunca vio (como pasaría en la realidad). Se compara contra dos referencias simples:
  - "climatología": frecuencia histórica de apagón por distribuidora, mes y hora.
  - "persistencia": ¿hubo apagón a la misma hora de ayer?
Si el modelo no supera a las referencias, no aporta nada; por eso se reportan las tres.

Uso:
    python -m ml.entrenar_apagones --corte 2025-07-01
Salidas: ml/modelos/apagones_clf.joblib, ml/modelos/apagones_meta.json, data/tabulado/eval_*.csv
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score,
                             precision_score, recall_score, roc_auc_score)

from ml import apagones_dataset as ds

RAIZ = Path(__file__).resolve().parent.parent
DIR_MODELOS = RAIZ / "ml" / "modelos"
DIR_TAB = RAIZ / "data" / "tabulado"


def metricas(y: np.ndarray, p: np.ndarray, umbral: float) -> dict:
    pred = (p >= umbral).astype(int)
    return {
        "auc_roc": round(float(roc_auc_score(y, p)), 4),
        "auc_pr": round(float(average_precision_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
    }


def mejor_umbral(y: np.ndarray, p: np.ndarray) -> float:
    """Umbral que maximiza F1 (se elige en el TRAIN para no hacer trampa con el test)."""
    candidatos = np.linspace(0.05, 0.95, 91)
    f1s = [f1_score(y, (p >= u).astype(int), zero_division=0) for u in candidatos]
    return float(candidatos[int(np.argmax(f1s))])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--corte", default="2025-07-01", help="fecha que separa entrenamiento y prueba")
    p.add_argument("--desde", default="2020-01-01", help="ignora datos anteriores (cambio de régimen)")
    args = p.parse_args()

    print("Construyendo el conjunto de datos...", flush=True)
    datos = ds.preparar()
    datos = datos[datos["momento"] >= args.desde]
    datos = datos.dropna(subset=["apagon"])
    datos = datos.dropna(subset=[c for c in ds.FEATURES if not c.startswith(("frac_", "mw_media_30d"))])
    corte = pd.Timestamp(args.corte)
    train = datos[datos["momento"] < corte]
    test = datos[datos["momento"] >= corte]
    print(f"Train: {len(train):,} horas ({train['momento'].min():%Y-%m-%d} → {train['momento'].max():%Y-%m-%d}), "
          f"tasa apagón {train['apagon'].mean():.3f}", flush=True)
    print(f"Test:  {len(test):,} horas ({test['momento'].min():%Y-%m-%d} → {test['momento'].max():%Y-%m-%d}), "
          f"tasa apagón {test['apagon'].mean():.3f}", flush=True)

    Xtr, ytr = ds.a_matriz(train), train["apagon"].to_numpy(int)
    Xte, yte = ds.a_matriz(test), test["apagon"].to_numpy(int)

    modelo = HistGradientBoostingClassifier(
        learning_rate=0.05, max_iter=600, max_leaf_nodes=31, min_samples_leaf=80,
        l2_regularization=1.0, early_stopping=True, validation_fraction=0.15,
        n_iter_no_change=30, categorical_features=[ds.FEATURES.index("dist_cod")],
        random_state=42,
    )
    modelo.fit(Xtr, ytr)
    p_tr = modelo.predict_proba(Xtr)[:, 1]
    p_te = modelo.predict_proba(Xte)[:, 1]
    umbral = mejor_umbral(ytr, p_tr)

    # Referencia 1: climatología (distribuidora × mes × hora) aprendida SOLO del train
    clim = train.groupby(["distribuidora", "mes", "hora"])["apagon"].mean().rename("p_clim")
    p_clim = test.join(clim, on=["distribuidora", "mes", "hora"])["p_clim"].fillna(train["apagon"].mean()).to_numpy()
    # Referencia 2: persistencia (misma hora de ayer)
    p_pers = (test["mw_lag24"].to_numpy() >= ds.UMBRAL_MW).astype(float)

    resultados = {
        "modelo": metricas(yte, p_te, umbral),
        "climatologia": metricas(yte, p_clim, mejor_umbral(ytr, train.join(clim, on=["distribuidora", "mes", "hora"])["p_clim"].to_numpy())),
        "persistencia": metricas(yte, p_pers, 0.5),
    }
    por_dist = {
        d: metricas(yte[m], p_te[m], umbral)
        for d in ds.DISTRIBUIDORAS
        if (m := (test["distribuidora"] == d).to_numpy()).sum() > 0 and len(set(yte[m])) > 1
    }

    # Calibración: probabilidad predicha vs frecuencia observada por tramos
    bins = pd.cut(p_te, np.linspace(0, 1, 11), include_lowest=True)
    calib = pd.DataFrame({"p": p_te, "y": yte, "tramo": bins}).groupby("tramo", observed=True).agg(
        prob_media=("p", "mean"), frecuencia_real=("y", "mean"), n=("y", "size")).reset_index()

    print("Calculando importancia de variables (permutación)...", flush=True)
    muestra = np.random.default_rng(42).choice(len(Xte), size=min(20000, len(Xte)), replace=False)
    imp = permutation_importance(modelo, Xte[muestra], yte[muestra], scoring="roc_auc",
                                 n_repeats=5, random_state=42, n_jobs=-1)
    importancia = (pd.DataFrame({"variable": ds.FEATURES, "importancia": imp.importances_mean,
                                 "desv": imp.importances_std})
                   .sort_values("importancia", ascending=False))

    DIR_MODELOS.mkdir(parents=True, exist_ok=True)
    DIR_TAB.mkdir(parents=True, exist_ok=True)
    meta = {
        "entrenado": datetime.now().isoformat(timespec="seconds"),
        "fuente_datos": "Organismo Coordinador del SENI (Potencia No Servida, horaria) + Open-Meteo (ERA5)",
        "umbral_mw": ds.UMBRAL_MW,
        "umbral_decision": round(umbral, 3),
        "features": ds.FEATURES,
        "train": {"desde": str(train["momento"].min()), "hasta": str(train["momento"].max()),
                  "horas": int(len(train)), "tasa_apagon": round(float(train["apagon"].mean()), 4)},
        "test": {"desde": str(test["momento"].min()), "hasta": str(test["momento"].max()),
                 "horas": int(len(test)), "tasa_apagon": round(float(test["apagon"].mean()), 4)},
        "iteraciones": int(modelo.n_iter_),
        "metricas_test": resultados,
        "metricas_test_por_distribuidora": por_dist,
    }
    joblib.dump(modelo, DIR_MODELOS / "apagones_clf.joblib")
    (DIR_MODELOS / "apagones_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    calib.to_csv(DIR_TAB / "eval_calibracion.csv", index=False)
    importancia.to_csv(DIR_TAB / "eval_importancia.csv", index=False)
    pd.DataFrame(resultados).T.to_csv(DIR_TAB / "eval_comparacion.csv")
    pd.DataFrame(por_dist).T.to_csv(DIR_TAB / "eval_por_distribuidora.csv")
    pd.DataFrame({"momento": test["momento"].to_numpy(), "distribuidora": test["distribuidora"].to_numpy(),
                  "y": yte, "p_modelo": p_te, "p_clim": p_clim, "mw_total": test["mw_total"].to_numpy()}
                 ).to_csv(DIR_TAB / "eval_predicciones_test.csv.gz", index=False)

    print(json.dumps(resultados, indent=2, ensure_ascii=False))
    print("Top 10 variables:\n", importancia.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
