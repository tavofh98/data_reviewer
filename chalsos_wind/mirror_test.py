"""Chalsos: ¿giro o espejo? Pruebas como en Sarallenque, por trimestre (primera revisión, 2026-11-12).

Usa la dirección horaria tal cual está en la base (WindDir_Avg, promedio aritmético), no la vectorial: es la
prueba que parecía mostrar un espejo y que FINDINGS §9 corrige. La página no usa estas cifras; se conserva
para poder rehacer «lo que parecía un espejo» (constancia del ciclo 0.85–0.94 como espejo frente a 0.33–0.56
como giro, K = 4–15° frente a Cortadera, transiciones en sentido contrario).

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/mirror_test.py
"""
import numpy as np
import pandas as pd

import common  # noqa: F401  (deja explorar_qaqc/ en sys.path)
from mina_norte_wind.common import DAY, NIGHT, WD, WS, angle_diff, load_station

NEIGHBORS = ["Cortadera", "Apacheta", "DME3_Cortadera", "Cerro_Salviani", "Calientes1"]
data = {s: load_station(s, "2024-01-01", "2026-11-13")[[WS, WD]].astype(float) for s in ["Chalsos"] + NEIGHBORS}
ch = data["Chalsos"]


def cmean(deg):
    """Dirección y constancia de la media de vectores unitarios."""
    r = np.deg2rad(pd.Series(deg).dropna())
    return np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360, np.hypot(np.sin(r).mean(), np.cos(r).mean())


def cycle(df):
    """Ciclo diario de dirección (24 valores, media vectorial con ≥ 0.5 m/s)."""
    df = df[df[WS] >= 0.5].dropna()
    r = np.deg2rad(df[WD]); h = df.index.hour
    return (np.rad2deg(np.arctan2(np.sin(r).groupby(h).mean(), np.cos(r).groupby(h).mean())) % 360).reindex(range(24))


pd.set_option("display.width", 250)
# 1) ciclo diario completo
print("Ciclo diario (todo el registro, media vectorial, ≥0.5 m/s):")
cyc = pd.DataFrame({s: cycle(d) for s, d in data.items()}).round()
print(cyc.T.to_string())

# 2) por trimestre: R giro / R espejo (horario), constancia del ciclo (24 h) como diferencia o como suma, sentido de transición
rows = []
for q, g in ch.groupby(pd.Grouper(freq="QS")):
    if g[WD].notna().sum() < 24 * 30:
        continue
    cq = cycle(g)
    for n in NEIGHBORS:
        nq = data[n].loc[g.index.min():g.index.max()]
        x = g.join(nq, rsuffix="_r", how="inner").dropna()
        x = x[(x[WS] >= 1) & (x[f"{WS}_r"] >= 1)]
        if len(x) < 200:
            continue
        theta, r_rot = cmean(x[WD] - x[f"{WD}_r"])
        k, r_mir = cmean(x[WD] + x[f"{WD}_r"])
        cn = cycle(nq)
        _, cyc_rot = cmean(cq - cn); _, cyc_mir = cmean(cq + cn)
        sx, sn = angle_diff(cq, cq.shift(1)), angle_diff(cn, cn.shift(1))
        big = (sx.abs() >= 10) & (sn.abs() >= 10)
        rows.append({"trimestre": f"{q:%Y-%m}", "vecina": n, "h": len(x),
                     "R giro": round(r_rot, 2), "R espejo": round(r_mir, 2),
                     "ciclo R giro": round(cyc_rot, 2), "ciclo R espejo": round(cyc_mir, 2),
                     "θ": round(theta), "K": round(k),
                     "transición mismo sentido": f"{(np.sign(sx[big]) == np.sign(sn[big])).mean():.0%}/{int(big.sum())}"})
t = pd.DataFrame(rows)
print("\nPor trimestre y vecina:")
print(t.to_string(index=False))
print("\nResumen por trimestre (mediana de las vecinas):")
print(t.groupby("trimestre")[["R giro", "R espejo", "ciclo R giro", "ciclo R espejo", "θ", "K"]].median().round(2).to_string())

# 3) semanal desde 2026-06: dirección de noche y de día de Chalsos y Cortadera, K y θ por franja
print("\nSemanal (media vectorial, ≥1 m/s):")
rows = []
c = ch.loc["2026-06-01":]; co = data["Cortadera"].loc["2026-06-01":]
for wk, g in c.groupby(pd.Grouper(freq="W-MON", label="left")):
    r = {"semana": wk.date()}
    for p, hh in (("noche", NIGHT), ("día", DAY)):
        a = g[g.index.hour.isin(hh) & (g[WS] >= 1)][WD]
        b = co.loc[g.index.min():g.index.max()]
        b = b[b.index.hour.isin(hh) & (b[WS] >= 1)][WD]
        if len(a) > 15 and len(b) > 15:
            ma, mb = cmean(a)[0], cmean(b)[0]
            r[f"Ch {p}"], r[f"Cort {p}"], r[f"K {p}"] = round(ma), round(mb), round((ma + mb) % 360)
    rows.append(r)
print(pd.DataFrame(rows).to_string(index=False))
