"""Noche (0–6 h) de Camp_Quellaveco frente a Chancado_primario y Charaque: ¿hay congruencia?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

CQ, CH, CA = "Camp_Quellaveco", "Chancado_primario", "Charaque"
con = connect_corrected(DB_PATH)
h = con.execute("select estacion_id, timestamp, WS_ms_Avg ws, coalesce(WindDir_D1_WVT, WindDir_Avg) d, AirTC_Avg t "
                "from met_corrected where estacion_id in (?,?,?) and timestamp >= '2022-12-08'", [CQ, CH, CA]).df()
con.close()
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws").sort_index()
d = h.pivot(index="timestamp", columns="estacion_id", values="d").sort_index()
t = h.pivot(index="timestamp", columns="estacion_id", values="t").sort_index()
SEG = {"T1*": ("2022-12-08", "2024-05-10"), "T2": ("2024-05-12", "2025-03-31"),
       "T3": ("2025-04-06", "2025-09-17"), "T4": ("2025-09-18", "2026-08-09")}
OCT = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
night = d.index.hour <= 6


def wrap(x):
    return (x + 180) % 360 - 180


def cres(x):
    x = x.dropna()
    r = np.deg2rad(x)
    return round(float(np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360)), round(float(np.hypot(np.sin(r).mean(), np.cos(r).mean())), 2)


def octant(x):
    return ((x + 22.5) % 360 // 45).astype(int)


# Amplitud térmica diaria de Charaque como indicador de cielo despejado (noche siguiente a ese día)
dtr = (t[CA].resample("D").max() - t[CA].resample("D").min())

rows = []
for seg, (a, b) in SEG.items():
    m = night & (d.index >= a) & (d.index <= pd.Timestamp(b) + pd.Timedelta("23h"))
    sub_ws, sub_d = ws[m], d[m]
    for lo, hi in [(0.5, 1), (1, 2), (2, 99)]:
        k = (sub_ws[CQ] >= lo) & (sub_ws[CQ] < hi) & (sub_ws[CH] >= 0.5)
        if k.sum() < 20:
            continue
        rows.append({"tramo": seg, "CQ m/s": f"{lo}–{hi if hi < 99 else '…'}", "horas": int(k.sum()),
                     "CQ resultante": cres(sub_d.loc[k, CQ]), "Chancado resultante": cres(sub_d.loc[k, CH]),
                     "% CQ a <45° de Chancado": round(100 * (wrap(sub_d.loc[k, CQ] - sub_d.loc[k, CH]).abs() < 45).mean()),
                     "% CQ a <45° de Charaque": round(100 * (wrap(sub_d.loc[k, CQ] - sub_d.loc[k, CA]).abs() < 45).mean())})
    k = sub_ws[CQ].notna()
    rows.append({"tramo": seg, "CQ m/s": "< 0.5 (calma)", "horas": int((sub_ws[CQ] < 0.5).sum()),
                 "CQ resultante": "", "Chancado resultante": f"{100 * (sub_ws[CQ] < 0.5).mean():.0f} % de la noche", "% CQ a <45° de Chancado": "", "% CQ a <45° de Charaque": ""})
pd.set_option("display.width", 250)
print("Noche 0–6 h. Resultante (dirección, constancia). Azar entre dos estaciones daría ~25 % a menos de 45°.")
print(pd.DataFrame(rows).to_string(index=False))

# Tabla de contingencia en T4 (horas con CQ ≥ 0.5 y Chancado ≥ 0.5): fila = sector de Chancado, columna = sector de CQ
for seg in ["T4", "T2"]:
    a, b = SEG[seg]
    m = night & (d.index >= a) & (d.index <= pd.Timestamp(b) + pd.Timedelta("23h")) & (ws[CQ] >= 0.5) & (ws[CH] >= 0.5)
    ct = pd.crosstab(pd.Series(octant(d.loc[m, CH]).map(dict(enumerate(OCT))), name="Chancado"),
                     pd.Series(octant(d.loc[m, CQ]).map(dict(enumerate(OCT))), name="CQ"), normalize="index").mul(100).round(0)
    ct = ct.reindex(index=[o for o in OCT if o in ct.index], columns=OCT, fill_value=0)
    ct["horas"] = pd.Series(octant(d.loc[m, CH]).map(dict(enumerate(OCT)))).value_counts()
    print(f"\n{seg}: % de las horas de CQ en cada sector según el sector de Chancado (filas suman 100)")
    print(ct.to_string())

# Cielo despejado frente a nublado (DTR de Charaque del día), T4, CQ ≥ 0.5
a, b = SEG["T4"]
m = night & (d.index >= a) & (d.index <= pd.Timestamp(b) + pd.Timedelta("23h")) & (ws[CQ] >= 0.5)
day_before = (d.index.normalize() - pd.Timedelta("1D"))
dd = pd.Series(dtr.reindex(day_before).to_numpy(), index=d.index)
print("\nT4, noche con CQ ≥ 0.5 m/s, según la amplitud térmica del día anterior en Charaque:")
for lab, k in [("DTR < 8 °C (nublado)", dd < 8), ("8–11 °C", (dd >= 8) & (dd < 11)), ("DTR ≥ 11 °C (despejado)", dd >= 11)]:
    sel = m & k
    x = d.loc[sel, CQ]
    sec = octant(x).map(dict(enumerate(OCT))).value_counts(normalize=True).mul(100).round(0)
    print(f"  {lab:24s} {sel.sum():4d} h  CQ {cres(x)}  Chancado {cres(d.loc[sel, CH])}  sectores CQ: {sec.head(4).to_dict()}")
