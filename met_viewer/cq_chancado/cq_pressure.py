"""¿Los cambios de régimen del viento de Camp_Quellaveco vienen con escalones de presión o temperatura (traslado)?"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

CQ = "Camp_Quellaveco"
NB = ["Charaque", "Altarani", "Minas_Sur", "Alto_Quellaveco", "Tala-1", "Tala_Legal"]
con = connect_corrected(DB_PATH)
q = ",".join("?" * (len(NB) + 1))
h = con.execute(f"select estacion_id, timestamp, BP_mbar_Avg bp, AirTC_Avg t, WS_ms_Avg ws, "
                f"coalesce(WindDir_D1_WVT, WindDir_Avg) d from met_corrected where estacion_id in ({q}) "
                f"and timestamp >= '2022-06-01'", [CQ, *NB]).df()
con.close()
bp = h.pivot(index="timestamp", columns="estacion_id", values="bp").sort_index()
t = h.pivot(index="timestamp", columns="estacion_id", values="t").sort_index()
bp = bp.where((bp > 550) & (bp < 750))  # fuera ceros y valores imposibles

# Diferencia de presión de CQ con cada vecina (diaria); escalón = cambio de nivel de esa diferencia
dbp = bp[NB].rsub(bp[CQ], axis=0).resample("D").mean()
dt = t[NB].rsub(t[CQ], axis=0).resample("D").mean()
# Dirección diurna de CQ (11-16 h, > 4 m/s) diaria
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws").sort_index()[CQ]
d = h.pivot(index="timestamp", columns="estacion_id", values="d").sort_index()[CQ]
m = (d.index.hour >= 11) & (d.index.hour <= 16) & (ws > 4)
r = np.deg2rad(d[m])
dday = pd.DataFrame({"s": np.sin(r), "c": np.cos(r)}).resample("D").mean()
dir_day = (np.rad2deg(np.arctan2(dday.s, dday.c)) % 360)

EVENTS = {
    "2022-10-06 reubicación (referencia)": "2022-10-06",
    "2024-05-11 viento −32°": "2024-05-11",
    "2025-04 viento +8° (~04-01)": "2025-04-03",
    "2025-09-18 viento −13°": "2025-09-18",
    "2026-09-10 calibración / base": "2026-09-10",
    "2026-10-20 abatimiento": "2026-10-20",
    "2026-11-18 sensor nuevo": "2026-11-18",
}


def step(s, when, w=14):
    """Media de los w días después menos los w días antes (excluye el día del evento) y su ruido."""
    when = pd.Timestamp(when)
    a = s.loc[when - pd.Timedelta(days=w): when - pd.Timedelta(days=1)]
    b = s.loc[when + pd.Timedelta(days=1): when + pd.Timedelta(days=w)]
    if a.notna().sum() < 5 or b.notna().sum() < 2:
        return np.nan, np.nan
    sd = np.sqrt(a.var() / a.notna().sum() + b.var() / b.notna().sum())
    return b.mean() - a.mean(), sd


def dir_step(when, w=14):
    when = pd.Timestamp(when)
    a = dir_day.loc[when - pd.Timedelta(days=w): when - pd.Timedelta(days=1)].dropna()
    b = dir_day.loc[when + pd.Timedelta(days=1): when + pd.Timedelta(days=w)].dropna()
    cm = lambda x: np.rad2deg(np.arctan2(np.sin(np.deg2rad(x)).mean(), np.cos(np.deg2rad(x)).mean()))
    return (cm(b) - cm(a) + 180) % 360 - 180 if len(a) and len(b) else np.nan


rows = []
for name, when in EVENTS.items():
    row = {"evento": name, "Δdir_viento": round(dir_step(when), 1)}
    for nb in NB:
        s, e = step(dbp[nb], when)
        row[f"ΔP vs {nb}"] = f"{s:+.2f}±{e:.2f}" if pd.notna(s) else ""
    vals = [step(dt[nb], when)[0] for nb in ["Charaque", "Altarani", "Tala-1"]]
    row["ΔT vs Cha/Alt/T1"] = " ".join(f"{v:+.1f}" if pd.notna(v) else "nan" for v in vals)
    rows.append(row)
pd.set_option("display.width", 300)
print("Escalón (14 d después − 14 d antes) de la diferencia diaria CQ − vecina. Presión en mbar (≈ 13 m por mbar a 3600 m)")
print(pd.DataFrame(rows).set_index("evento").T.to_string())

# Barrido: escalones de presión frente a la mediana de las vecinas, sin fijar fechas
ref = dbp[["Charaque", "Altarani", "Minas_Sur", "Alto_Quellaveco"]].median(axis=1)
roll_a = ref.rolling(14, min_periods=8).mean()
roll_b = ref[::-1].rolling(14, min_periods=8).mean()[::-1].shift(-1)
jump = (roll_b - roll_a).dropna()
print("\nMayores escalones de presión CQ − mediana(Charaque, Altarani, Minas_Sur, Alto_Quellaveco), desde 2022-06 (mbar):")
big = jump[jump.abs() > 0.6]
# quedarse con el máximo de cada racha
out, last = [], None
for ts, v in big.items():
    if last is None or (ts - last).days > 10:
        out.append([ts, v])
    elif abs(v) > abs(out[-1][1]):
        out[-1] = [ts, v]
    last = ts
for ts, v in out:
    print(f"  {ts.date()}  {v:+.2f} mbar  (≈ {-v * 13:+.0f} m)")
print("\nRuido: desviación típica de la diferencia diaria con la mediana, 2025:", round(ref.loc["2025"].std(), 2), "mbar")
