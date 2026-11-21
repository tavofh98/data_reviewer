"""Red de drenaje D8 sobre la rejilla de 120 m y trayectorias de máxima pendiente alrededor de Chalsos.

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/drainage.py

Salida: chalsos_wind/drainage.json (tramos de cauce con cuenca ≥ 40 celdas, 0.58 km²), que lee
extract_data.py para el mapa de la página. Imprime también el recorrido del agua desde varios puntos
cercanos a la estación y un mapa de texto de los cauces (±3 km, N arriba).
"""
import json
from pathlib import Path

import numpy as np

from common import STATIONS, dem_grid

HERE = Path(__file__).resolve().parent
dem = dem_grid()
nx, ny, dx = dem["nx"], dem["ny"], dem["dx"]
Z = np.array(dem["z"], float).reshape(ny, nx)   # fila 0 = sur
nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
rec = -np.ones((ny, nx, 2), int)
for j in range(ny):
    for i in range(nx):
        best, bj, bi = 0, -1, -1
        for dj, di in nb:
            jj, ii = j + dj, i + di
            if 0 <= jj < ny and 0 <= ii < nx:
                s = (Z[j, i] - Z[jj, ii]) / np.hypot(dj, di)
                if s > best:
                    best, bj, bi = s, jj, ii
        rec[j, i] = (bj, bi)
order = np.argsort(-Z, axis=None)
acc = np.ones((ny, nx))
for k in order:
    j, i = divmod(k, nx)
    bj, bi = rec[j, i]
    if bj >= 0:
        acc[bj, bi] += acc[j, i]


def path(x, y, n=60):
    """Celdas (i, j) que recorre el agua desde (x, y) siguiendo la máxima pendiente."""
    i = int(round((x - dem["x0"]) / dx)); j = int(round((y - dem["y0"]) / dx))
    out = [(i, j)]
    for _ in range(n):
        bj, bi = rec[j, i]
        if bj < 0:
            break
        j, i = bj, bi; out.append((i, j))
    return out


def bearing(a, b):
    return np.degrees(np.arctan2(b[0] - a[0], b[1] - a[1])) % 360


st = STATIONS["Chalsos"]
print("acumulación en Chalsos:", acc[int(round((st.northing - dem['y0']) / dx)), int(round((st.easting - dem['x0']) / dx))])
for lab, (ox, oy) in {"estación": (0, 0), "300 m SE": (250, -170), "300 m NO": (-250, 170),
                      "300 m OSO": (-290, -70), "600 m SSO": (-200, -560)}.items():
    p = path(st.easting + ox, st.northing + oy)
    pts = [(dem["x0"] + i * dx, dem["y0"] + j * dx) for i, j in p]
    seg = [round(bearing(pts[k], pts[min(k + 4, len(pts) - 1)])) for k in range(0, min(len(pts) - 1, 24), 4)]
    print(f"  desde {lab}: cae {Z[p[0][1], p[0][0]] - Z[p[-1][1], p[-1][0]]:.0f} m en {len(p) * dx / 1000:.1f} km; "
          f"rumbo cada ~0.5 km: {seg}; acumulación final {acc[p[-1][1], p[-1][0]]:.0f} celdas")
# Cauces principales (acumulación ≥ 40 celdas = 0.58 km²) para el mapa
channels = [[int(i), int(j), int(rec[j, i][1]), int(rec[j, i][0]), int(acc[j, i])]
            for j in range(ny) for i in range(nx) if acc[j, i] >= 40 and rec[j, i][0] >= 0]
print("tramos de cauce:", len(channels))
(HERE / "drainage.json").write_text(json.dumps(channels), encoding="utf-8")
# Mapa de texto de los cauces cerca de Chalsos (±3 km), N arriba
ci, cj = int(round((st.easting - dem["x0"]) / dx)), int(round((st.northing - dem["y0"]) / dx))
for j in range(cj + 25, cj - 26, -2):
    row = ""
    for i in range(ci - 25, ci + 26, 2):
        if not (0 <= j < ny and 0 <= i < nx):
            row += " "
        elif (i, j) == (ci, cj):
            row += "@"
        elif acc[max(0, j - 1):j + 1, max(0, i - 1):i + 1].max() >= 200:
            row += "#"
        elif acc[max(0, j - 1):j + 1, max(0, i - 1):i + 1].max() >= 40:
            row += "+"
        else:
            row += "."
    print("   " + row)
