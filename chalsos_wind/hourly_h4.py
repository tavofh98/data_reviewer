"""H4 en Chalsos: modelo horario entrenado con el 60 % inicial de su rescate de 5 min, medido en el 40 % final.

No alimenta la página: sostiene la fila de Chalsos de wind_vector/INFORME.md §3.9 y la cifra de FINDINGS §9
(con solo el dato horario, el error de la media mensual baja de 21° a 11° pero no sirve hora a hora).

Entradas horarias de la base cruda (WindDir_Avg, WS_ms_Avg). Etiqueta y «verdad»: la reconstrucción de
wind_vector/output/rescue_chalsos.csv.gz (no es D1 real). σ: regresión de SD1 horaria de las tres
estaciones con D1 (Chalsos no tiene SD1). Comparación: H1 (transferencia desde las tres estaciones, sin
datos de Chalsos). Necesita los conjuntos alineados de wind_vector (output/ o data/, ver analyze.aligned_path).

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/hourly_h4.py
"""
import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from common import DB_PATH, RESCUE_CSV
from wind_vector.analyze import STATIONS, aligned_path
from wind_vector.north_mixture import NEAR_NORTH, ROLL, abs_diff, features, mixture_direction, rolling

FEATS = ["dn", "jump_prev", "jump_next", "frac_north_3", "frac_north_6", "dist_nb", "nb_north", "r_nb",
         "ws", "hod_sin", "hod_cos"]


def frame(s):
    """Covariables horarias (las de north_mixture más la estacionalidad mensual)."""
    f = features(s.assign(wsmax=np.nan))[FEATS]
    month = 2 * np.pi * (s.index.month - 1) / 12
    f["mon_sin"], f["mon_cos"] = np.sin(month), np.cos(month)
    return f


def physics(s, f, sigma, truth):
    """Matriz de entrada, dirección de la mezcla, etiqueta (¿la mezcla acierta más que A?) y filas etiquetadas."""
    a = s["A"].to_numpy(float)
    moving = ((s["ws"] > 0) & s["A"].notna()).to_numpy()
    mu = mixture_direction(a, sigma)
    cand = np.where(moving, np.where(abs_diff(a, 0.0) < abs_diff(mu, 0.0), a, mu), np.nan)
    near = (abs_diff(cand, 0.0) <= NEAR_NORTH).astype(float)
    big = (f["jump_prev"].to_numpy() > 60).astype(float)
    x = f.copy()
    x["sigma"], x["mu_plaus"] = sigma, abs_diff(mu, 0.0) / sigma
    for w in ROLL:
        x[f"near_{w}"], x[f"big_{w}"] = rolling(near, w), rolling(big, w)
    labeled = moving & ~np.isnan(truth)
    return x.to_numpy(), mu, abs_diff(truth, mu) < abs_diff(truth, a), labeled


def soft(a, mu, p):
    """Dirección del vector blando p·u(mu) + (1 − p)·u(a)."""
    ra, rm = np.deg2rad(a), np.deg2rad(mu)
    return np.rad2deg(np.arctan2(p * np.sin(rm) + (1 - p) * np.sin(ra), p * np.cos(rm) + (1 - p) * np.cos(ra))) % 360


def cmean(v):
    r = np.deg2rad(v)
    return np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360


def clf(x, y):
    return HistGradientBoostingClassifier(max_iter=300, random_state=0).fit(x, y)


# --- Las tres estaciones con D1: σ y modelo de transferencia
ref = {}
for st in STATIONS:
    df = pd.read_csv(aligned_path(st), parse_dates=["TIMESTAMP"],
                     usecols=["TIMESTAMP", "WS_ms_Avg_h", "WindDir_Avg_h", "WindDir_D1_WVT_h", "WindDir_SD1_WVT_h"])
    df = df.drop_duplicates("TIMESTAMP", keep="last").set_index("TIMESTAMP").sort_index().asfreq("h")
    s = pd.DataFrame({"A": df["WindDir_Avg_h"], "ws": df["WS_ms_Avg_h"]})
    ref[st] = (s, frame(s), df["WindDir_D1_WVT_h"].to_numpy(float), df["WindDir_SD1_WVT_h"].to_numpy(float))
xs, ys = [], []
for s, f, d1, sd1 in ref.values():
    ok = s["A"].notna().to_numpy() & (s["ws"] > 0).to_numpy() & ~np.isnan(sd1)
    xs.append(f.to_numpy()[ok]); ys.append(sd1[ok])
sigma_reg = HistGradientBoostingRegressor(max_iter=300, random_state=0).fit(np.vstack(xs), np.concatenate(ys))
xt, yt = [], []
for s, f, d1, sd1 in ref.values():
    X, mu, y, lab = physics(s, f, np.clip(sigma_reg.predict(f.to_numpy()), 1, 120), d1)
    xt.append(X[lab]); yt.append(y[lab])
transfer = clf(np.vstack(xt), np.concatenate(yt))

# --- Chalsos
con = duckdb.connect(str(DB_PATH), read_only=True)
raw = con.execute("SELECT timestamp, WindDir_Avg AS A, WS_ms_Avg AS ws FROM meteorologia "
                  "WHERE estacion_id = 'Chalsos' ORDER BY timestamp").df()
con.close()
s = raw.drop_duplicates("timestamp", keep="last").set_index("timestamp").asfreq("h")
rescue = pd.read_csv(RESCUE_CSV, parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")["direction"]
s = s.loc[rescue.index.min():]
truth = rescue.reindex(s.index).to_numpy(float)
f = frame(s)
X, mu, y, lab = physics(s, f, np.clip(sigma_reg.predict(f.to_numpy()), 1, 120), truth)
idx = np.arange(len(s))
cut = int(np.quantile(idx[lab], 0.6))
train, test = lab & (idx < cut), lab & (idx >= cut)
a = s["A"].to_numpy(float)
own = clf(X[train], y[train])
est = {"Avg horario (actual)": a,
       "H1 transferencia": soft(a, mu, transfer.predict_proba(X)[:, 1]),
       "H4 historia propia": soft(a, mu, own.predict_proba(X)[:, 1]),
       "techo (elección perfecta)": np.where(y, mu, a)}

north = abs_diff(truth, 0) <= 45
print(f"Chalsos: entrenamiento {s.index[idx[train][0]]:%Y-%m-%d} → {s.index[idx[train][-1]]:%Y-%m-%d} "
      f"({train.sum()} h); prueba {s.index[idx[test][0]]:%Y-%m-%d} → {s.index[idx[test][-1]]:%Y-%m-%d} ({test.sum()} h); "
      f"horas de prueba con rescate ≤ 45° del N: {north[test].mean()*100:.1f} %")
rows = []
months = s.index[test].to_period("M")
for name, e in est.items():
    err = abs_diff(e, truth)
    dfm = pd.DataFrame({"e": e[test], "t": truth[test]}, index=s.index[test])
    g = dfm.groupby(months)
    full = g.size() >= 0.8 * 24 * 28
    merr = [abs_diff(cmean(v["e"]), cmean(v["t"])) for k, v in g if full[k]]
    rows.append({"método": name, "todas": err[test].mean(), "norte": err[test & north].mean(),
                 "resto": err[test & ~north].mean(), "% > 30°": (err[test] > 30).mean() * 100,
                 "mes (media)": np.mean(merr), "mes (máx)": np.max(merr), "meses": len(merr)})
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).round(1).to_string(index=False))
