"""¿El componente del NO de Chalsos de día es brisa del cuerpo de agua o westerly regional que baja?

Brisa de lago: aparece con viento regional flojo y radiación alta, y crece por la tarde.
Westerly que baja: aparece cuando Cortadera sopla fuerte del O, sin depender tanto de la radiación.
De noche, una brisa de tierra iría HACIA el agua: en Chalsos vendría del SE, no del NO.

Sostiene el 3.8 % de noches con viento del SE que cita la página y las cifras del componente ONO–NO de día
de FINDINGS §9 (la página no lo grafica). Dirección de Chalsos: reconstrucción de wind_vector/rescue.py;
Cortadera con D1 y su radiación.

Uso (desde explorar_qaqc/):
    uv run python chalsos_wind/lake_test.py
"""
import pandas as pd

from common import DB_PATH, connect_corrected, load_rescue

con = connect_corrected(DB_PATH)
co = con.execute("SELECT timestamp, WS_ms_Avg ws, WindDir_D1_WVT wd, SlrW_Avg sr FROM raw.meteorologia WHERE estacion_id='Cortadera' "
                 "AND timestamp > '2024-03-06' AND timestamp <= '2026-09-13'").df().drop_duplicates("timestamp").set_index("timestamp")
ch = load_rescue()
j = ch[["dir", "ws"]].join(co, how="inner", rsuffix="_co").dropna()
j = j[j["ws"] >= 0.5]
nw = j["dir"].between(281.25, 326.25)          # ONO + NO
w = j["dir"].between(258.75, 281.25)           # O
ese = j["dir"].between(78.75, 168.75)
print("Chalsos: % de horas por franja de procedencia, por hora")
t = pd.DataFrame({"ONO-NO": nw, "O": w, "E-SSE": ese}).groupby(j.index.hour).mean().mul(100).round(1)
print(t.T.to_string())

day = j[j.index.hour.isin(range(11, 18))]
print("\n11–17 h: % de horas con Chalsos del ONO–NO según velocidad de Cortadera y radiación")
rows = []
for lo, hi in [(0, 3), (3, 5), (5, 7), (7, 30)]:
    for slo, shi in [(0, 600), (600, 900), (900, 2000)]:
        x = day[(day["ws_co"] >= lo) & (day["ws_co"] < hi) & (day["sr"] >= slo) & (day["sr"] < shi)]
        if len(x) >= 30:
            rows.append({"Cortadera m/s": f"{lo}-{hi}", "rad W/m2": f"{slo}-{shi}", "n": len(x),
                         "% ONO-NO": round(x["dir"].between(281.25, 326.25).mean() * 100, 1),
                         "% O–NO (259–326)": round(x["dir"].between(258.75, 326.25).mean() * 100, 1),
                         "Cortadera del O (230–300)": round(x["wd"].between(230, 300).mean() * 100)})
print(pd.DataFrame(rows).to_string(index=False))

# Cuando Chalsos viene del ONO–NO de día con Cortadera floja: ¿qué hace Cortadera?
x = day[day["dir"].between(281.25, 326.25)]
print("\nHoras de día con Chalsos ONO–NO:", len(x), "| Cortadera mediana", round(x["ws_co"].median(), 2), "m/s,",
      "del O (230–300):", round(x["wd"].between(230, 300).mean() * 100), "%")
xw = x[x["ws_co"] < 3]
print("  de ellas con Cortadera < 3 m/s:", len(xw), f"({len(xw) / len(x) * 100:.0f} %)")
# Estacionalidad del componente NO de día (contraste agua-tierra mayor en estación seca, cielo despejado)
print("\n% ONO–NO 11–17 h por mes:", day.groupby(day.index.month)["dir"].apply(lambda d: round(d.between(281.25, 326.25).mean() * 100, 1)).to_dict())
night = j[j.index.hour.isin(range(0, 7))]
print("Noche 0–6 h: % del SE (112–157°, brisa de tierra hacia el agua):", round(night["dir"].between(112.5, 157.5).mean() * 100, 1),
      "| % O–NO (259–326):", round(night["dir"].between(258.75, 326.25).mean() * 100, 1))
