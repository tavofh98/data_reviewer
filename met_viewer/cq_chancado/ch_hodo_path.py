"""Recorrido horario de la tarde (15→23 h) en meses secos, con el mayor salto de una hora, para CH, CQ y Tala-1."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

con = connect_corrected(DB_PATH)
h = con.execute("select estacion_id, timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected "
                "where estacion_id in ('Camp_Quellaveco','Tala-1') and timestamp >= '2023-04-01'").df()
con.close()
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")


def path(dd, ww):
    m = (ww >= 0.5) & dd.notna()
    r = np.deg2rad(dd[m]); w = ww[m]; hr = dd[m].index.hour
    mean = (np.rad2deg(np.arctan2((w * np.sin(r)).groupby(hr).mean(), (w * np.cos(r)).groupby(hr).mean())) % 360).round()
    x = mean.loc[15:23]
    step = (np.diff(x.to_numpy()) + 180) % 360 - 180
    return " ".join(f"{int(v):3d}" for v in x), int(np.abs(step).max()), int(step.sum())


for a, b, lab in [("2023-10-08 11:00", "2023-10-31", "oct-2023 (Oizom)"), ("2024-04-01", "2024-04-30", "abr-2024 (Oizom)"),
                  ("2024-07-01", "2024-07-31", "jul-2024 (ClimaVUE)"), ("2025-07-01", "2025-07-31", "jul-2025 (ClimaVUE)"),
                  ("2026-06-01", "2026-06-30", "jun-2026 (ClimaVUE)")]:
    print(lab)
    s = rc.loc[a:b]
    p, mx, tot = path(s.direction, s.ws)
    print(f"  Chancado         {p}   mayor salto {mx:3d}°, total {tot:+d}°")
    for st in ["Camp_Quellaveco", "Tala-1"]:
        x = h[(h.estacion_id == st) & (h.timestamp >= a) & (h.timestamp <= b)].set_index("timestamp")
        if len(x) > 300:
            p, mx, tot = path(x.d, x.ws)
            print(f"  {st:16s} {p}   mayor salto {mx:3d}°, total {tot:+d}°")
