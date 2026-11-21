"""Sentido de giro del viento a lo largo del día (espejo lo invierte, giro rígido no), mes a mes.

Para cada estación y mes: dirección vectorial media de cada hora (ponderada por velocidad, horas ≥ 0.5 m/s) y suma
de los cambios con signo de hora a hora en la mañana (6→12 h) y la tarde (15→23 h). Positivo = horario.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

ST = ["Camp_Quellaveco", "Altarani", "Tala-1", "Tala_Legal"]
con = connect_corrected(DB_PATH)
h = con.execute(f"select estacion_id, timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected "
                f"where estacion_id in ({','.join('?' * len(ST))}) and timestamp >= '2022-12-01'", ST).df()
con.close()
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws").sort_index()
d = h.pivot(index="timestamp", columns="estacion_id", values="d").sort_index()
d.loc["2026-08-10":"2026-11-18 11:00", "Camp_Quellaveco"] = np.nan
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
d["Chancado"] = rc.direction.reindex(d.index.union(rc.index)); ws["Chancado"] = rc.ws
d = d.sort_index(); ws = ws.reindex(d.index)


def turning(dd, ww, hours):
    """Suma de cambios con signo entre las direcciones medias horarias consecutivas (°)."""
    m = (ww >= 0.5) & dd.notna()
    r = np.deg2rad(dd[m]); w = ww[m]
    u = (w * np.sin(r)).groupby(dd[m].index.hour).mean(); v = (w * np.cos(r)).groupby(dd[m].index.hour).mean()
    mean = np.rad2deg(np.arctan2(u, v)) % 360
    if not all(hh in mean.index for hh in hours):
        return np.nan
    x = mean.loc[hours].to_numpy()
    return float(((np.diff(x) + 180) % 360 - 180).sum())


rows = []
for m, sub_d in d.groupby(pd.Grouper(freq="MS")):
    sub_w = ws.loc[sub_d.index]
    if len(sub_d) < 400:
        continue
    row = {"mes": m.strftime("%Y-%m"), "sensor CH": "Oizom" if m < pd.Timestamp("2024-05-01") else ("cambio" if m.strftime("%Y-%m") == "2024-05" else "ClimaVUE")}
    for st in ["Chancado"] + ST:
        if sub_d[st].notna().sum() < 300:
            row[st] = ""; continue
        row[st] = f"{turning(sub_d[st], sub_w[st], list(range(15, 24))):+5.0f}"
    rows.append(row)
t = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print("Tarde 15→23 h: giro acumulado de la dirección media horaria (° , + = horario)")
print(t.to_string(index=False))


def agree(a, b):
    x = pd.to_numeric(t[a], errors="coerce"); y = pd.to_numeric(t[b], errors="coerce")
    out = {}
    for s in ["Oizom", "ClimaVUE"]:
        k = (t["sensor CH"] == s) & x.notna() & y.notna() & (x.abs() > 20) & (y.abs() > 20)
        out[s] = f"{int((np.sign(x[k]) == np.sign(y[k])).sum())}/{int(k.sum())}"
    return out


print("\nMeses con el mismo sentido de giro en la tarde (ambos con |giro| > 20°)")
for st in ST:
    print(f"  Chancado · {st:16s}", agree("Chancado", st))
for a, b in [("Camp_Quellaveco", "Tala-1"), ("Camp_Quellaveco", "Altarani"), ("Tala-1", "Altarani"), ("Tala-1", "Tala_Legal")]:
    print(f"  {a} · {b}", agree(a, b))
