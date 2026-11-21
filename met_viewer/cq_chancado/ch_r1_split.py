"""Chancado 2022-12 → 2024-05 mes a mes: ¿dónde aparece la disparidad nocturna y viene del cruce del N?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wind_vector.rescue import SOURCES, read_5min  # noqa: E402

rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
rc = rc[rc.ws >= 0.5]
K = np.exp(-0.5 * (np.arange(-30, 31) / 10) ** 2)


def hist(d):
    c = np.bincount(np.round(np.asarray(d)).astype(int) % 360, minlength=360).astype(float)
    c = np.array([np.dot(np.roll(c, -k)[np.r_[330:360, 0:31]], K) for k in range(360)])
    return c / c.sum()


def best(a, b):
    g = int(np.argmax([np.dot(np.roll(a, k), b) for k in range(360)]))
    return (g + 180) % 360 - 180


def ov(a, b, g):
    return round(float(np.minimum(np.roll(a, g), b).sum()), 2)


hr = rc.index.hour
DAY, NIGHT = (hr >= 11) & (hr <= 16), hr <= 6
ref = rc.loc["2025-12-16 14:00":]
rh = ref.index.hour
G = -69  # giro diurno de todo el periodo hacia la orientación actual

rows = []
for m, x in rc.loc["2022-12-08":"2025-11-30"].groupby(pd.Grouper(freq="MS")):
    if len(x) < 50:
        continue
    xh = x.index.hour
    rm = ref[ref.index.month == m.month]
    rmh = rm.index.hour
    dn, dd = x.direction[xh <= 6], x.direction[(xh >= 11) & (xh <= 16)]
    if len(dn) < 20 or len(dd) < 20:
        continue
    hn, hd = hist(dn), hist(dd)
    rn, rd = hist(rm.direction[rmh <= 6]), hist(rm.direction[(rmh >= 11) & (rmh <= 16)])
    gd = best(hd, rd)
    n_sec = ((dn >= 315) | (dn < 45)).mean() * 100
    dv = np.abs((x.direction - x.v1 + 180) % 360 - 180)
    rows.append({"mes": m.strftime("%Y-%m"), "h noche": len(dn), "giro día": gd, "giro noche": best(hn, rn),
                 "noche con giro día": ov(hn, rn, gd), "noche con −69°": ov(hn, rn, G),
                 "% N noche": round(n_sec), "% h corregidas": round((x.frac_h1 > 0).mean() * 100),
                 "% h >30° de V1": round((dv > 30).mean() * 100, 1)})
# Mismas cifras para la orientación actual, como control
rm = ref
for lab, x in [("actual (control)", ref)]:
    dn = x.direction[x.index.hour <= 6]; dv = np.abs((x.direction - x.v1 + 180) % 360 - 180)
    rows.append({"mes": lab, "h noche": len(dn), "% N noche": round(((dn >= 315) | (dn < 45)).mean() * 100),
                 "% h corregidas": round((x.frac_h1 > 0).mean() * 100), "% h >30° de V1": round((dv > 30).mean() * 100, 1)})
pd.set_option("display.width", 250)
print(pd.DataFrame(rows).to_string(index=False))

# Valores crudos de 5 min cerca del N: ¿cambia el rango o la codificación entre programas?
print("\nWindDir_Avg de 5 min por fichero (registros con viento > 0)")
for p in SOURCES["Chancado_primario"]:
    s = read_5min(p).dropna()
    s = s[s.ws > 0]
    a = s.A
    print(f"  {p.name:40s} n={len(a):6d} min={a.min():7.2f} max={a.max():7.2f} "
          f"%<0={100 * (a < 0).mean():.2f} %>=360={100 * (a >= 360).mean():.2f} "
          f"%[0,10)={100 * (a < 10).mean():.1f} %[350,360)={100 * ((a >= 350) & (a < 360)).mean():.1f} "
          f"%(170,190)={100 * ((a > 170) & (a < 190)).mean():.1f} valores únicos={a.round(1).nunique()}")
