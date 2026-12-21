#!/usr/bin/env python3
"""Genera build/ desde index.md y ensayo.json."""

import difflib
import json
import pathlib
import re
import shutil
import unicodedata

import pypandoc
from bs4 import BeautifulSoup

SRC = pathlib.Path(__file__).resolve().parent
RAIZ = SRC.parent  # el ensayo vive en la base del repositorio
PAGINA = SRC / "pagina"
SALIDA = RAIZ / "build"

CITA = re.compile(r"\[-?@[^\]]+\]")
# Títulos posibles: "artículo" o *libro* (sin confundir con **negritas**).
TITULO = re.compile(r'"[^"\n]{4,300}"|“[^”\n]{4,300}”|(?<!\*)\*(?!\*)[^*\n]{3,300}\*(?!\*)')

PALABRA = re.compile(r"\w+")

ENLACES = {"libre": "Leer en línea", "ficha": "Más información"}


def normaliza(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    return " ".join(re.findall(r"[a-z0-9]+", texto))


def parecido(candidato, titulo):
    a, b = normaliza(candidato), normaliza(titulo)
    if not a or not b:
        return 0
    # El texto suele omitir el subtítulo o añadirlo.
    n = min(len(a), len(b))
    prefijo = difflib.SequenceMatcher(None, a[:n], b[:n], autojunk=False).ratio() if n >= 12 else 0
    return max(prefijo, difflib.SequenceMatcher(None, a, b, autojunk=False).ratio())


def busca_plano(texto, inicio, fin, titulo):
    """Busca el título escrito sin cursivas ni comillas."""
    palabras = [m for m in PALABRA.finditer(texto, inicio, fin)]
    completo = normaliza(titulo).split()
    # El texto suele omitir el subtítulo.
    principal = normaliza(re.split(r"[:.?(]", titulo)[0]).split()
    mejor = (0, 0, 0)
    for objetivo, minimo in ((completo, 0.8), (principal, 0.9)):
        n, meta = len(objetivo), " ".join(objetivo)
        if n < 2 or len(meta) < 10:
            continue
        for i in range(len(palabras)):
            for j in range(i + max(1, n - 2), min(len(palabras), i + n + 2) + 1):
                a, b = palabras[i].start(), palabras[j - 1].end()
                if set("*[]\n") & set(texto[a:b]):
                    continue
                comparador = difflib.SequenceMatcher(None, normaliza(texto[a:b]), meta, autojunk=False)
                if comparador.quick_ratio() < minimo:  # descarte rápido
                    continue
                s = comparador.ratio()
                # A igual parecido, el título más largo.
                if s >= minimo and (s, b - a) > (mejor[0], mejor[2] - mejor[1]):
                    mejor = (s, a, b)
        if mejor[0]:
            break
    return mejor


def marca_titulos(texto, refs):
    """Envuelve el título que precede a cada cita para poder estilizarlo."""
    tramos, anterior = [], 0
    for cita in CITA.finditer(texto):
        inicio = max(anterior, texto.rfind("\n", 0, cita.start()) + 1, cita.start() - 500)
        for clave in re.findall(r"@([\w][\w\-:.]*\w)", cita.group()):
            titulo = refs[clave].get("title", "")
            libres = [
                (parecido(m.group(), titulo), m.start(), m.end())
                for m in TITULO.finditer(texto, inicio, cita.start())
                if not any(m.start() < f and i < m.end() for i, f, *_ in tramos)
            ]
            mejor = max(libres, default=(0, 0, 0))
            cursiva = False
            if mejor[0] < 0.62:
                desde = max([inicio] + [f for _, f, *_ in tramos if f <= cita.start()])
                mejor = busca_plano(texto, desde, cita.start(), titulo)
                # Los libros van en cursiva aunque la transcripción la haya perdido.
                cursiva = refs[clave]["type"] == "book" and texto[mejor[1] - 1] not in '*"“'
            if mejor[0] >= 0.62:
                tramos.append((mejor[1], mejor[2], clave, cursiva))
        anterior = cita.end()
    for i, f, clave, cursiva in sorted(tramos, reverse=True):
        titulo = f"*{texto[i:f]}*" if cursiva else texto[i:f]
        texto = f'{texto[:i]}[{titulo}]{{.titulo ref="{clave}"}}{texto[f:]}'
    return texto, {clave for _, _, clave, _ in tramos}


def enlace(ref):
    tipo = ref.get("tipo-enlace")
    url = ref.get("URL") or (f"https://doi.org/{ref['DOI']}" if ref.get("DOI") else None)
    return (tipo, url) if tipo in ENLACES and url else (None, None)


def etiqueta_a(sopa, clase, href, texto="", titulo=None):
    a = sopa.new_tag("a", href=href, attrs={"class": clase, "target": "_blank", "rel": "noopener"})
    a.string = texto
    if titulo:
        a["aria-label"] = titulo
    return a


def construye():
    refs = {r["id"]: r for r in json.loads((RAIZ / "ensayo.json").read_text(encoding="utf-8"))}
    fuente = (RAIZ / "index.md").read_text(encoding="utf-8")
    _, cabecera, cuerpo = fuente.split("---\n", 2)
    meta = dict(linea.split(": ", 1) for linea in cabecera.strip().splitlines())

    cuerpo, con_titulo = marca_titulos(cuerpo, refs)

    html = pypandoc.convert_text(
        cuerpo,
        "html5",
        format="markdown",
        extra_args=[
            "--citeproc",
            "--section-divs",
            "--shift-heading-level-by=1",
            f"--bibliography={RAIZ / 'ensayo.json'}",
            f"--csl={SRC / 'chicago-nodash.csl'}",
            "--metadata=lang:es",
        ],
    )
    sopa = BeautifulSoup(html, "html.parser")

    # Bibliografía: un solo enlace externo, etiquetado según su tipo.
    for entrada in sopa.select(".csl-entry"):
        clave = entrada["id"].removeprefix("ref-")
        for a in entrada.select('a[href^="http"]'):
            a.decompose()
        # Al quitar el enlace queda ". ." al final.
        cola = entrada.contents[-1] if entrada.contents else None
        if isinstance(cola, str):
            cola.replace_with(re.sub(r"(\s*\.)?\s*$", "", cola) if cola.strip() == "." else cola.rstrip())
        tipo, url = enlace(refs[clave])
        if tipo:
            # Icono en la esquina superior derecha de la entrada.
            entrada.append(etiqueta_a(sopa, f"marca {tipo} esquina", url, titulo=ENLACES[tipo]))

    # Citas: la marca "(Autor año)" se reemplaza por un icono según el enlace.
    for cita in sopa.select("span.citation"):
        marcas = []
        for clave in cita["data-cites"].split():
            tipo, url = enlace(refs[clave])
            if url:
                marca = etiqueta_a(sopa, f"marca {tipo}", url, titulo=ENLACES[tipo])
            else:
                marca = sopa.new_tag("a", href=f"#ref-{clave}", attrs={"class": "marca cita"})
                marca["aria-label"] = "Ver cita"
            marca["data-ref"] = clave
            marcas.append(marca)
        cita.clear()
        cita.attrs = {"class": "citation"}
        cita.extend(marcas)

    for titulo in sopa.select("span.titulo"):
        titulo["data-ref"] = titulo.attrs.pop("data-ref", None) or titulo.attrs.pop("ref")

    # Cada botón va junto al título de su propia mención (una obra puede citarse
    # varias veces); sin título marcado, queda donde estaba.
    pendientes = {}
    for nodo in sopa.select("span.titulo, span.citation"):
        if "titulo" in nodo["class"]:
            pendientes[nodo["data-ref"]] = nodo
            continue
        previo = nodo.previous_sibling
        if isinstance(previo, str):
            previo.replace_with(previo.rstrip())
        for marca in nodo.find_all("a"):
            titulo = pendientes.pop(marca["data-ref"], None)
            if titulo:
                grupo = sopa.new_tag("span", attrs={"class": "citation"})
                grupo.append(marca.extract())
                titulo.insert_after(grupo)
                # Une el botón con la palabra anterior para que no salte de línea.
                grupo.insert_before("\u2060")
        if not nodo.find("a"):
            nodo.decompose()

    biblio = sopa.select_one("#refs")
    biblio.extract()
    notas = sopa.select_one("#footnotes")
    if notas:
        notas.extract()

    # La nota de agradecimientos abre el texto; se muestra junto a los autores.
    autores = meta["author"]
    nota_inicial = ""
    primera = sopa.select_one("a.footnote-ref")
    if primera and primera.parent.name == "p" and primera.parent.contents[0] is primera:
        nota_inicial = str(primera.extract())

    indice = ['<ol>']
    for sec in sopa.find_all("section", class_="level2", recursive=False):
        h = sec.find("h2")
        indice.append(f'<li><a href="#{sec["id"]}">{h.get_text()}</a>')
        subs = sec.find_all("section", class_="level3", recursive=False)
        if subs:
            indice.append('<div class="sub"><ol>')
            for sub in subs:
                indice.append(f'<li><a href="#{sub["id"]}">{sub.find("h3").get_text()}</a>')
                nietos = sub.find_all("section", class_="level4", recursive=False)
                if nietos:
                    indice.append('<div class="sub"><ol>' + "".join(
                        f'<li><a href="#{n["id"]}">{n.find("h4").get_text()}</a></li>' for n in nietos
                    ) + "</ol></div>")
                indice.append("</li>")
            indice.append("</ol></div>")
        indice.append("</li>")
    indice.append('<li><a href="#referencias">Referencias</a></li></ol>')

    total_refs = len(refs)
    total_libre = sum(1 for r in refs.values() if enlace(r)[0] == "libre")
    pct_libre = str(round(total_libre / total_refs * 100)) if total_refs else "0"

    pagina = (PAGINA / "plantilla.html").read_text(encoding="utf-8")
    valores = {
        "titulo": meta["title"],
        "autores": autores + nota_inicial,
        "total_refs": str(total_refs),
        "pct_libre": pct_libre,
        "indice": "".join(indice),
        "cuerpo": str(sopa),
        "referencias": str(biblio),
        "notas": str(notas or ""),
    }
    pagina = re.sub(r"\{\{(\w+)\}\}", lambda m: valores[m.group(1)], pagina)

    shutil.rmtree(SALIDA, ignore_errors=True)
    SALIDA.mkdir()
    (SALIDA / "index.html").write_text(pagina, encoding="utf-8")
    for nombre in ("estilo.css", "app.js"):
        shutil.copy(PAGINA / nombre, SALIDA)

    citadas = {m["data-ref"] for m in BeautifulSoup(pagina, "html.parser").select("a.marca[data-ref]")}
    print(f"{len(refs)} referencias, {len(citadas)} citadas, {len(con_titulo)} con título marcado")


if __name__ == "__main__":
    construye()
