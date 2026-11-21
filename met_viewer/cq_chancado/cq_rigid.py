"""¿Un giro rígido por tramo corrige la dirección de Camp_Quellaveco? Día frente a los dos modos nocturnos."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

CQ = "Camp_Quellaveco"
con = connect_corrected(DB_PATH)
h = con.execute("select timestamp, WS_ms_Avg ws, WindDir_Avg a, WindDir_D1_WVT d1 from met_corrected "
                "where estacion_id = ? and timestamp >= '2022-10-15'", [CQ]).df().set_index("timestamp").sort_index()
con.close()
print(f"Cobertura de la dirección vectorial (D1) en CQ: {100 * h.d1.notna().mean():.2f} % de las horas "
      f"({h.d1.isna().sum()} h sin D1)")
d = h.d1  # solo vectorial
hr = h.index.hour

SEG = {
    "R1 2022-10-15→2024-05-10": ("2022-10-15", "2024-05-10"),
    "R2 2024-05-12→2025-03-31": ("2024-05-12", "2025-03-31"),
    "R3 2025-04-06→2025-09-17": ("2025-04-06", "2025-09-17"),
    "R4 2025-09-18→2026-08-09": ("2025-09-18", "2026-08-09"),
    "R5 2026-09-14→2026-10-18 (base con rozamiento)": ("2026-09-14", "2026-10-18"),
    "R6 2026-10-21→2026-11-17 (abatido)": ("2026-10-21", "2026-11-17"),
    "R7 2026-11-18 12h→ (nuevo)": ("2026-11-18 12:00", "2026-11-21"),
}


def cmean(x):
    x = x.dropna()
    if len(x) < 3:
        return np.nan, 0
    r = np.deg2rad(x)
    return float(np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360), len(x)


def wrap(x):
    return (x + 180) % 360 - 180


day = (hr >= 11) & (hr <= 16) & (h.ws > 4)
night = ((hr >= 22) | (hr <= 6)) & (h.ws >= 1.0)


def modes(dd, n, center):
    """Modo E y modo O de la noche: horas a ±90° de cada eje, con el eje anclado al día del tramo."""
    e_axis = (center + 180 - 18) % 360  # el drenaje llega ~18° antes de día+180 (codo del cañón)
    de = n[np.abs(wrap(n - e_axis)) < 90]
    dw = n[np.abs(wrap(n - e_axis)) >= 90]
    return cmean(de), cmean(dw)


rows = []
for k, (a, b) in SEG.items():
    dd = d[day].loc[a:b]
    nn = d[night].loc[a:b]
    md, nd = cmean(dd)
    (me, ne), (mw, nw) = modes(dd, nn, md)
    rows.append({"tramo": k, "día": md, "n_día": nd, "noche E": me, "n_E": ne, "noche O": mw, "n_O": nw,
                 "día − noche E": wrap(md - me) if ne else np.nan, "día − noche O": wrap(md - mw) if nw else np.nan})
res = pd.DataFrame(rows).set_index("tramo")
pd.set_option("display.width", 250)
print("\nDía = 11–16 h, > 4 m/s; noche = 22–06 h, ≥ 1 m/s; dirección vectorial D1; medias vectoriales")
print(res.round(1).to_string())

# Mismo cálculo por estación del año (seca may–oct / húmeda nov–abr) para separar estacionalidad de giro
print("\nPor temporada (seca = may–oct, húmeda = nov–abr):")
rows = []
for k, (a, b) in list(SEG.items())[:4]:
    for sname, months in [("seca", [5, 6, 7, 8, 9, 10]), ("húmeda", [11, 12, 1, 2, 3, 4])]:
        sel = h.index.month.isin(months)
        dd = d[day & sel].loc[a:b]
        nn = d[night & sel].loc[a:b]
        md, nd = cmean(dd)
        if nd < 50:
            continue
        (me, ne), (mw, nw) = modes(dd, nn, md)
        rows.append({"tramo": k[:2], "temporada": sname, "día": md, "noche E": me, "n_E": ne, "noche O": mw, "n_O": nw,
                     "día − noche E": wrap(md - me), "día − noche O": wrap(md - mw)})
print(pd.DataFrame(rows).round(1).to_string(index=False))

# Ventanas mensuales en R1–R4: dispersión de (día − noche E) para ver qué cambio sería significativo
m = []
for k, (a, b) in list(SEG.items())[:4]:
    seg = h.loc[a:b]
    for mo, g in seg.groupby(pd.Grouper(freq="MS")):
        hh = g.index.hour
        dd = g.d1[(hh >= 11) & (hh <= 16) & (g.ws > 4)]
        nn = g.d1[((hh >= 22) | (hh <= 6)) & (g.ws >= 1.0)]
        md, nd = cmean(dd)
        if nd < 30:
            continue
        (me, ne), _ = modes(dd, nn, md)
        if ne >= 15:
            m.append({"tramo": k[:2], "mes": mo, "dif": wrap(md - me)})
m = pd.DataFrame(m)
print("\n(día − noche E) mensual, por tramo: media, desviación típica, n meses")
print(m.groupby("tramo").dif.agg(["mean", "std", "count"]).round(1).to_string())
