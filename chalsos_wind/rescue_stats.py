"""Cifras de la reconstrucción vectorial de Chalsos que cita la página y FINDINGS §9.

Lee la salida de `wind_vector/rescue.py` (no la recalcula) e imprime, para toda la serie y para el periodo
de la página (START → END de common.py):
- horas reconstruidas;
- % de registros de 5 min corregidos por la mezcla del norte (media de frac_h1 ponderada por registros);
- % de horas con algún registro corregido;
- % de horas en que la dirección reconstruida difiere más de 30° de la media vectorial simple de los 5 min (V1).

El error de la reconstrucción en sí (4.7° en todas las horas y 9.8° con viento del norte) no se calcula aquí:
sale de la prueba con estaciones que tienen dirección vectorial del logger, `uv run python -m
wind_vector.protocol_report`, sección 3, columna `loso|gust_ws|hgb2|t0.0`, fila «media macro».
"""
from __future__ import annotations

import numpy as np

from common import END, START, angdiff, load_rescue


def summary(h) -> dict[str, float]:
    jump = np.abs(angdiff(h["dir"].to_numpy(), h["v1"].to_numpy()))
    return {
        "horas": len(h),
        "% registros corregidos": 100 * (h["frac_h1"] * h["n"]).sum() / h["n"].sum(),
        "% horas con algún registro corregido": 100 * (h["frac_h1"] > 0).mean(),
        "% horas a > 30° de V1": 100 * (jump > 30).mean(),
    }


def main() -> None:
    h = load_rescue()
    for name, part in [("serie completa", h), (f"periodo de la página ({START} → {END})", h.loc[START:END])]:
        print(f"{name}:")
        for k, v in summary(part).items():
            print(f"  {k}: {v:,.0f}" if k == "horas" else f"  {k}: {v:.2f}")


if __name__ == "__main__":
    main()
