"""Datos de la página chalsos_ladera.html: regímenes, pruebas de viento fuerte y radiación, y cortes de relieve.

Cortadera con la dirección vectorial de su logger (WindDir_D1_WVT); Chalsos con la reconstrucción desde
5 min de wind_vector/rescue.py (wind_vector/output/rescue_chalsos.csv.gz). Periodo común 2024-03-06 →
2026-09-13 (antes del giro de Cortadera). Velocidades y radiación de la base horaria (solo lectura).

Uso (desde explorar_qaqc/), después de drainage.py:
    uv run python chalsos_wind/extract_data.py

Salida: chalsos_wind/chalsos_data.json (sin las bandas de los cortes: las añade bands.py). Imprime las
cifras que la página cita en el texto (regímenes, transiciones, viento fuerte, radiación, cortes).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import DB_PATH, END, START, STATIONS, angdiff, connect_corrected, dem_grid, load_rescue, srtm

HERE = Path(__file__).resolve().parent
DAY, NIGHT = list(range(11, 17)), list(range(0, 7))
SECT = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]

con = connect_corrected(DB_PATH)
q = ("SELECT timestamp, WS_ms_Avg AS ws, WindDir_Avg AS wd_avg, WindDir_D1_WVT AS wd_vec, SlrW_Avg AS sr "
     "FROM raw.meteorologia WHERE estacion_id = ? AND timestamp > ? AND timestamp <= ?")
co = con.execute(q, ["Cortadera", START, END]).df().drop_duplicates("timestamp", keep="last").set_index("timestamp")
cha = con.execute(q, ["Chalsos", START, END]).df().drop_duplicates("timestamp", keep="last").set_index("timestamp")
rec = load_rescue()
rec = rec[(rec.index > START) & (rec.index <= END)]
ch = pd.DataFrame({"ws": rec["ws"], "wd": rec["dir"], "wd_arit": cha["wd_avg"].reindex(rec.index),
                   "frac_h1": rec["frac_h1"]})
co = pd.DataFrame({"ws": co["ws"], "wd": co["wd_vec"], "wd_arit": co["wd_avg"], "sr": co["sr"]})
j = ch.join(co, lsuffix="_ch", rsuffix="_co", how="inner").dropna(subset=["ws_ch", "wd_ch", "ws_co", "wd_co"])
print("horas comunes:", len(j))
out = {"period": [str(START.date()), str(END.date())], "n_hours": int(len(j)), "stations": {}}


def sector(d):
    """Índice de sector de 22.5° (0 = N)."""
    return ((np.asarray(d) + 11.25) % 360 // 22.5).astype(int)


def resultant(deg, ws):
    """Dirección y constancia de la resultante ponderada por velocidad."""
    r = np.deg2rad(deg); u, v = (ws * np.sin(r)).mean(), (ws * np.cos(r)).mean()
    return float(np.rad2deg(np.arctan2(u, v)) % 360), float(np.hypot(u, v) / ws.mean())


for name, suf in (("Chalsos", "_ch"), ("Cortadera", "_co")):
    d = j[["ws" + suf, "wd" + suf, "wd_arit" + suf]].set_axis(["ws", "wd", "arit"], axis=1)
    mov = d[d["ws"] >= 0.5]
    heat, modal, res, calm, speed, arit_err = [], [], [], [], [], []
    for h in range(24):
        x = mov[mov.index.hour == h]
        hist = pd.Series(sector(x["wd"])).value_counts(normalize=True).reindex(range(16), fill_value=0)
        heat.append([round(float(v) * 100, 1) for v in hist])
        k = int(hist.idxmax()); modal.append({"sector": k, "pct": round(float(hist.max()) * 100, 1)})
        rd, rr = resultant(x["wd"], x["ws"]); res.append({"dir": round(rd, 1), "r": round(rr, 2)})
        allh = d[d.index.hour == h]
        calm.append(round(float((allh["ws"] < 0.5).mean()) * 100, 1))
        speed.append(round(float(allh["ws"].mean()), 2))
        e = np.abs(angdiff(x["arit"], x["wd"]))
        arit_err.append(round(float(np.nanmean(e > 45)) * 100, 1))
    roses = {}
    for lab, hs in (("dia", DAY), ("noche", NIGHT)):
        x = mov[mov.index.hour.isin(hs)]
        roses[lab] = [round(float(v) * 100, 2) for v in
                      pd.Series(sector(x["wd"])).value_counts(normalize=True).reindex(range(16), fill_value=0)]
        rd, rr = resultant(x["wd"], x["ws"])
        roses[lab + "_res"] = {"dir": round(rd, 1), "r": round(rr, 2)}
        k = int(np.argmax(roses[lab])); roses[lab + "_mode"] = {"sector": k, "pct": roses[lab][k]}
    st = STATIONS[name]
    out["stations"][name] = {"x": st.easting, "y": st.northing, "z": st.z_dem, "sensor": st.sensors[0].kind,
                             "heat": heat, "modal": modal, "res": res, "calm": calm, "speed": speed,
                             "arit_err": arit_err, "roses": roses}
    print(f"\n{name}  día: modal {SECT[roses['dia_mode']['sector']]} {roses['dia_mode']['pct']} %, resultante "
          f"{roses['dia_res']}; noche: modal {SECT[roses['noche_mode']['sector']]} {roses['noche_mode']['pct']} %, "
          f"resultante {roses['noche_res']}")
    print("  modal por hora:", " ".join(f"{h}:{SECT[m['sector']]}" for h, m in enumerate(modal)))
    print("  resultante por hora:", " ".join(f"{h}:{r['dir']:.0f}/{r['r']:.2f}" for h, r in enumerate(res)))
    print("  % horas con aritmético a > 45° del vectorial:", arit_err)

# Prueba 1: viento fuerte, con direcciones vectoriales (el espejo es dirección real = 10° − lectura)
ok = j[(j["ws_ch"] >= 0.5) & (j["ws_co"] >= 0.5)].copy()
ok["diff"] = angdiff(ok["wd_ch"], ok["wd_co"])
ok["mirror"] = angdiff(ok["wd_ch"], (10 - ok["wd_co"]) % 360)
out["by_speed"] = []
for lo, hi in [(0.5, 2), (2, 4), (4, 6), (6, 8), (8, 30)]:
    x = ok[(ok["ws_co"] >= lo) & (ok["ws_co"] < hi)]
    out["by_speed"].append({"lo": lo, "hi": hi, "n": int(len(x)),
                            "same45": round(float((x["diff"].abs() < 45).mean()) * 100, 1),
                            "mirror45": round(float((x["mirror"].abs() < 45).mean()) * 100, 1),
                            "med_abs": round(float(x["diff"].abs().median()), 1)})
print("\nviento fuerte:", out["by_speed"])
strong = ok[ok["ws_co"] >= 6]
print("fuertes por hora 11–15:", round(float(strong.index.hour.isin(range(11, 16)).mean()) * 100),
      "% ; ago–nov:", round(float(strong.index.month.isin([8, 9, 10, 11]).mean()) * 100), "%",
      "; Cortadera en 230–300°:", round(float(strong["wd_co"].between(230, 300).mean()) * 100), "%")
out["strong_stats"] = {"n": int(len(strong)), "pct_11_15": round(float(strong.index.hour.isin(range(11, 16)).mean()) * 100),
                       "pct_ago_nov": round(float(strong.index.month.isin([8, 9, 10, 11]).mean()) * 100),
                       "pct_w": round(float(strong["wd_co"].between(230, 300).mean()) * 100)}
rng = np.random.default_rng(7)
weak = ok[(ok["ws_co"] < 3) & ok.index.hour.isin(DAY + NIGHT)]


def sample_points(df, n):
    """Muestra de n puntos [dirección Cortadera, dirección Chalsos, hora] para el diagrama de dispersión."""
    df = df.iloc[rng.choice(len(df), min(n, len(df)), replace=False)]
    return [[round(a), round(b), int(t.hour)] for a, b, t in zip(df["wd_co"], df["wd_ch"], df.index)]


out["scatter"] = {"strong": sample_points(strong, 400), "weak": sample_points(weak, 400),
                  "n_strong": int(len(strong)), "n_weak": int(len(weak))}

# Prueba 2: radiación (Cortadera) frente al ESE de Chalsos, 11–15 h
dd = j[j.index.hour.isin(range(11, 16))].dropna(subset=["sr"])
rows = []
for lo, hi in [(0, 400), (400, 700), (700, 900), (900, 2000)]:
    for wlo, whi in [(0, 4), (4, 6)]:
        x = dd[(dd["sr"] >= lo) & (dd["sr"] < hi) & (dd["ws_co"] >= wlo) & (dd["ws_co"] < whi)]
        rows.append({"sr": f"{lo}-{hi}", "co_ws": f"{wlo}-{whi}", "n": int(len(x)),
                     "pct_ese": round(float(x["wd_ch"].between(80, 170).mean()) * 100, 1),
                     "ch_ws": round(float(x["ws_ch"].median()), 2)})
out["rad"] = rows
print("\nradiación:", pd.DataFrame(rows).to_string(index=False))

# Relieve: rejilla, cauces y cortes por los ejes de los regímenes (resultantes día y noche), con d = 0 incluido
out["dem"] = dem_grid()
out["drainage"] = json.loads((HERE / "drainage.json").read_text(encoding="utf-8"))
dist = np.arange(-2490, 2491, 30)
assert 0 in dist
for name in ("Chalsos", "Cortadera"):
    st = out["stations"][name]
    prof = {}
    for lab in ("noche", "dia"):
        az = st["roses"][lab + "_res"]["dir"]
        # d < 0: hacia donde viene el viento (barlovento); d > 0: hacia donde va
        pts_ = [(st["x"] + (-s) * np.sin(np.deg2rad(az)), st["y"] + (-s) * np.cos(np.deg2rad(az))) for s in dist]
        z = srtm(pts_)
        prof[lab] = {"az": az, "d": dist.tolist(), "z": z}
        z0 = z[int(np.where(dist == 0)[0][0])]
        print(f"{name} corte {lab} (viene de {az:.0f}°):",
              " ".join(f"{s/1000:+.1f}:{z[i]-z0:+.0f}" for i, s in enumerate(dist) if s in (-2490, -1500, -990, -480, -240, 0, 240, 480, 990, 1500, 2490)))
    st["profiles"] = prof
(HERE / "chalsos_data.json").write_text(json.dumps(out), encoding="utf-8")
