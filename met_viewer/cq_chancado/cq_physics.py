"""Camp_Quellaveco: validación física (terreno SRTM + ventanas de valle-montaña del usuario)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "met_viewer"))
import valley_flow as vf  # noqa: E402
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH, STATIONS  # noqa: E402

CQ = "Camp_Quellaveco"
x0, y0 = STATIONS[CQ].easting, STATIONS[CQ].northing

# ---------- 1) Terreno ----------
cache = json.loads(vf.DEM_CACHE.read_text()) if vf.DEM_CACHE.exists() else {}
az = np.arange(0, 360, 15)
radii = [250, 500, 1000, 1500, 2500, 4000, 6000]
pts = [(x0, y0)] + [(x0 + r * np.sin(np.deg2rad(a)), y0 + r * np.cos(np.deg2rad(a))) for r in radii for a in az]
z = vf.srtm(pts, cache)
vf.DEM_CACHE.write_text(json.dumps(cache))
z0 = z[0]
dz = pd.DataFrame(np.array(z[1:]).reshape(len(radii), len(az)) - z0, index=radii, columns=az).round(0)
print(f"Cota SRTM en la estación: {z0:.0f} m")
print("Desnivel (m) respecto a la estación, por distancia (filas) y rumbo (columnas):")
print(dz.astype(int).to_string())

# Plano ajustado por disco: rumbo hacia el que sube el terreno
print("\nPlano ajustado (todos los puntos hasta R): rumbo de máxima subida y pendiente")
for R in [1000, 2500, 4000, 6000]:
    sel = [(p, zz) for p, zz in zip(pts, z) if np.hypot(p[0] - x0, p[1] - y0) <= R + 1]
    X = np.array([[1, p[0] - x0, p[1] - y0] for p, _ in sel]); Z = np.array([zz for _, zz in sel])
    _, gx, gy = np.linalg.lstsq(X, Z, rcond=None)[0]
    print(f"  R={R:5d} m: sube hacia {np.rad2deg(np.arctan2(gx, gy)) % 360:5.0f}°, pendiente {1000 * np.hypot(gx, gy):4.0f} m/km")

# ---------- 2) Viento ----------
con = connect_corrected(DB_PATH)
h = con.execute("select timestamp, WS_ms_Avg ws, WindDir_Avg a, WindDir_D1_WVT d1 from met_corrected "
                "where estacion_id = ? and timestamp >= '2020-01-01'", [CQ]).df().set_index("timestamp").sort_index()
con.close()
h["d"] = h.d1.fillna(h.a) % 360
hr = h.index.hour


def in_day(x):  # 260–350°
    return (x >= 260) & (x <= 350)


def in_night(x):  # 290° → 0° → 120° (pasando por el N)
    return (x >= 290) | (x <= 120)


def resultant(x, w):
    r = np.deg2rad(x)
    u, v = (w * np.sin(r)).sum() / w.sum(), (w * np.cos(r)).sum() / w.sum()
    return np.rad2deg(np.arctan2(u, v)) % 360, np.hypot(u, v) / (w.sum() / w.sum())


def modal(x, wd=15):
    c = np.bincount((x // wd).astype(int), minlength=360 // wd)
    return int(np.argmax(c) * wd + wd / 2), round(100 * c.max() / c.sum())


PERIODS = {
    "2020-01→2022-10-05 (sitio anterior)": ("2020-01-01", "2022-10-05"),
    "2022-10-06→2025-03": ("2022-10-06", "2025-03-31"),
    "abr–ago 2025": ("2025-04-01", "2025-08-31"),
    "oct-2025→ago-2026": ("2025-10-01", "2026-08-09"),
    "14-sep→18-oct 2026": ("2026-09-14", "2026-10-18"),
    "21-oct→17-nov 2026 (tras abatimiento)": ("2026-10-21", "2026-11-17"),
    "NUEVO (11-18 12h →)": ("2026-11-18 12:00", "2026-11-21"),
}
rows = []
for k, (a, b) in PERIODS.items():
    s = h.loc[a:b]
    shr = s.index.hour
    dd = s[(shr >= 11) & (shr <= 16) & (s.ws > 2)]
    nn = s[((shr <= 6) | (shr >= 22)) & (s.ws >= 0.5)]
    rd, Rd = resultant(dd.d, dd.ws)
    rn, Rn = resultant(nn.d, nn.ws)
    rows.append({
        "periodo": k,
        "dia_n": len(dd), "dia_%en_260-350": round(100 * in_day(dd.d).mean()), "dia_result": round(rd), "dia_R": round(Rd, 2),
        "dia_modal(%)": "%d (%d)" % modal(dd.d),
        "noche_n": len(nn), "noche_%en_290-120": round(100 * in_night(nn.d).mean()) if len(nn) else np.nan,
        "noche_result": round(rn) if len(nn) else np.nan, "noche_R": round(Rn, 2) if len(nn) else np.nan,
        "noche_modal(%)": "%d (%d)" % modal(nn.d) if len(nn) else "",
        "noche_%calma<0.5": round(100 * (s[(shr <= 6) | (shr >= 22)].ws < 0.5).mean()),
    })
pd.set_option("display.width", 250)
print("\nDía = 11–16 h con > 2 m/s; noche = 22–06 h con ≥ 0.5 m/s; resultante ponderada por velocidad; modal en sectores de 15°")
print(pd.DataFrame(rows).set_index("periodo").to_string())

# Rosa nocturna por sectores de 30° en los periodos clave
print("\nNoche (≥ 0.5 m/s): % por sector de 30° (centro)")
tab = {}
for k in ["2020-01→2022-10-05 (sitio anterior)", "oct-2025→ago-2026", "14-sep→18-oct 2026", "NUEVO (11-18 12h →)"]:
    a, b = PERIODS[k]; s = h.loc[a:b]; shr = s.index.hour
    nn = s[((shr <= 6) | (shr >= 22)) & (s.ws >= 0.5)].d
    c = np.bincount(((nn + 15) % 360 // 30).astype(int), minlength=12)
    tab[k] = (100 * c / c.sum()).round(0)
print(pd.DataFrame(tab, index=[f"{i*30:03d}" for i in range(12)]).T.to_string())
