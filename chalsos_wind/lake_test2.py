"""Embalse situado desde la captura de Google Earth (escala: Cortadera–Chalsos = 4.09 km).

Sostiene la tabla «el embalse al que llegan los dos valles» de la página:
1. Perfil SRTM (año 2000, antes del embalse) de cada estación hacia el embalse.
2. Sentido del viento respecto al embalse: ¿de día sale de él y de noche va hacia él?
3. Cortadera desde 2020 (D1) por año, frente a Papujune (D1, lejos del embalse), para ver un cambio con el llenado.

Las posiciones del embalse salen de píxeles medidos a mano en la captura (que no está en el repo): las
constantes PX_* de abajo. Sin esa imagen no se pueden volver a medir, solo reutilizar.

Uso (desde explorar_qaqc/), después de extract_data.py y bands.py:
    uv run python chalsos_wind/lake_test2.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import DB_PATH, connect_corrected

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "chalsos_data.json").read_text(encoding="utf-8"))
dem = d["dem"]; nx, ny, dx = dem["nx"], dem["ny"], dem["dx"]; Z = np.array(dem["z"], float).reshape(ny, nx)
x0, y0 = dem["x0"], dem["y0"]
ch, co = d["stations"]["Chalsos"], d["stations"]["Cortadera"]
# Captura: Cortadera (582, 22) px, Chalsos (775, 712) px; centro del embalse ~(265, 330); brazo SE ~(390, 470); brazo NE ~(470, 130)
PX_COR, PX_CHA = np.array([582, 22]), np.array([775, 712])
PX_LAKE = {"centro": (265, 330), "brazo SE": (390, 470), "brazo NE": (470, 130)}
real = np.array([co["x"] - ch["x"], co["y"] - ch["y"]])
img = np.array([PX_COR[0] - PX_CHA[0], -(PX_COR[1] - PX_CHA[1])], float)
ang = np.arctan2(real[0], real[1]) - np.arctan2(img[0], img[1]); sc = np.hypot(*real) / np.hypot(*img)
print(f"escala {sc:.2f} m/px, giro de la imagen {np.degrees(ang):+.1f}°")


def to_utm(p):
    """Píxel de la captura → UTM, con la escala y el giro que ajustan las dos estaciones."""
    v = np.array([p[0] - PX_CHA[0], -(p[1] - PX_CHA[1])], float) * sc
    return (ch["x"] + v[0] * np.cos(ang) + v[1] * np.sin(ang), ch["y"] - v[0] * np.sin(ang) + v[1] * np.cos(ang))


lake = {k: to_utm(p) for k, p in PX_LAKE.items()}
for k, (x, y) in lake.items():
    print(f"  {k}: {x:.0f} E, {y:.0f} N")


def zb(x, y):
    """Altitud interpolada (bilineal) de la rejilla de 120 m."""
    fx, fy = (x - x0) / dx, (y - y0) / dx
    i, j = int(np.clip(np.floor(fx), 0, nx - 2)), int(np.clip(np.floor(fy), 0, ny - 2)); a, b = fx - i, fy - j
    return Z[j, i] * (1 - a) * (1 - b) + Z[j, i + 1] * a * (1 - b) + Z[j + 1, i] * (1 - a) * b + Z[j + 1, i + 1] * a * b


print("\nPerfil SRTM hacia el embalse (Δz cada ~10 % del recorrido; el embalse no existía en 2000):")
for name, st, tgt in (("Chalsos", ch, "brazo SE"), ("Chalsos", ch, "centro"), ("Cortadera", co, "brazo NE"), ("Cortadera", co, "centro")):
    tx, ty = lake[tgt]; bx, by = tx - st["x"], ty - st["y"]
    z = [zb(st["x"] + bx * t, st["y"] + by * t) for t in np.linspace(0, 1, 11)]
    z0 = zb(st["x"], st["y"])
    print(f"  {name} → {tgt}: {np.hypot(bx, by) / 1000:.1f} km a {np.degrees(np.arctan2(bx, by)) % 360:.0f}°;",
          [round(v - z0) for v in z], f"(fondo {min(z):.0f} m)")

# Sentido respecto al embalse
print("\nViento y embalse (resultantes vectoriales de la página):")
for name, st in (("Chalsos", ch), ("Cortadera", co)):
    tx, ty = lake["centro"]; brg = np.degrees(np.arctan2(tx - st["x"], ty - st["y"])) % 360
    for lab in ("dia", "noche"):
        frm = st["roses"][lab + "_res"]["dir"]
        diff = (frm - brg + 180) % 360 - 180
        sense = "viene del lado del embalse" if abs(diff) < 60 else ("va hacia el embalse" if abs(diff) > 120 else "cruzado")
        print(f"  {name} {lab}: viene de {frm:.0f}°, embalse a {brg:.0f}° → {sense} (diferencia {diff:+.0f}°)")

# Cortadera por año frente a Papujune
con = connect_corrected(DB_PATH)
q = ("SELECT timestamp, WS_ms_Avg ws, WindDir_D1_WVT wd FROM raw.meteorologia WHERE estacion_id = ? "
     "AND timestamp > '2020-01-01' AND timestamp <= '2026-09-13'")


def regime(station: str) -> pd.DataFrame:
    """Velocidad media, resultante y constancia por año y franja (día 11–16 h, noche 0–6 h)."""
    x = con.execute(q, [station]).df().drop_duplicates("timestamp").set_index("timestamp").dropna()
    x = x[x["ws"] >= 0.5]
    rows = {}
    for (yr, lab), g in x.groupby([x.index.year, np.where(x.index.hour.isin(range(11, 17)), "dia",
                                                         np.where(x.index.hour.isin(range(0, 7)), "noche", "otro"))]):
        if lab == "otro" or len(g) < 300:
            continue
        r = np.deg2rad(g["wd"]); u, v = (g["ws"] * np.sin(r)).mean(), (g["ws"] * np.cos(r)).mean()
        rows[(yr, lab)] = {"n": len(g), "ws": g["ws"].mean(), "dir": np.degrees(np.arctan2(u, v)) % 360,
                           "const": np.hypot(u, v) / g["ws"].mean()}
    return pd.DataFrame(rows).T


a, b = regime("Cortadera"), regime("Papujune")
t = a.join(b, rsuffix="_pap")
t["ratio_ws"] = t["ws"] / t["ws_pap"]
print("\nCortadera (D1) por año, frente a Papujune:")
print(t[["n", "ws", "dir", "const", "ws_pap", "dir_pap", "ratio_ws"]].astype(float).round(2).to_string())
