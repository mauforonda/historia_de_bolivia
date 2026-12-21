#!/usr/bin/env python3
"""Post-render: etiqueta los enlaces externos de la bibliografía.

Lee ensayo.json (campo "tipo-enlace": "ficha" o "libre") y reescribe, en cada
entrada de la bibliografía generada en _site/index.html, el enlace externo:
  - "ficha"  -> texto "Más información", clase "enlace-ficha"
  - "libre"  -> texto "Leer en línea",   clase "enlace-libre"
"""
import json, re, pathlib, sys

root = pathlib.Path(__file__).resolve().parent
html_path = root / "_site" / "index.html"
if not html_path.exists():
    sys.exit(0)

tipos = {}
for linea in (root / "ensayo.json").read_text(encoding="utf-8").splitlines():
    m_id = re.search(r'"id":"([^"]+)"', linea)
    m_t = re.search(r'"tipo-enlace":"([^"]+)"', linea)
    if m_id and m_t:
        tipos[m_id.group(1)] = m_t.group(1)

etiquetas = {"ficha": "Más información", "libre": "Leer en línea"}
html = html_path.read_text(encoding="utf-8")

def procesa_entrada(m):
    bloque = m.group(0)
    key = m.group(1)
    tipo = tipos.get(key)
    if not tipo:
        return bloque
    def enlace(a):
        attrs, href = a.group(1), a.group(2)
        if not href.startswith("http"):
            return a.group(0)
        clase = f"enlace-{tipo}"
        if "class=" in attrs:
            attrs = re.sub(r'class="([^"]*)"', lambda c: f'class="{c.group(1)} {clase}"', attrs)
        else:
            attrs = attrs + f' class="{clase}"'
        return f'<a{attrs}>{etiquetas[tipo]}</a>'
    return re.sub(r'<a((?:\s+[^>]*?)?\s+href="(https?://[^"]+)"[^>]*)>.*?</a>', enlace, bloque, flags=re.S)

# Cada entrada de la bibliografía es un bloque que empieza con id="ref-CLAVE".
nuevo = re.sub(r'(?s)<div[^>]*id="ref-([^"]+)"[^>]*>.*?(?=<div[^>]*id="ref-|</div>\s*</div>\s*</main>|$)',
               procesa_entrada, html)
if nuevo != html:
    html_path.write_text(nuevo, encoding="utf-8")
    print("enlaces.py: entradas etiquetadas:", sum(1 for k in tipos if f'id="ref-{k}"' in html))
