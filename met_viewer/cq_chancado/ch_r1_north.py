"""¿La disparidad nocturna de Chancado 2022-12→2024-05 la crea la corrección del N de la reconstrucción?

Compara, mes a mes, la noche girada con el giro del día contra el mismo mes de la orientación actual usando tres
direcciones horarias: reconstruida (direction), media de vectores unitarios sin corregir (v1) y la de la reconstrucción
pero solo en horas sin ningún registro tomado como mezcla del N (frac_h1 == 0).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wind_vector.rescue import SOURCES, read_5min  # noqa: E402

rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
rc = rc[rc.ws >= 0.5]
K = np.exp(-0.5 * (np.arange(-30, 31) / 10) ** 2)


def hist(d):
    c = np.bincount(np.round(np.asarray(d)).astype(int) % 360, minlength=360).astype(float)
    c = np.array([np.dot(np.roll(c, -k)[np.r_[330:360, 0:31]], K) for k in range(360)])
    return c / c.sum()


def best(a, b):
    g = int(np.argmax([np.dot(np.roll(a, k), b) for k in range(360)]))
    return (g + 180) % 360 - 180


def ov(a, b, g):
    return round(float(np.minimum(np.roll(a, g), b).sum()), 2)


ref = rc.loc["2025-12-16 14:00":]
rows = []
for per, (a, b) in {"R1 22-12→24-04": ("2022-12-08", "2024-04-30"), "R2 24-05→24-09": ("2024-05-10", "2024-09-30"),
                    "R3 24-10→25-01": ("2024-10-02", "2025-01-31"), "R4 25-03→25-11": ("2025-03-01", "2025-11-30")}.items():
    x = rc.loc[a:b]
    xh = x.index.hour
    rd = hist(ref.direction[(ref.index.hour >= 11) & (ref.index.hour <= 16)])
    rn = hist(ref.direction[ref.index.hour <= 6])
    gd = best(hist(x.direction[(xh >= 11) & (xh <= 16)]), rd)
    nt = x[xh <= 6]
    row = {"periodo": per, "giro día": gd, "h noche": len(nt)}
    for col, sel in [("direction", nt.direction), ("v1 (sin corregir)", nt.v1), ("direction, solo frac_h1 = 0", nt.direction[nt.frac_h1 == 0])]:
        row[col] = ov(hist(sel), rn, gd)
    row["% noche con frac_h1 > 0"] = round((nt.frac_h1 > 0).mean() * 100)
    row["% noche >30° de v1"] = round((np.abs((nt.direction - nt.v1 + 180) % 360 - 180) > 30).mean() * 100, 1)
    rows.append(row)
pd.set_option("display.width", 250)
print("Solape de la noche (con el giro del día) frente a la orientación actual, todo el año")
print(pd.DataFrame(rows).to_string(index=False))

# Registros de 5 min de noche: ¿dónde caen los crudos en R1 frente a la actual?
print("\nRegistros crudos de 5 min, noche 0–6 h, ws > 0.5: % por bandas de WindDir_Avg")
for name, (fi, a, b) in {"R1 (v1.dat)": (0, "2022-12-08", "2023-07-05"), "actual (.dat)": (5, "2025-12-16 14:00", "2026-11-20")}.items():
    s = read_5min(SOURCES["Chancado_primario"][fi]).loc[a:b].dropna()
    s = s[(s.ws > 0.5) & (s.index.hour <= 6)]
    bands = pd.cut(s.A, [0, 45, 90, 135, 160, 200, 225, 270, 315, 360], right=False).value_counts(normalize=True).sort_index()
    print(f"  {name}: n={len(s)}  " + "  ".join(f"{str(k)}:{v * 100:.0f}%" for k, v in bands.items()))
