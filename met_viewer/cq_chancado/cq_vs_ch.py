"""CQ (D1) menos Chancado (vectorial reconstruida) de día, por quincena, y eje del valle en CQ según el DEM."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH, STATIONS  # noqa: E402

con = connect_corrected(DB_PATH)
cq = con.execute("select timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected where estacion_id='Camp_Quellaveco' "
                 "and timestamp >= '2025-06-27'").df().set_index("timestamp").sort_index()
con.close()
ch = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
j = cq.join(ch[["direction", "ws"]].rename(columns={"direction": "dch", "ws": "wsch"}), how="inner").dropna()
hr = j.index.hour
j = j[(hr >= 11) & (hr <= 16) & (j.ws > 2) & (j.wsch > 2)]
j = j[(j.index < "2026-08-10") | (j.index >= "2026-11-18 12:00")]
diff = (j.d - j.dch + 180) % 360 - 180


def circ(x):
    r = np.deg2rad(x)
    return np.rad2deg(np.arctan2(np.sin(r).mean(), np.cos(r).mean())) % 360


g = pd.DataFrame({"diff": diff, "cq": j.d, "ch": j.dch}).groupby(pd.Grouper(freq="SMS"))
t = g.agg(n=("diff", "size"), dif=("diff", "mean"), sd=("diff", "std"), cq=("cq", circ), ch=("ch", circ))
t = t[t.n >= 8].round(1)
print("Día 11–16 h, ambas > 2 m/s. dif = CQ − Chancado (°)")
print(t.to_string())

# Eje del valle: cauces D8 a menos de 1.5 km de CQ, orientación axial ponderada por longitud
d = json.loads((Path(__file__).parent / "roses/cq_rosas.html").read_text(encoding="utf-8")
               .split("const D = ")[1].split(";\nconst css")[0])
dem, cx, cy = d["dem"], d["station"]["x"], d["station"]["y"]
ang, w = [], []
for i, jj, bi, bj, acc in d["drainage"]:
    x, y = dem["x0"] + i * dem["dx"], dem["y0"] + jj * dem["dx"]
    if np.hypot(x - cx, y - cy) < 1500 and acc >= 200:
        dx, dy = bi - i, bj - jj
        ang.append(np.degrees(np.arctan2(dx, dy)) % 360); w.append(np.hypot(dx, dy))
a2 = np.deg2rad(2 * np.array(ang))
axis = np.degrees(np.arctan2((w * np.sin(a2)).sum(), (w * np.cos(a2)).sum())) / 2 % 180
print(f"\nEje del cauce principal a < 1.5 km de CQ (cuenca ≥ 3 km²): {axis:.0f}° / {axis + 180:.0f}°, "
      f"sentido de bajada mayoritario: {circ(np.array(ang)):.0f}°")
