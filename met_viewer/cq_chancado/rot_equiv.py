"""¿Un giro rígido hace equivalentes los tramos? Mejor giro hacia la referencia, de día y de noche por separado.

Histograma de 1° suavizado (±10°) de horas ≥ 0.5 m/s; el giro maximiza la correlación circular; el solape (suma del
mínimo de dos distribuciones normalizadas, 1 = idénticas) mide cuánto se parecen tras girar.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

con = connect_corrected(DB_PATH)
cq = con.execute("select timestamp, WS_ms_Avg ws, WindDir_D1_WVT d from met_corrected where estacion_id='Camp_Quellaveco' "
                 "and timestamp >= '2022-10-15'").df().set_index("timestamp").sort_index()
con.close()
ch = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"],
                 index_col="TIMESTAMP").rename(columns={"direction": "d"})
ch = ch.drop(ch.loc["2023-07-06":"2023-10-08 10:00"].index)  # sensor congelado

K = np.exp(-0.5 * (np.arange(-30, 31) / 10) ** 2)


def hist(d):
    c = np.bincount(np.round(d.to_numpy()).astype(int) % 360, minlength=360).astype(float)
    c = np.array([np.dot(np.roll(c, -k)[np.r_[330:360, 0:31]], K) for k in range(360)])
    return c / c.sum()


def best(a, b):
    """Giro g (°) tal que a girado g coincide con b, y solape tras girar."""
    corr = [np.dot(np.roll(a, g), b) for g in range(360)]
    g = int(np.argmax(corr))
    return (g + 180) % 360 - 180, round(float(np.minimum(np.roll(a, g), b).sum()), 2), round(float(np.minimum(a, b).sum()), 2)


def run(name, s, segs, ref):
    print(f"\n{name}: giro hacia {ref} (°), solape tras girar / sin girar")
    H = {}
    for lab, a, b in segs:
        x = s.loc[a:b]
        x = x[x.ws >= 0.5]
        hr = x.index.hour
        H[lab] = {"dia": hist(x.d[(hr >= 11) & (hr <= 16)]), "noche": hist(x.d[hr <= 6]),
                  "n": ((hr >= 11) & (hr <= 16)).sum(), "nn": (hr <= 6).sum()}
    for lab in H:
        if lab == ref:
            continue
        gd, od, od0 = best(H[lab]["dia"], H[ref]["dia"])
        gn, on, on0 = best(H[lab]["noche"], H[ref]["noche"])
        on_d = round(float(np.minimum(np.roll(H[lab]["noche"], gd), H[ref]["noche"]).sum()), 2)
        print(f"  {lab:15s} día {gd:+4d}° (solape {od} / {od0}, {H[lab]['n']} h)   noche {gn:+4d}° (solape {on} / {on0}, {H[lab]['nn']} h)"
              f"   noche con el giro del día: solape {on_d}")


run("Camp_Quellaveco", cq, [("T1", "2022-10-15", "2024-05-10"), ("T2", "2024-05-12", "2025-03-31"),
                            ("T3", "2025-04-06", "2025-09-17"), ("T4", "2025-09-18", "2026-08-09"),
                            ("Nuevo", "2026-11-18 12:00", "2026-12-31")], "T4")
run("Chancado_primario (regímenes propios)", ch,
    [("R1 22-12→24-05", "2022-12-08", "2024-05-08"), ("R2 24-05→24-10", "2024-05-10", "2024-10-01 14:00"),
     ("R3 24-10→25-02", "2024-10-01 16:00", "2025-02-12 11:00"), ("R4 25-02→25-12", "2025-02-12 19:00", "2025-12-16 10:00"),
     ("R5 25-12→26-11", "2025-12-16 14:00", "2026-11-30")], "R5 25-12→26-11")
