"""Comprobación de los saltos de Chancado_primario: sensor congelado, saltos de dirección, presión y temperatura."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

CH = "Chancado_primario"
NB = ["Altarani", "Tala-1", "Tala_Legal", "Charaque"]
con = connect_corrected(DB_PATH)
h = con.execute("select estacion_id, timestamp, BP_mbar_Avg bp, AirTC_Avg t, WS_ms_Avg ws, coalesce(WindDir_D1_WVT, WindDir_Avg) d "
                "from met_corrected where estacion_id in (?,?,?,?,?) and timestamp >= '2022-12-01'", [CH] + NB).df()
con.close()
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
P = lambda c: h.pivot(index="timestamp", columns="estacion_id", values=c).sort_index()  # noqa: E731
bp, t, ws, d = P("bp"), P("t"), P("ws"), P("d")


def circ(x, w=None):
    r = np.deg2rad(x); w = np.ones(len(x)) if w is None else w
    return round(float(np.rad2deg(np.arctan2((w * np.sin(r)).sum(), (w * np.cos(r)).sum())) % 360), 1)


# (a) periodo congelado
fz = rc.loc["2023-07-06":"2023-10-08"]
print("(a) 2023-07-06→10-08 rescate: horas", len(fz), "direction únicos", fz.direction.round(1).nunique(),
      "moda", fz.direction.round(1).mode().iloc[0], "| ws únicos", fz.ws.round(2).nunique(), fz.ws.round(2).mode().iloc[0])
hz = h[(h.estacion_id == CH) & (h.timestamp >= "2023-07-06") & (h.timestamp < "2023-10-08")]
print("    base horaria: T únicos", hz.t.nunique(), "ws únicos", hz.ws.nunique(), "dir únicos", hz.d.nunique())

# (b) saltos de dirección diurna ±30 d (CH vectorial; vecinas D1 o Avg)
day = rc[(rc.index.hour >= 11) & (rc.index.hour <= 16) & (rc.ws >= 0.5)]
print("\n(b) Salto ±30 d de la resultante diurna (11–16 h, ≥ 0.5 m/s)")
for ev in ["2024-05-09", "2024-10-01 15:00", "2025-02-12 15:00", "2025-12-16 12:00"]:
    e = pd.Timestamp(ev); a, b = e - pd.Timedelta("30D"), e + pd.Timedelta("30D")
    row = {"CH": round((circ(day.loc[e:b].direction, day.loc[e:b].ws) - circ(day.loc[a:e].direction, day.loc[a:e].ws) + 180) % 360 - 180, 1)}
    for n in NB:
        m = (d.index.hour >= 11) & (d.index.hour <= 16) & (ws[n] >= 0.5)
        x = d.loc[m, n].dropna()
        if len(x.loc[a:e]) > 50 and len(x.loc[e:b]) > 50:
            row[n] = round((circ(x.loc[e:b]) - circ(x.loc[a:e]) + 180) % 360 - 180, 1)
    print(" ", ev, row)

# (c) presión
bpv = bp.where((bp > 550) & (bp < 750))
print("\n(c) BP de CH: primera hora válida", bpv[CH].first_valid_index(), "| ceros antes:", int((bp[CH] == 0).sum()))
dif = bpv[NB].rsub(bpv[CH], axis=0).resample("D").mean()
for ev in ["2024-10-01", "2025-02-12", "2025-06-27", "2025-12-16"]:
    e = pd.Timestamp(ev)
    pre, post = dif.loc[e - pd.Timedelta("30D"):e - pd.Timedelta("1D")].median(), dif.loc[e + pd.Timedelta("1D"):e + pd.Timedelta("30D")].median()
    print(" ", ev, "ΔBP(CH−vecina) mbar:", (post - pre).round(2).to_dict())
lt = dif.loc["2024-11-01":"2025-01-31"].median(); lp = dif.loc["2025-03-15":"2025-06-15"].median()
print("  2025-02-12 meses lejos (nov–ene vs mar–jun):", (lp - lt).round(2).to_dict())

# (d) DTR y T frente a Altarani en 2024-05-08
dtr = (t.resample("D").max() - t.resample("D").min())
dd = (dtr[CH] - dtr["Altarani"]); dt = (t[CH] - t["Altarani"]).resample("D").mean()
e = pd.Timestamp("2024-05-09")
print("\n(d) 2024-05-09 ±15 d: ΔDTR(CH−Al)", round(dd.loc[e:e + pd.Timedelta("15D")].median() - dd.loc[e - pd.Timedelta("15D"):e].median(), 2),
      "°C; ΔT", round(dt.loc[e:e + pd.Timedelta("15D")].median() - dt.loc[e - pd.Timedelta("15D"):e].median(), 2), "°C")
