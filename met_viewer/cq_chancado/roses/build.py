"""Rosas de viento crudas (dirección vectorial D1, sin girar) de Camp_Quellaveco por tramo sobre el relieve.

Uso (desde explorar_qaqc/): uv run python <ruta>/build.py
Salida: cq_rosas.html junto a este script.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH, STATIONS  # noqa: E402

CQ = "Camp_Quellaveco"
CX, CY = STATIONS[CQ].easting, STATIONS[CQ].northing
HALF, DX = 4440, 120
GX = np.arange(CX - HALF, CX + HALF + 1, DX)
GY = np.arange(CY - HALF, CY + HALF + 1, DX)
CACHE = HERE / "dem_cache.json"
_cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
_ll = Transformer.from_crs("EPSG:32719", "EPSG:4326", always_xy=True)


def srtm(points):
    keys = [f"{x:.0f},{y:.0f}" for x, y in points]
    todo = [k for k in dict.fromkeys(keys) if k not in _cache]
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        ll = [_ll.transform(*map(float, k.split(","))) for k in chunk]
        url = "https://api.opentopodata.org/v1/srtm30m?locations=" + "|".join(f"{la:.6f},{lo:.6f}" for lo, la in ll)
        for attempt in range(6):
            try:
                res = json.load(urllib.request.urlopen(url, timeout=60))["results"]
                break
            except Exception as exc:
                print("reintento", exc); time.sleep(3 + 3 * attempt)
        else:
            raise RuntimeError("OpenTopoData no responde")
        for k, r in zip(chunk, res):
            _cache[k] = r["elevation"]
        CACHE.write_text(json.dumps(_cache)); time.sleep(1.1)
    return [_cache[k] for k in keys]


# ---------- Relieve y drenaje D8 ----------
nx, ny = len(GX), len(GY)
z = srtm([(x, y) for y in GY for x in GX])
Z = np.array(z, float).reshape(ny, nx)
nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
rec = -np.ones((ny, nx, 2), int)
for j in range(ny):
    for i in range(nx):
        best = 0
        for dj, di in nb:
            jj, ii = j + dj, i + di
            if 0 <= jj < ny and 0 <= ii < nx:
                s = (Z[j, i] - Z[jj, ii]) / np.hypot(dj, di)
                if s > best:
                    best, rec[j, i] = s, (jj, ii)
acc = np.ones((ny, nx))
for k in np.argsort(-Z, axis=None):
    j, i = divmod(k, nx)
    bj, bi = rec[j, i]
    if bj >= 0:
        acc[bj, bi] += acc[j, i]
channels = [[int(i), int(j), int(rec[j, i][1]), int(rec[j, i][0]), int(acc[j, i])]
            for j in range(ny) for i in range(nx) if acc[j, i] >= 40 and rec[j, i][0] >= 0]

# ---------- Viento por tramo ----------
SEG = [
    ("T1", "2022-10-15", "2024-05-10"),
    ("T2", "2024-05-12", "2025-03-31"),
    ("T3", "2025-04-06", "2025-09-17"),
    ("T4", "2025-09-18", "2026-08-09"),
    ("Nuevo", "2026-11-18 12:00", "2026-12-31"),  # anemómetro nuevo; se excluye la hora del cambio (11:00)
]
con = connect_corrected(DB_PATH)
h = con.execute("select timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected where estacion_id = ? "
                "and timestamp >= '2022-10-15'", [CQ]).df().set_index("timestamp").sort_index()
con.close()


def rose(d):
    c = np.bincount(((d.to_numpy() + 11.25) % 360 // 22.5).astype(int), minlength=16)
    return [round(100 * v / c.sum(), 2) for v in c]


def resultant(d, w):
    r = np.deg2rad(d)
    u, v = (w * np.sin(r)).sum() / w.sum(), (w * np.cos(r)).sum() / w.sum()
    return round(float(np.rad2deg(np.arctan2(u, v)) % 360)), round(float(np.hypot(u, v)), 2)


periods = []
for lab, a, b in SEG:
    s = h.loc[a:b].dropna()
    hr = s.index.hour
    out = {"id": lab, "start": a[:10], "end": str(s.index.max())[:16] if lab == "Nuevo" else b}
    for name, m in [("dia", (hr >= 11) & (hr <= 16)), ("noche", hr <= 6)]:
        g = s[m]
        mov = g[g.ws >= 0.5]
        res, R = resultant(mov.d, mov.ws)
        out[name] = {"rose": rose(mov.d), "n": int(len(mov)), "calm": round(100 * (g.ws < 0.5).mean(), 1),
                     "res": res, "R": R, "modal": int(np.argmax(rose(mov.d)))}
    periods.append(out)
    print(lab, a, b, {k: (out[k]["n"], out[k]["res"], out[k]["R"], out[k]["calm"]) for k in ("dia", "noche")})

# ---------- Chancado_primario: dirección vectorial reconstruida desde 5 min (wind_vector.rescue) ----------
CH = "Chancado_primario"
rc = pd.read_csv(ROOT / "wind_vector" / "output" / "rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"],
                 index_col="TIMESTAMP").sort_index()
con = connect_corrected(DB_PATH)
ch_h = con.execute("select timestamp, WS_ms_Avg ws, WindDir_Avg d from met_corrected where estacion_id = ? "
                   "and timestamp >= '2022-12-08'", [CH]).df().set_index("timestamp").sort_index()
con.close()
CH_START = str(rc.index.min())[:10]
for out in periods:
    a, b = out["start"], out["end"] if out["id"] == "Nuevo" else out["end"] + " 23:00"
    s = rc.loc[a:b]
    if len(s) < 20:
        out["chancado"] = None
        continue
    hr = s.index.hour
    ch = {"start": max(a, CH_START)}
    for name, m in [("dia", (hr >= 11) & (hr <= 16)), ("noche", hr <= 6)]:
        mov = s[m & (s.ws >= 0.5)]
        res, R = resultant(mov.direction, mov.ws)
        hh = ch_h.loc[a:b]
        hm = (hh.index.hour >= 11) & (hh.index.hour <= 16) if name == "dia" else hh.index.hour <= 6
        ch[name] = {"rose": rose(mov.direction), "n": int(len(mov)), "calm": round(100 * (hh.ws[hm] < 0.5).mean(), 1),
                    "res": res, "R": R, "modal": int(np.argmax(rose(mov.direction)))}
        # Control: rosa con la media aritmética horaria de las mismas horas
        ar = ch_h.d.reindex(mov.index).dropna()
        print(f"  Chancado {out['id']} {name}: vectorial res {res}° n={len(mov)} | aritmética sectores S (SSE–SSO) "
              f"{sum(rose(ar)[7:10]):.1f} % frente a vectorial {sum(ch[name]['rose'][7:10]):.1f} %; N (NNO–NNE) "
              f"{sum(rose(ar)[i] for i in (15, 0, 1)):.1f} % frente a {sum(ch[name]['rose'][i] for i in (15, 0, 1)):.1f} %")
    out["chancado"] = ch

neighbours = []
for n in ["Chancado_primario", "Charaque", "Altarani", "Alto_Quellaveco", "Mina_Norte", "Minas_Sur"]:
    st = STATIONS[n]
    if abs(st.easting - CX) < HALF and abs(st.northing - CY) < HALF:
        neighbours.append({"name": n.replace("_", " "), "x": st.easting, "y": st.northing, "id": n})
print("Chancado respecto a CQ:", round(STATIONS[CH].easting - CX), "m E,", round(STATIONS[CH].northing - CY), "m N")

data = {"dem": {"x0": int(GX[0]), "y0": int(GY[0]), "dx": DX, "nx": nx, "ny": ny, "z": [round(v) for v in z]},
        "drainage": channels, "station": {"x": CX, "y": CY, "z": STATIONS[CQ].z_dem}, "periods": periods,
        "neighbours": neighbours}
html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
(HERE / "cq_rosas.html").write_text(html, encoding="utf-8")
print("cq_rosas.html", round(len(html) / 1024), "KB; vecinas en el recuadro:", [n["name"] for n in neighbours])
