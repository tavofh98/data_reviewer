"""Utilidades compartidas por los análisis de viento de Chalsos.

La reconstrucción de la dirección vectorial de Chalsos vive en wind_vector/rescue.py; aquí solo se lee su
salida (wind_vector/output/rescue_chalsos.csv.gz). El relieve es SRTM 30 m (OpenTopoData) y se guarda en
dem_cache.json, así que, con la caché, los scripts no necesitan red.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH, STATIONS  # noqa: E402
from wind_vector.rescue import output_path  # noqa: E402

__all__ = ["DB_PATH", "DEM_CACHE", "END", "HERE", "RESCUE_CSV", "ROOT", "START", "STATIONS", "angdiff",
           "connect_corrected", "dem_grid", "load_rescue", "srtm"]

# Periodo común de Chalsos y Cortadera: acaba antes del giro de Cortadera del 2026-09-13.
START, END = pd.Timestamp("2024-03-06"), pd.Timestamp("2026-09-13")
RESCUE_CSV = output_path("Chalsos")
DEM_CACHE = HERE / "dem_cache.json"

# Rejilla de relieve de 120 m alrededor de las dos estaciones (UTM 19S).
GRID_X = np.arange(317500, 326501, 120)
GRID_Y = np.arange(8092300, 8102501, 120)

_TO_LL = Transformer.from_crs("EPSG:32719", "EPSG:4326", always_xy=True)
_cache = json.loads(DEM_CACHE.read_text()) if DEM_CACHE.exists() else {}


def srtm(points) -> list[float]:
    """Altitud SRTM 30 m (OpenTopoData) para puntos UTM; solo pide a la red los que faltan en la caché."""
    keys = [f"{x:.0f},{y:.0f}" for x, y in points]
    todo = [k for k in dict.fromkeys(keys) if k not in _cache]
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        ll = [_TO_LL.transform(*map(float, k.split(","))) for k in chunk]
        url = "https://api.opentopodata.org/v1/srtm30m?locations=" + "|".join(f"{lat:.6f},{lon:.6f}" for lon, lat in ll)
        for attempt in range(6):
            try:
                results = json.load(urllib.request.urlopen(url, timeout=60))["results"]
                break
            except Exception as exc:  # límite de peticiones: esperar y reintentar
                print("reintento", exc)
                time.sleep(3 + 3 * attempt)
        else:
            raise RuntimeError("OpenTopoData no responde")
        for k, r in zip(chunk, results):
            _cache[k] = r["elevation"]
        DEM_CACHE.write_text(json.dumps(_cache))
        time.sleep(1.1)
    return [_cache[k] for k in keys]


def dem_grid() -> dict:
    """Rejilla de relieve de 120 m (fila 0 = sur) con el formato que consume la página."""
    z = srtm([(x, y) for y in GRID_Y for x in GRID_X])
    return {"x0": int(GRID_X[0]), "y0": int(GRID_Y[0]), "dx": 120, "nx": len(GRID_X), "ny": len(GRID_Y),
            "z": [round(v) for v in z]}


def angdiff(a, b):
    """Diferencia circular a − b en [−180, 180)."""
    return (np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180


def load_rescue() -> pd.DataFrame:
    """Dirección horaria reconstruida de Chalsos (columnas dir, v1, r, frac_h1, ws, n; etiqueta al final de la hora)."""
    df = pd.read_csv(RESCUE_CSV, parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
    return df.rename(columns={"direction": "dir", "resultant": "r", "records": "n"})
