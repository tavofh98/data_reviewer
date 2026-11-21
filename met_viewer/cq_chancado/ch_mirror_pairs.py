"""Giro frente a espejo entre todos los pares (Chancado, CQ, Altarani, Tala-1, Tala_Legal, Charaque), 2025-12-17 → 2026-08-09."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

A, B = "2025-12-17", "2026-08-09"
ST = ["Camp_Quellaveco", "Altarani", "Tala-1", "Tala_Legal"]
con = connect_corrected(DB_PATH)
h = con.execute(f"select estacion_id, timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected "
                f"where estacion_id in ({','.join('?' * len(ST))}) and timestamp between ? and ?", ST + [A, B]).df()
con.close()
ws = h.pivot(index="timestamp", columns="estacion_id", values="ws")
d = h.pivot(index="timestamp", columns="estacion_id", values="d")
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
d["Chancado"] = rc.direction.reindex(d.index); ws["Chancado"] = rc.ws.reindex(ws.index)


def const(x):
    r = np.deg2rad(x)
    return np.hypot(np.sin(r).mean(), np.cos(r).mean())


rows = []
for a, b in itertools.combinations(["Chancado"] + ST, 2):
    for franja, hs in [("noche 0–6", range(0, 7)), ("24 h", range(24)), ("transición 7–10 y 17–22", [7, 8, 9, 10, 17, 18, 19, 20, 21, 22])]:
        m = (ws[a] >= 1) & (ws[b] >= 1) & d[a].notna() & d[b].notna() & d.index.hour.isin(hs)
        g, e = const(d.loc[m, a] - d.loc[m, b]), const(d.loc[m, a] + d.loc[m, b])
        rows.append({"par": f"{a} · {b}", "franja": franja, "h": int(m.sum()), "giro": round(g, 2), "espejo": round(e, 2),
                     "encaja": "espejo" if e - g > 0.03 else ("giro" if g - e > 0.03 else "empate")})
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).to_string(index=False))
