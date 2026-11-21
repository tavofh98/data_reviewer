"""Pendiente local de Chalsos y Cortadera a varias escalas, y cortes por el eje NO–SE de Chalsos.

Sostiene en el texto de la página «la pendiente de los primeros 300 m cae hacia el NNE» y la lectura de
FINDINGS §9 de que la pendiente de los primeros 30–720 m sube hacia el SSO (9–20 %) sin que ningún régimen
la siga. La pendiente es el plano ajustado por mínimos cuadrados a los puntos SRTM de cada anillo.

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/slopes.py
"""
import numpy as np

from common import STATIONS, srtm

for name in ("Chalsos", "Cortadera"):
    x0, y0 = STATIONS[name].easting, STATIONS[name].northing
    print(f"\n== {name}")
    # Pendiente por anillos: plano ajustado a los puntos entre r_in y r_out (36 direcciones)
    for r_in, r_out in [(30, 90), (60, 180), (180, 360), (360, 720), (720, 1500), (1500, 3000)]:
        pts = [(x0 + r * np.sin(np.deg2rad(a)), y0 + r * np.cos(np.deg2rad(a)))
               for r in np.linspace(r_in, r_out, 4) for a in range(0, 360, 10)]
        z = np.array(srtm(pts), float)
        P = np.array(pts) - [x0, y0]
        gx, gy, _ = np.linalg.lstsq(np.c_[P, np.ones(len(P))], z, rcond=None)[0]
        up = np.degrees(np.arctan2(gx, gy)) % 360
        print(f"  {r_in:>4}-{r_out:<4} m: sube hacia {up:5.0f}°  (cae hacia {(up + 180) % 360:5.0f}°)  "
              f"pendiente {np.hypot(gx, gy) * 100:4.1f} %")

# Eje NO–SE por Chalsos (fondo del collado)
st = STATIONS["Chalsos"]
for az in (130, 150, 170):
    dist = np.arange(-3000, 3001, 30)
    z = np.array(srtm([(st.easting - s * np.sin(np.deg2rad(az)), st.northing - s * np.cos(np.deg2rad(az))) for s in dist]), float)
    # Los cortes se muestrean cada 30 m: se toma el punto más cercano a cada distancia pedida (error < 15 m).
    at = lambda s: z[np.abs(dist - s).argmin()]
    print(f"  eje {az}°↔{(az + 180) % 360}° (−: hacia {az}°):",
          " ".join(f"{s / 1000:+.1f}:{at(s) - at(0):+.0f}" for s in (-3000, -2000, -1000, -500, 0, 500, 1000, 2000, 3000)))
