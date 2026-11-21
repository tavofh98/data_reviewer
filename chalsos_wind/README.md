# chalsos_wind

Caso «Chalsos» (viento): la estación registra el viento al revés que sus vecinas (del O de noche y del ESE
de día), lo que parecía un sensor girado o una lectura en espejo. Con direcciones vectoriales (la de
Chalsos, reconstruida desde sus 5 min) y la prueba de viento fuerte frente a Cortadera, el sensor mide bien:
es el régimen térmico de una divisoria, en la cabecera de una quebrada que drena al ESE. La interpretación
y las decisiones están en `met_viewer/FINDINGS.md` §9 («Chalsos: régimen del sitio, no espejo»); la página
`chalsos_ladera.html` solo presenta datos y gráficos.

Todos los comandos se lanzan desde `explorar_qaqc/`.

## Cómo regenerar la página

```
uv run python chalsos_wind/drainage.py       # drainage.json
uv run python chalsos_wind/extract_data.py   # chalsos_data.json (regímenes, pruebas, cortes)
uv run python chalsos_wind/bands.py          # añade las bandas de los cortes a chalsos_data.json
uv run python chalsos_wind/build_report.py   # chalsos_ladera.html
```

El orden importa: `bands.py` completa el JSON que escribe `extract_data.py`, y `build_report.py` solo
incrusta ese JSON en `template.html`. Si solo se cambia el texto o el estilo de la página, basta con editar
`template.html` y lanzar `build_report.py`. Con `dem_cache.json` presente no hace falta red; si faltan
puntos de relieve se piden a OpenTopoData y se añaden a la caché.

Si llegan 5 min nuevos de Chalsos, hay que regenerar antes la reconstrucción
(`uv run python -m wind_vector.rescue Chalsos`); `extract_data.py` la lee de
`wind_vector/output/rescue_chalsos.csv.gz` y recorta el periodo a 2024-03-06 → 2026-09-13 (antes del giro de
Cortadera), así que el resultado no cambia por horas posteriores.

## Qué hace cada script

La reconstrucción de la dirección vectorial **no se duplica**: vive en `wind_vector/rescue.py` y aquí solo
se lee su salida. Los datos horarios salen de la base (`stations.DB_PATH`, solo lectura) y el Table3 de 5 min
de Chalsos (`references/AAQ_Est_Chalsos_CR310_Table3.dat`) lo consume `wind_vector/rescue.py`.

**Generan la página**

| Fichero | Qué hace |
|---|---|
| `common.py` | Rutas, periodo común, lectura de la reconstrucción, caché SRTM (`srtm()`) y rejilla de relieve de 120 m (`dem_grid()`). |
| `drainage.py` | Drenaje D8 sobre la rejilla de 120 m, recorridos del agua desde puntos junto a la estación y cauces para el mapa. Escribe `drainage.json`. |
| `extract_data.py` | Rosas, ciclo diario, frecuencias por hora y sector, error del promedio aritmético, prueba de viento fuerte (espejo frente a coincidencia), prueba de radiación y cortes de relieve por los ejes día y noche. Escribe `chalsos_data.json` e imprime las cifras que la página cita en el texto. |
| `bands.py` | Añade a los cortes la mediana y el mínimo/máximo de siete cortes (eje ± 15°). |
| `build_report.py` | Incrusta `chalsos_data.json` en `template.html` y escribe `chalsos_ladera.html`. |
| `template.html` | HTML, CSS y JS de la página (marcador `/*DATA*/` para los datos). |
| `dem_cache.json` | Caché de SRTM 30 m (OpenTopoData), 13 k puntos; la lee y amplía `common.srtm()`. |

**Sostienen cifras del texto de la página (no entran en su generación)**

| Fichero | Cifras que respalda |
|---|---|
| `lake_test2.py` | Tabla del embalse (rumbo, distancia y desnivel hasta él, sentido del viento) y régimen anual de Cortadera frente a Papujune (día 256–264°, noche 87–92°, razón de velocidad 1.59–1.64). Las posiciones del embalse salen de píxeles medidos a mano en una captura de Google Earth que no está en el repo (constantes `PX_*`). |
| `lake_test.py` | El 3.8 % de noches de Chalsos con viento del SE y las cifras del componente ONO–NO de día de FINDINGS §9. |
| `cortadera_step.py` | El cambio de régimen de Cortadera en la segunda quincena de 2022-09 («por otra causa»). |
| `rescue_stats.py` | Cifras de la reconstrucción: 3.89 % de registros de 5 min corregidos y 7.09 % de horas a más de 30° de la media simple de los 5 min en el periodo de la página (3.99 % y 7.11 % en la serie completa). |
| `slopes.py` | Pendiente local por anillos (los primeros 300 m caen hacia el NNE; los primeros 30–720 m suben hacia el SSO, 9–20 %) y cortes por el eje NO–SE de Chalsos. |

**Otros (no alimentan la página)**

| Fichero | Para qué se conserva |
|---|---|
| `mirror_test.py` | Primera revisión (2026-11-12) con `WindDir_Avg` aritmético: lo que parecía un espejo (constancia del ciclo, K por trimestre y vecina, sentido de las transiciones). FINDINGS §9 lo corrige; se deja para poder rehacer esa lectura. |
| `hourly_h4.py` | Modelo horario H4 entrenado con el 60 % inicial de la reconstrucción de Chalsos. Reproduce la fila de Chalsos de `wind_vector/INFORME.md` §3.9. Necesita los conjuntos alineados de `wind_vector`. |

