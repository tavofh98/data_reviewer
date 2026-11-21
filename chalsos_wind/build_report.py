"""Genera chalsos_ladera.html: la página del caso «Viento de ladera en Chalsos».

Solo datos y gráficos; la interpretación vive en met_viewer/FINDINGS.md §9.

Uso (desde explorar_qaqc/), con chalsos_data.json ya completo (extract_data.py y bands.py):
    uv run python chalsos_wind/build_report.py

Entrada: template.html (HTML, CSS y JS de la página) y chalsos_data.json (datos incrustados en lugar del
marcador /*DATA*/). Salida: chalsos_wind/chalsos_ladera.html, autocontenida salvo las tipografías de
Google Fonts.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "chalsos_ladera.html"
# La plantilla es un fragmento (empieza en <title>); se le antepone lo mínimo para abrirla como página.
PREFIX = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'

data = json.loads((HERE / "chalsos_data.json").read_text(encoding="utf-8"))
template = (HERE / "template.html").read_text(encoding="utf-8")
html = PREFIX + template.replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
OUTPUT.write_text(html, encoding="utf-8")
print(OUTPUT.name, len(html) // 1024, "KB")
