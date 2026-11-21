"""¿Chancado está girado o en espejo? Constancia hora a hora de (CH − vecina) frente a (CH + vecina), por régimen.

Giro: real = lectura + g → CH − vecina ≈ constante. Espejo: real = K − lectura → CH + vecina ≈ constante.
Constancia = longitud del vector medio de la diferencia o la suma (1 = fija). Horas con ambas ≥ 1 m/s.
También el mejor ajuste de rosas (día y noche con la MISMA transformación) frente a la orientación actual.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

NB = ["Camp_Quellaveco", "Altarani", "Tala-1"]
REG = [("R1 Oizom", "2022-12-08", "2024-05-08"), ("R2", "2024-05-10", "2024-10-01 14:00"),
       ("R3", "2024-10-01 16:00", "2025-02-12 11:00"), ("R4", "2025-02-12 19:00", "2025-12-16 10:00"),
       ("R5 actual", "2025-12-16 14:00", "2026-11-30")]
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
con = connect_corrected(DB_PATH)
h = con.execute("select estacion_id, timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected "
                "where estacion_id in ('Camp_Quellaveco','Altarani','Tala-1') and timestamp >= '2022-12-01'").df()
con.close()
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws").sort_index()
d = h.pivot(index="timestamp", columns="estacion_id", values="d").sort_index()
d.loc["2026-08-10":"2026-11-18 11:00", "Camp_Quellaveco"] = np.nan


def const(x):
    r = np.deg2rad(x)
    return np.hypot(np.sin(r).mean(), np.cos(r).mean())


rows = []
for lab, a, b in REG:
    x = rc.loc[a:b]
    for franja, hs in [("día", range(11, 17)), ("noche", range(0, 7)), ("todo", range(24))]:
        row = {"régimen": lab, "franja": franja}
        for n in NB:
            j = pd.DataFrame({"ch": x.direction, "wch": x.ws, "nb": d[n].reindex(x.index), "wnb": ws[n].reindex(x.index)}).dropna()
            j = j[(j.wch >= 1) & (j.wnb >= 1) & j.index.hour.isin(hs)]
            if len(j) < 40:
                row[n] = "—"; continue
            g, m = const(j.ch - j.nb), const(j.ch + j.nb)
            row[n] = f"giro {g:.2f} / espejo {m:.2f} ({len(j)} h)"
        rows.append(row)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40)
print("Constancia hora a hora: giro = de (CH − vecina), espejo = de (CH + vecina). Mayor = esa transformación encaja.")
print(pd.DataFrame(rows).to_string(index=False))

# Rosas: la misma transformación para día y noche, frente a la orientación actual
K = np.exp(-0.5 * (np.arange(-30, 31) / 10) ** 2)


def hist(v):
    c = np.bincount(np.round(np.asarray(v)).astype(int) % 360, minlength=360).astype(float)
    c = np.array([np.dot(np.roll(c, -k)[np.r_[330:360, 0:31]], K) for k in range(360)])
    return c / c.sum()


def parts(s):
    s = s[s.ws >= 0.5]
    return s.direction[s.index.hour.isin(range(11, 17))], s.direction[s.index.hour <= 6]


rd, rn = map(hist, parts(rc.loc["2025-12-16 14:00":]))
print("\nMejor transformación única (día y noche a la vez) frente a la orientación actual; solape día / noche")
for lab, a, b in REG[:-1]:
    dd, nn = parts(rc.loc[a:b])
    best = {}
    for kind in ("giro", "espejo"):
        sc = []
        for k in range(360):
            f = (lambda v: (v + k) % 360) if kind == "giro" else (lambda v: (k - v) % 360)
            hd, hn = hist(f(dd)), hist(f(nn))
            sc.append((np.minimum(hd, rd).sum() + np.minimum(hn, rn).sum(), k, np.minimum(hd, rd).sum(), np.minimum(hn, rn).sum()))
        s, k, od, on = max(sc)
        best[kind] = f"{'+' if kind == 'giro' else 'K='}{k}°: día {od:.2f} noche {on:.2f}"
    print(f"  {lab:9s} giro {best['giro']:30s} | espejo {best['espejo']}")
