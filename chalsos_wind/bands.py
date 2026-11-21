"""Cortes con banda angular (±15°, cada 5°) alrededor de los ejes día/noche.

Añade a chalsos_data.json (creado por extract_data.py) la mediana y el mínimo/máximo de los siete cortes de
cada régimen (campos med, lo y hi de cada perfil). Relieve respecto a la estación (SRTM 30 m, caché).

Uso (desde explorar_qaqc/), después de extract_data.py:
    uv run python chalsos_wind/bands.py
"""
import json
from pathlib import Path

import numpy as np

from common import srtm

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "chalsos_data.json").read_text(encoding="utf-8"))
dist = np.arange(-2490, 2491, 30)
for name, st in d["stations"].items():
    z_st = srtm([(st["x"], st["y"])])[0]
    for lab, p in st["profiles"].items():
        lines = []
        for off in range(-15, 16, 5):
            az = p["az"] + off
            z = np.array(srtm([(st["x"] - s * np.sin(np.deg2rad(az)), st["y"] - s * np.cos(np.deg2rad(az))) for s in dist]), float)
            lines.append(z - z_st)
        L = np.array(lines)
        p["med"] = np.round(np.median(L, axis=0), 1).tolist()
        p["lo"] = np.round(L.min(axis=0), 1).tolist()
        p["hi"] = np.round(L.max(axis=0), 1).tolist()
        pick = [-2490, -1500, -990, -480, -240, 0, 240, 480, 990, 1500, 2490]
        print(f"{name} {lab} (viene de {p['az']:.0f}°) mediana[min,max]:",
              " ".join(f"{s/1000:+.1f}:{np.median(L[:, k]):+.0f}[{L[:, k].min():+.0f},{L[:, k].max():+.0f}]"
                       for k, s in enumerate(dist) if s in pick))
(HERE / "chalsos_data.json").write_text(json.dumps(d), encoding="utf-8")
