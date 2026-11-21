"""Camp_Quellaveco: anemómetro nuevo (2026-11-18) frente a periodos previos y vecinas."""
import duckdb
import numpy as np
import pandas as pd

DB = r"C:\Users\gfigueroa\OneDrive - greengroup.com.pe\Documentos\ANGLO\python_programas\database_duck\anglo_ambiental.db"
F5 = r"C:\Users\gfigueroa\OneDrive - greengroup.com.pe\Documentos\ANGLO\python_programas\control_calidad\references\AAQ_Est_Camp_Quellaveco_CR1000X_Table3.dat"
NB = ["Charaque", "Altarani", "Chancado_primario"]
CQ = "Camp_Quellaveco"

PERIODS = {
    "1 nov-2025 (mismo mes)": ("2025-10-20", "2025-11-20"),
    "2 jun-jul 2026 (sano)": ("2026-06-01", "2026-08-10"),
    "3 deterioro 08-10→09-10": ("2026-08-10", "2026-09-10 10:00"),
    "4 base cambiada 09-10→10-20": ("2026-09-11", "2026-10-20 10:00"),
    "5 tras abatim. 10-20→11-18": ("2026-10-21", "2026-11-18 09:00"),
    "6 NUEVO 11-18 11h→": ("2026-11-18 11:00", "2026-11-21"),
}

con = duckdb.connect(DB, read_only=True)
h = con.execute(
    "select estacion_id, timestamp, WS_ms_Avg ws, WindDir_Avg wd, WindDir_D1_WVT d1 from meteorologia "
    "where estacion_id in (?,?,?,?) and timestamp >= '2025-10-01'", [CQ, *NB]).df()
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws")
d1 = h.assign(d=h.d1.fillna(h.wd)).pivot(index="timestamp", columns="estacion_id", values="d")

f5 = pd.read_csv(F5, skiprows=[0, 2, 3], na_values=["NAN"], parse_dates=["TIMESTAMP"], low_memory=False)
f5 = f5.drop_duplicates("TIMESTAMP").set_index("TIMESTAMP").sort_index()
f5 = f5.loc["2025-10-01":]
for c in ["WS_ms_Avg", "WindDir_Avg", "WindDir_D1_WVT", "WindDir_SD1_WVT"]:
    f5[c] = pd.to_numeric(f5[c], errors="coerce")


def angdiff(a, b):
    return (a - b + 180) % 360 - 180


def circmean(x):
    r = np.deg2rad(x.dropna())
    return np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360 if len(r) else np.nan


def stats(t0, t1):
    w, d = ws.loc[t0:t1], d1.loc[t0:t1]
    hr = w.index.hour
    day, night = (hr >= 10) & (hr <= 17), (hr >= 21) | (hr <= 5)
    nbm = w[NB].mean(axis=1)
    out = {"horas": int(w[CQ].notna().sum())}
    for lab, m in [("dia", day), ("noche", night)]:
        ok = m & w[CQ].notna() & nbm.notna()
        out[f"ws_CQ_{lab}"] = w.loc[ok, CQ].mean()
        out[f"razon_{lab}"] = w.loc[ok, CQ].sum() / nbm[ok].sum()
        out[f"razon_{lab}_Charaque"] = w.loc[ok & w["Charaque"].notna(), CQ].sum() / w.loc[ok & w["Charaque"].notna(), "Charaque"].sum()
    # dirección diurna frente a Charaque (horas con ambas > 2 m/s)
    okd = day & (w[CQ] > 2) & (w["Charaque"] > 2)
    out["dir_dia_CQ"] = circmean(d.loc[okd, CQ])
    out["dif_dia_vs_Charaque"] = circmean(angdiff(d.loc[okd, CQ], d.loc[okd, "Charaque"]) % 360)
    out["dif_dia_vs_Altarani"] = circmean(angdiff(d.loc[okd & (w["Altarani"] > 2), CQ], d.loc[okd & (w["Altarani"] > 2), "Altarani"]) % 360)
    okn = night & (w[CQ] >= 0.5)
    out["dir_noche_CQ(>=0.5)"] = circmean(d.loc[okn, CQ])
    out["pct_noche_<0.3"] = 100 * (w.loc[night, CQ] < 0.3).mean()
    # 5 min: ceros exactos con vecinas a 1–5 m/s, SD1, dirección repetida
    s = f5.loc[t0:t1]
    ref = nbm.reindex(s.index.floor("h"))
    ref.index = s.index
    m15 = (ref >= 1) & (ref <= 5)
    out["pct_ceros_ref1-5"] = 100 * (s.loc[m15, "WS_ms_Avg"] == 0).mean()
    out["pct_ceros_total"] = 100 * (s["WS_ms_Avg"] == 0).mean()
    act = s["WS_ms_Avg"] > 1
    out["SD1_med(>1m/s)"] = s.loc[act, "WindDir_SD1_WVT"].median()
    dd = angdiff(s["WindDir_Avg"], s["WindDir_Avg"].shift()).abs()
    out["dDir_consec_med(>1)"] = dd[act].median()
    out["pct_dir_repetida(>1)"] = 100 * (dd[act] < 0.5).mean()
    out["ws_min_no_cero(5m)"] = s.loc[s["WS_ms_Avg"] > 0, "WS_ms_Avg"].quantile(0.01)
    return out


res = pd.DataFrame({k: stats(*v) for k, v in PERIODS.items()}).T
pd.set_option("display.width", 250)
print(res.round(2).T.to_string())

# Variabilidad de ventanas de 2 días en periodos sanos, para situar el tramo nuevo (≈ 2 días)
print("\nVentanas de 2 días en tramos sanos (nov-2025 y jun-jul 2026): percentiles 5-50-95")
rows = []
for t0, t1 in [PERIODS["1 nov-2025 (mismo mes)"], PERIODS["2 jun-jul 2026 (sano)"]]:
    for s0 in pd.date_range(t0, pd.Timestamp(t1) - pd.Timedelta("2D"), freq="1D"):
        rows.append(stats(s0, s0 + pd.Timedelta("2D") - pd.Timedelta("1min")))
win = pd.DataFrame(rows)
print(win.quantile([0.05, 0.5, 0.95]).round(2).T.to_string())

# Ciclo horario del tramo nuevo frente a vecinas
print("\nTramo nuevo hora a hora (CQ, vecinas, direcciones)")
t0, t1 = PERIODS["6 NUEVO 11-18 11h→"]
tab = pd.concat([ws.loc[t0:t1].add_prefix("ws_"), d1.loc[t0:t1].add_prefix("d_")], axis=1).round(1)
print(tab.to_string())
