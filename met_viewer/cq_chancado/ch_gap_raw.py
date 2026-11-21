"""¿El hueco está centrado en el N del sensor (artefacto de la media aritmética de 5 min) o fijo en el terreno?

Para cada régimen: histograma de WindDir_Avg de 5 min crudo (todas las horas, ws > 0.5) en el marco del sensor;
arco vacío más largo (< 0.2 % por sector de 5°) y su centro, en el marco del sensor y en el marco alineado.
Además, % de registros cerca de 180° del sensor (150–210°), donde cae la media aritmética de un viento que cruza el N.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wind_vector.rescue import SOURCES, read_5min  # noqa: E402

s = read_5min(SOURCES["Chancado_primario"]).dropna()
s = s[s.ws > 0.5]
s = s.drop(s.loc["2023-07-06":"2023-10-08 10:00"].index, errors="ignore")
REG = [("R1 Oizom", "2022-12-08", "2024-05-08", -69), ("R2", "2024-05-10", "2024-10-01 14:00", -30),
       ("R3", "2024-10-01 16:00", "2025-02-12 11:00", -62), ("R4", "2025-02-12 19:00", "2025-12-16 10:00", -23),
       ("R5", "2025-12-16 14:00", "2026-11-30", 0)]


def empty_arc(a, thr=0.2):
    c = np.bincount((a.to_numpy() // 5).astype(int) % 72, minlength=72) / len(a) * 100
    e = np.r_[c, c] < thr
    best, start, run = 0, 0, 0
    for i, v in enumerate(e):
        run = run + 1 if v else 0
        if run > best:
            best, start = run, i - run + 1
    lo, width = (start % 72) * 5, min(best, 72) * 5
    return lo, (lo + width) % 360, width


print("régimen    giro  arco vacío (marco sensor)  centro sensor  centro alineado  %150–210° sensor  %(>300 o <60) sensor  n")
for lab, a, b, g in REG:
    x = s.loc[a:b].A
    lo, hi, w = empty_arc(x)
    c = (lo + w / 2) % 360
    print(f"{lab:9s} {g:+5d}  {lo:3d}→{hi:3d}° ({w:3d}°)          {c:5.0f}°         {(c + g) % 360:5.0f}°"
          f"          {100 * ((x > 150) & (x < 210)).mean():5.1f}            {100 * ((x > 300) | (x < 60)).mean():5.1f}      {len(x)}")
