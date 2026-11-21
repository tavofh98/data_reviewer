"""Sustento del sector ciego nocturno de Chancado_primario: rosas en marco del sensor y alineadas, y pruebas.

Uso (desde explorar_qaqc/): uv run python <ruta>/build.py  →  ch_sector.html junto a este script.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

# Regímenes de Chancado (saltos fechados en ch_steps_check.py) y giro diurno hacia la orientación actual
REG = [("R1", "Oizom", "2022-12-08", "2024-05-08", -69), ("R2", "ClimaVUE50", "2024-05-10", "2024-10-01 14:00", -30),
       ("R3", "ClimaVUE50", "2024-10-01 16:00", "2025-02-12 11:00", -62),
       ("R4", "ClimaVUE50", "2025-02-12 19:00", "2025-12-16 10:00", -23),
       ("R5", "ClimaVUE50", "2025-12-16 14:00", "2026-11-30", 0)]
# Giro de cada tramo de CQ hacia T4 (rot_equiv.py)
CQ_REG = [("2022-10-15", "2024-05-10", -37), ("2024-05-12", "2025-03-31", -5), ("2025-04-06", "2025-09-17", -13),
          ("2025-09-18", "2026-08-09", 0)]
GAP = (240, 30)  # sector en el marco actual

rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
con = connect_corrected(DB_PATH)
h = con.execute("select estacion_id, timestamp, WS_ms_Avg ws, coalesce(WindDir_D1_WVT, WindDir_Avg) d, AirTC_Avg t "
                "from met_corrected where estacion_id in ('Camp_Quellaveco','Altarani','Chancado_primario') "
                "and timestamp >= '2022-12-01'").df()
con.close()
P = lambda c: h.pivot(index="timestamp", columns="estacion_id", values=c).sort_index()  # noqa: E731
ws, d, t = P("ws"), P("d"), P("t")
cqa = pd.Series(np.nan, index=d.index)
for a, b, g in CQ_REG:
    m = (d.index >= a) & (d.index <= pd.Timestamp(b) + pd.Timedelta("23h"))
    cqa[m] = (d.loc[m, "Camp_Quellaveco"] + g) % 360


def rose(x, n=36):
    c = np.bincount(((np.asarray(x) + 180 / n) % 360 // (360 / n)).astype(int), minlength=n)
    return [round(100 * v / c.sum(), 2) for v in c]


def in_gap(x):
    return (x >= GAP[0]) | (x < GAP[1])


def coh(a, b):
    """Constancia de la diferencia a − b (1 = diferencia fija) y % a menos de 45° del desfase medio."""
    r = np.deg2rad(a - b)
    mu = np.arctan2(np.sin(r).mean(), np.cos(r).mean())
    return round(float(np.hypot(np.sin(r).mean(), np.cos(r).mean())), 2), \
        round(float(100 * (np.abs((np.rad2deg(r - mu) + 180) % 360 - 180) < 45).mean()))


regs = []
for lab, sensor, a, b, g in REG:
    x = rc.loc[a:b]
    x = x[x.ws >= 0.5]
    hr = x.index.hour
    nt, dy = x[hr <= 6], x[(hr >= 11) & (hr <= 16)]
    al = (nt.direction + g) % 360
    j = pd.DataFrame({"ch": al, "cq": cqa.reindex(nt.index), "wch": nt.ws,
                      "wcq": ws["Camp_Quellaveco"].reindex(nt.index)}).dropna()
    j = j[(j.wch >= 1) & (j.wcq >= 1)]
    tt = t.loc[a:b]
    dtd = (tt["Chancado_primario"] - tt["Altarani"])
    wr = (ws["Chancado_primario"] / ws["Altarani"]).loc[a:b]
    regs.append({
        "id": lab, "sensor": sensor, "start": a[:10], "end": b[:10], "rot": g, "n": int(len(nt)),
        "raw": rose(nt.direction), "aligned": rose(al), "aligned_v1": rose((nt.v1 + g) % 360),
        "day_aligned": rose((dy.direction + g) % 360),
        "gap": round(float(100 * in_gap(al).mean()), 1), "gap_v1": round(float(100 * in_gap((nt.v1 + g) % 360).mean()), 1),
        "coh": coh(j.ch, j.cq), "coh_n": int(len(j)),
        "t_noon": round(float(dtd[dtd.index.hour.isin(range(11, 16))].median()), 2),
        "t_night": round(float(dtd[dtd.index.hour <= 6].median()), 2),
        "ws_ratio_night": round(float(wr[(wr.index.hour <= 6) & (ws["Altarani"].loc[a:b] >= 1)].median()), 2),
        "ws_ratio_day": round(float(wr[wr.index.hour.isin(range(11, 17)) & (ws["Altarani"].loc[a:b] >= 1)].median()), 2),
    })
    print(lab, {k: regs[-1][k] for k in ("n", "gap", "gap_v1", "coh", "coh_n", "t_noon", "t_night", "ws_ratio_night", "ws_ratio_day")})

# CQ de noche en el mismo marco que CH (alineado a T4), mismas fechas: ¿el aire sí llega de ese sector a CQ?
cq_night = []
for lab, _, a, b, _ in REG:
    m = (cqa.index >= a) & (cqa.index <= b) & (cqa.index.hour <= 6) & (ws["Camp_Quellaveco"] >= 0.5)
    x = (cqa[m].dropna() - 56) % 360  # marco T4 de CQ → marco actual de CH (desfase diurno estable dic-2025→ago-2026)
    x = x[(x.index < "2026-08-10") | (x.index >= "2026-11-18 12:00")]
    cq_night.append(round(float(100 * in_gap(x).mean()), 1) if len(x) > 50 else None)
print("CQ noche en 240–030 (marco T4):", cq_night)

data = {"regs": regs, "gap": GAP, "cq_gap": cq_night}
html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
(HERE / "ch_sector.html").write_text(html, encoding="utf-8")
print("ch_sector.html", round(len(html) / 1024), "KB")
