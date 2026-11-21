"""Camp_Quellaveco frente a las vecinas propuestas: dirección diurna dominante (sector modal) y media vectorial."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

CQ = "Camp_Quellaveco"
REFS = ["Chancado_primario", "Alto_Quellaveco", "Minas_Sur", "Sarallenque", "Sarallenque_MQG-15-02", "Tala-1", "Charaque", "Mina_Norte"]
PERIODS = {
    "abr-ago25": ("2025-04-01", "2025-08-31"),
    "nov25": ("2025-11-01", "2025-11-30"),
    "dic25-ago26": ("2025-12-01", "2026-08-09"),
    "14sep-18oct26": ("2026-09-14", "2026-10-18"),
    "NUEVO": ("2026-11-18 12:00", "2026-11-21"),
}

con = connect_corrected(DB_PATH)
q = ",".join("?" * (len(REFS) + 1))
h = con.execute(
    f"select estacion_id, timestamp, WS_ms_Avg ws, WindDir_Avg a, WindDir_D1_WVT d1 from met_corrected "
    f"where estacion_id in ({q}) and timestamp >= '2025-03-01'", [CQ, *REFS]).df()
con.close()
h["d"] = h.d1.fillna(h.a)
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws")
d = h.pivot(index="timestamp", columns="estacion_id", values="d")
day = (ws.index.hour >= 11) & (ws.index.hour <= 16)


def cmean(x):
    x = x.dropna()
    if len(x) < 5:
        return np.nan
    r = np.deg2rad(x)
    return float(np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())))


def modal(x, w=10):
    """Centro del sector modal de 10° (dirección dominante)."""
    x = x.dropna() % 360
    if len(x) < 5:
        return np.nan
    c = np.bincount((x // w).astype(int), minlength=360 // w)
    return float(np.argmax(c) * w + w / 2)


def wrap(x):
    return (x + 180) % 360 - 180


# 1) Dirección diurna absoluta mensual de cada estación (para ver saltos propios de la referencia)
ok_all = day[:, None] & (ws > 2)
mon = d.where(ok_all).resample("MS").agg(cmean) % 360
print("Dirección diurna mensual (11-16 h, >2 m/s), media vectorial:")
print(mon.round(0).to_string())

# 2) Diferencia CQ − referencia por periodo: media vectorial y sector dominante
rows = []
for ref in REFS:
    ok = day & (ws[CQ] > 2) & (ws[ref] > 2)
    dif = wrap(d[CQ] - d[ref])[ok]
    r = {"ref": ref}
    for k, (a, b) in PERIODS.items():
        x = dif.loc[a:b]
        r[f"{k}_media"] = cmean(x)
        r[f"{k}_n"] = len(x.dropna())
        m = ok & (d.index >= pd.Timestamp(a)) & (d.index <= pd.Timestamp(b) + pd.Timedelta("23h"))
        r[f"dom_CQ_{k}"] = modal(d.loc[m, CQ])
        r[f"dom_ref_{k}"] = modal(d.loc[m, ref])
    # ruido: desviación típica de la diferencia en ventanas de 2 días (dic25-ago26)
    base = dif.loc["2025-12-01":"2026-08-09"]
    w2 = base.groupby(base.index.floor("2D")).agg(cmean).dropna()
    r["sd_2d_dic-ago"] = float(np.std(wrap(w2 - cmean(base))))
    rows.append(r)
res = pd.DataFrame(rows).set_index("ref")
pd.set_option("display.width", 250)
cols_m = [c for c in res if c.endswith("_media")] + ["sd_2d_dic-ago"]
print("\nCQ − referencia, media vectorial (°):")
print(res[cols_m].round(1).to_string())
print("\nHoras emparejadas:")
print(res[[c for c in res if c.endswith("_n")]].to_string())
print("\nSector dominante (centro del sector de 10°): CQ / referencia")
for k in PERIODS:
    res[f"dom_{k}"] = res[f"dom_CQ_{k}"].map("{:.0f}".format) + " / " + res[f"dom_ref_{k}"].map("{:.0f}".format)
print(res[[f"dom_{k}" for k in PERIODS]].to_string())
