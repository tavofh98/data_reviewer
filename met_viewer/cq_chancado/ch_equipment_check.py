"""Cambio de equipo de Chancado_primario el 2024-05-09: cabeceras, resolución, ráfaga, sector vacío y temperatura."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT.parent / "references"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "met_viewer"))
from corrections.store import connect_corrected  # noqa: E402
from stations import DB_PATH  # noqa: E402

# 1) Equipo: cabecera, nº de columnas, resolución de dirección, factor de ráfaga, barómetro
print("1) Equipo por fichero")
for n in ["AAQ_PCHAP_1_Table3_Oizom_v1.dat", "AAQ_PCHAP_1_Table3_Oizom_v2.dat", "AAQ_PCHAP_1_Table3_Oizom.dat.backup",
          "AAQ_PCHAP_1_Table3_Oizom.dat.1.backup", "AAQ_PCHAP_1_Table3_Oizom_v3.dat"]:
    p = REF / n
    head = p.open(encoding="utf-8", errors="replace").readline().split(",")
    df = pd.read_csv(p, skiprows=[0, 2, 3], na_values=["NAN"], low_memory=False)
    a = pd.to_numeric(df["WindDir_Avg"], errors="coerce").dropna()
    ws, wx = pd.to_numeric(df["WS_ms_Avg"], errors="coerce"), pd.to_numeric(df["WS_ms_Max"], errors="coerce")
    ok = ws > 1
    bp = pd.to_numeric(df.get("BP_mbar_Avg"), errors="coerce") if "BP_mbar_Avg" in df else pd.Series(dtype=float)
    print(f"  {n:40s} {head[5].strip(chr(34)):45s} cols={len(df.columns):3d} "
          f"%dir múltiplo de 0.2={100 * (np.isclose((a * 5) % 1, 0) | np.isclose((a * 5) % 1, 1)).mean():5.1f} "
          f"ráfaga/media (ws>1)={(wx[ok] / ws[ok]).median():.2f} BP mediana={bp.median() if len(bp) else 'sin col'}")

# 2) Sector 240–030° vacío en el marco actual, de noche, por régimen (giros del día hacia la orientación actual)
rc = pd.read_csv(ROOT / "wind_vector/output/rescue_chancado_primario.csv.gz", parse_dates=["TIMESTAMP"], index_col="TIMESTAMP")
rc = rc.drop(rc.loc["2023-07-06":"2023-10-08 10:00"].index)
rc = rc[(rc.ws >= 0.5) & (rc.index.hour <= 6)]
print("\n2) % de horas nocturnas en 240–030° (marco de la orientación actual)")
for lab, a, b, g in [("R1", "2022-12-08", "2024-05-08", -69), ("R2", "2024-05-10", "2024-10-01 14:00", -30),
                     ("R3", "2024-10-01 16:00", "2025-02-12 11:00", -62), ("R4", "2025-02-12 19:00", "2025-12-16 10:00", -23),
                     ("R5", "2025-12-16 14:00", "2026-11-30", 0)]:
    for col in ["direction", "v1"]:
        d = (rc.loc[a:b, col] + g) % 360
        print(f"  {lab} {col:9s} {100 * ((d >= 240) | (d < 30)).mean():5.1f} %  (n={len(d)})")

# 3) Temperatura CH − Altarani por hora, antes y después
con = connect_corrected(DB_PATH)
t = con.execute("select estacion_id, timestamp, AirTC_Avg t from met_corrected where estacion_id in ('Chancado_primario','Altarani') "
                "and timestamp between '2024-02-01' and '2024-08-31'").df().pivot(index="timestamp", columns="estacion_id", values="t")
con.close()
dt = (t["Chancado_primario"] - t["Altarani"])
pre, post = dt.loc["2024-03-09":"2024-05-08"], dt.loc["2024-05-10":"2024-07-09"]
print("\n3) T(CH) − T(Altarani) mediana por franja, 60 d antes / después del 2024-05-09")
for lab, hs in [("11–15 h", range(11, 16)), ("0–6 h", range(0, 7))]:
    print(f"  {lab}: {pre[pre.index.hour.isin(hs)].median():+.2f} → {post[post.index.hour.isin(hs)].median():+.2f} °C")
