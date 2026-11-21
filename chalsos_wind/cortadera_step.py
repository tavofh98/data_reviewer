"""Fecha del cambio de dirección de Cortadera (2022→2023): resultante día y noche por quincena, con Papujune.

Sostiene la frase de la página «Cortadera cambia de régimen en septiembre de 2022 por otra causa»: sin ese
corte no hay un «antes del embalse» medible. Dirección vectorial (D1), ≥ 0.5 m/s, resultante ponderada
por velocidad; quincenas con menos de 40 horas quedan en blanco.

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/cortadera_step.py
"""
import numpy as np
import pandas as pd

from common import DB_PATH, connect_corrected

con = connect_corrected(DB_PATH)
q = ("SELECT timestamp, WS_ms_Avg ws, WindDir_D1_WVT wd, WindDir_Avg wa FROM raw.meteorologia WHERE estacion_id = ? "
     "AND timestamp > '2022-01-01' AND timestamp <= '2023-12-31'")


def monthly(station: str, col: str, hours) -> pd.Series:
    """Resultante (°) por quincena, solo con las horas dadas."""
    x = con.execute(q, [station]).df().drop_duplicates("timestamp").set_index("timestamp").dropna(subset=["ws", col])
    x = x[(x["ws"] >= 0.5) & x.index.hour.isin(hours)]
    out = {}
    for (y, m, half), g in x.groupby([x.index.year, x.index.month, x.index.day > 15]):
        r = np.deg2rad(g[col]); u, v = (g["ws"] * np.sin(r)).mean(), (g["ws"] * np.cos(r)).mean()
        out[f"{y}-{m:02d}{'b' if half else 'a'}"] = round(float(np.degrees(np.arctan2(u, v)) % 360)) if len(g) > 40 else None
    return pd.Series(out)


t = pd.DataFrame({"CO día D1": monthly("Cortadera", "wd", range(11, 17)),
                  "CO noche D1": monthly("Cortadera", "wd", range(0, 7)),
                  "PAP día D1": monthly("Papujune", "wd", range(11, 17)),
                  "PAP noche D1": monthly("Papujune", "wd", range(0, 7))})
print(t.T.to_string())