## Cifras de la página y su origen

- Reproducidas por `extract_data.py`, `bands.py`, `slopes.py`, `lake_test*.py`, `cortadera_step.py` y `rescue_stats.py`: regímenes
  y transiciones, error del aritmético (22–36 % a 7–9 h en Chalsos; 16–28 % a 18–22 h en Cortadera), prueba de
  viento fuerte (n = 282 con Cortadera ≥ 6 m/s; 82 % de 11 a 15 h; 60 % de agosto a noviembre), radiación,
  cortes (−56 m a 240 m, −146 m a 1 km, etc.), velocidad nocturna (1.2 frente a 2.4 m/s) y la tabla del embalse.
- En otro módulo del repo: el error horario de la reconstrucción (4.7° en todas las horas, 9.8° con viento del
  norte; estaciones con dirección vectorial del logger, no Chalsos) sale de
  `uv run python -m wind_vector.protocol_report`, sección 3, columna `loso|gust_ws|hgb2|t0.0`, fila «media macro»
  (4.66° y 9.84°; con la primera versión V1, 10.16° y 34.48°). El giro de −73° de Cortadera desde 2026-09-13 viene
  de la capa `corrections/`.
- Sin dato en el repo: la altura del anemómetro de Chalsos (la página dice que no está verificada) y la captura de
  Google Earth con la que se midieron a mano las posiciones del embalse (constantes `PX_*` de `lake_test2.py`). No
  se guardó en disco en la sesión de origen (`crop1.png` y `crop2.png` eran capturas de la propia página).

## Qué se descartó y por qué

- **`reconstruct_chalsos.py` y `chalsos_reconstructed.csv.gz`**: duplicaban `wind_vector/rescue.py`. Se comprobó
  que `wind_vector/output/rescue_chalsos.csv.gz` es idéntico (22 813 h, diferencia máxima de 0.0° en dirección,
  velocidad y fracción corregida), así que se lee ese. `verify_rescue.py` (compara `met_corrected` con esa
  reconstrucción) queda sin objeto.
- **`extract.py`** (versión 1 de los datos): su rosa, ciclo, prueba de viento fuerte y anillos usaban
  `WindDir_Avg` aritmético y fueron sustituidos por `extract_data.py`. De él solo sobrevive la rejilla de relieve
  de 120 m, que ahora genera `common.dem_grid()` desde la caché en vez de pasar por `chalsos_data.json`.
- **`daytest.py`, `radtest.py`, `estimators.py`** y sus JSON: pruebas previas con dirección aritmética; la prueba
  de radiación y el error del aritmético definitivos están en `extract_data.py`.
- **`lake_geo.py`**: primer intento de ubicar el embalse con el mínimo de la rejilla, antes de la captura;
  sustituido por `lake_test2.py`.
- **`look.py`, `tables.py`, `verify_rescue.py`**: inspecciones de una vez (mapa de texto del relieve, tablas de la
  base, cotejo con el scratchpad).
- **`preview.html`**: copia de la página con `<!doctype>` para abrirla fuera de la plataforma de borradores;
  `build_report.py` ya antepone ese prefijo.
- **`shot.png`, `crop1.png`, `crop2.png`, `prof/`**: capturas y un perfil de navegador. Sin valor.
- **`chalsos_data.json` original (v1), `chalsos_data_v2.json`**: intermedios; el actual `chalsos_data.json`
  equivale a la v2.
- **`chalsos_cols.py`** (columnas horarias con dato) y, en la sesión anterior, **`chalsos.py`**,
  **`terrain_chalsos.py`**, **`dem_chalsos.json`**: `chalsos.py` pasó a `mirror_test.py`; el terreno por anillos de
  16 direcciones de `terrain_chalsos.py` es la lectura que FINDINGS §9 sustituyó el 2026-11-13.

## Estado de la ejecución (2026-11-20)

Todos los scripts corren con `uv run python`. Observaciones:

- `chalsos_data.json` regenerado es idéntico en contenido al `chalsos_data_v2.json` original, y
  `chalsos_ladera.html` coincide byte a byte con la `preview.html` original salvo una etiqueta `<meta>` propia de
  la plataforma de borradores, que se quitó. La página original (`chalsos_ladera.html`) era un fragmento sin
  `<!doctype>`; esta lleva el prefijo mínimo.
- `slopes.py` falla en el original en la última línea (pide cortes a −2000 m, que no es múltiplo del paso de
  30 m). Aquí toma el punto más cercano (error < 15 m).
- `hourly_h4.py` reproduce la fila de Chalsos de INFORME §3.9 con diferencias pequeñas (13 686 h de
  entrenamiento frente a 13 684; H4 por hora 10.3, mes medio 10.9 frente a 11.1, mes peor 18.2 frente a 17.2):
  el conjunto alineado y la base han cambiado desde entonces.
- Al correr `slopes.py` se añadieron puntos nuevos a `dem_cache.json` (los anillos de Cortadera y los cortes
  NO–SE no estaban todos cacheados).
- En consola de Windows, los acentos de las salidas salen mal salvo con `PYTHONIOENCODING=utf-8`.
