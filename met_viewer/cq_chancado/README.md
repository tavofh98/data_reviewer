# Camp_Quellaveco y Chancado_primario: dirección del viento

Scripts de la revisión del 2026-11-20 (`FINDINGS.md` §9, apartados «Camp_Quellaveco: anemómetro nuevo del
2026-11-18» y «Chancado_primario: equipos, giros y orientación del ClimaVUE50»). Todos leen la base en solo
lectura (`met_corrected`) y, los de Chancado, la dirección reconstruida `wind_vector/output/rescue_chancado_primario.csv.gz`
(generada con `uv run python -m wind_vector.rescue Chancado_primario`).

Uso, desde `explorar_qaqc/`: `uv run python met_viewer/cq_chancado/<script>.py`

## Camp_Quellaveco

| Script | Qué sostiene |
|---|---|
| `cq_new.py` | Anemómetro nuevo frente a las vecinas: razón de velocidad, ceros, dirección diurna |
| `cq_refs.py` | Vecinas útiles como referencia (Charaque, Tala-1, Chancado) y descartadas |
| `cq_physics.py` | Validación física: terreno SRTM alrededor y ventanas de dirección de valle-montaña |
| `cq_rigid.py` | Si un giro por tramo corrige la dirección: día frente a los dos modos nocturnos (salto del 2024-05-11) |
| `cq_pressure.py` | Escalones de presión frente a las vecinas (sin traslados desde 2022-10-06) |
| `cq_night.py` | Noche de Campamento frente a Chancado y Charaque por sectores |
| `cq_vs_ch.py` | Campamento − Chancado por quincena y eje del cauce cerca de Campamento |
| `rot_equiv.py` | Un giro por tramo hace equivalentes los tramos (día y noche), en las dos estaciones |
| `roses/build.py` | Página `cq_rosas.html`: rosas por tramo sobre el relieve, con Chancado |

## Chancado_primario

| Script | Qué sostiene |
|---|---|
| `ch_steps_check.py` | Sensor congelado de 2023, saltos de dirección, escalones de presión y temperatura |
| `ch_equipment_check.py` | Cambio Oizom → ClimaVUE50 (cabeceras, resolución, ráfaga), sector vacío, T a mediodía |
| `ch_r1_split.py` | Noche del Oizom mes a mes frente al mismo mes de la orientación actual |
| `ch_r1_north.py` | Peso de la corrección del N en la noche del Oizom |
| `ch_gap_raw.py` | Arco vacío en los registros crudos de 5 min, en el marco del sensor y alineado |
| `ch_mirror.py` | Giro frente a espejo por régimen (constancia hora a hora y rosas) |
| `ch_mirror_pairs.py` | Giro frente a espejo entre todos los pares de estaciones |
| `ch_hodo.py` | Sentido de giro de la tarde, mes a mes, frente a las vecinas |
| `ch_hodo_path.py` | Recorrido hora a hora de la tarde y salto máximo |
| `blind_sector/build.py` | Página `ch_sector.html`: sector vacío, explicaciones y pruebas |

`roses/dem_cache.json` guarda las cotas SRTM descargadas de OpenTopoData para no repetir la descarga.
