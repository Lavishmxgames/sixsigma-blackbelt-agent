#!/usr/bin/env python3
"""Qué sigue en un proyecto, según su estado.md y la fecha de hoy.

Uso: python herramientas/siguientes_pasos.py proyectos/<proyecto>/estado.md [--hoy AAAA-MM-DD] [--json]

Lee las tablas "Cronograma" y "Entregables por fase" y la lista "Alertas abiertas" de estado.md. Dice la fase
actual, la fase que tocaría por el calendario, los días para la fecha meta, las alertas abiertas y los
siguientes 3 pasos. Solo cuenta días y lee lo escrito: lo que falta en estado.md lo dice, no lo supone.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ESTADOS = ("Pendiente", "En curso", "Listo", "No aplica")
ABIERTOS = ("pendiente", "en curso")
PASOS = 3
SECCIONES = ("Cronograma", "Entregables por fase", "Alertas abiertas")


def clave(texto: str) -> str:
    """Compare names ignoring capital letters, Markdown bold and repeated spaces."""
    return " ".join(texto.replace("*", "").split()).casefold()


def secciones(texto: str) -> dict[str, list[str]]:
    """Lines of each "## " section, keyed by its title, without HTML comments."""
    partes: dict[str, list[str]] = {"": []}
    actual = ""
    for linea in re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL).splitlines():
        if linea.startswith("## "):
            actual = clave(linea[3:])
            if actual in partes and actual in map(clave, SECCIONES):
                sys.exit(f"Error: la sección \"{linea[3:].strip()}\" está dos veces en estado.md. Junta las dos en una")
            partes[actual] = []
        else:
            partes[actual].append(linea.strip())
    return partes


def celdas_de(linea: str) -> list[str]:
    """Cells of a Markdown row. "\\|" is a bar inside a cell, not the end of it."""
    partes = re.split(r"(?<!\\)\|", re.sub(r"^\|+|(?<!\\)\|+$", "", linea))
    return [c.strip().replace("\\|", "|") for c in partes]


TITULO = re.compile(r"#{1,6}(\s|$)")  # "#3 lote" is not a heading: Markdown asks for a space


def tabla(lineas: list[str], seccion: str, columnas: tuple[str, ...]) -> list[dict[str, str]]:
    """Rows of the Markdown table of a section. Anything that cannot be read stops with a message."""
    lineas = [l for l in lineas if l]
    con_barra = [i for i, l in enumerate(lineas) if l.startswith("|")]
    rotas = [l for i, l in enumerate(lineas) if not l.startswith("|") and not TITULO.match(l)
             and ("|" in l or (con_barra and con_barra[0] < i < con_barra[-1]))]
    if rotas:
        sys.exit(f"Error: en \"{seccion}\" esta fila no empieza con \"|\": {rotas[0]}")
    filas = [(l, celdas_de(l)) for l in lineas if l.startswith("|")]
    if not filas:
        sys.exit(f"Error: \"{seccion}\" no tiene tabla")
    encabezado = [clave(c) for c in filas[0][1]]
    faltan = [c for c in columnas if clave(c) not in encabezado]
    if faltan:
        sys.exit(f"Error: en \"{seccion}\" faltan las columnas: {', '.join(faltan)}")
    if len(filas) < 2 or not all(re.fullmatch(r":?-+:?", c) for c in filas[1][1]):
        sys.exit(f"Error: en \"{seccion}\" falta la línea |---| debajo del encabezado")
    datos = []
    for linea, celdas in filas[2:]:
        if not any(celdas):
            continue
        if len(celdas) != len(encabezado):
            sys.exit(f"Error: en \"{seccion}\" esta fila no tiene {len(encabezado)} celdas: {linea}")
        datos.append(dict(zip(encabezado, celdas)))
    return datos


def fecha(texto: str, donde: str) -> date | None:
    if not texto:
        return None
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            raise ValueError
        return date.fromisoformat(texto)
    except ValueError:
        sys.exit(f"Error: fecha '{texto}' en {donde}. Escríbela como AAAA-MM-DD")


def resumen(texto: str, hoy: date) -> dict:
    partes = secciones(texto)
    faltan = [s for s in SECCIONES if clave(s) not in partes]
    campos = {clave(l.split("|")[1]): l.split("|")[2].strip() for l in partes[""] if l.count("|") >= 3}
    fase = campos.get("fase actual", "").replace("*", "").strip()

    cronograma = []
    if "cronograma" in partes:
        for f in tabla(partes["cronograma"], "Cronograma", ("Fase", "Fecha meta")):
            cronograma.append((f["fase"].replace("*", "").strip(), fecha(f["fecha meta"], "Cronograma")))
    fases = [clave(nombre) for nombre, _ in cronograma]
    actual = fases.index(clave(fase)) if clave(fase) in fases else None
    meta = cronograma[actual][1] if actual is not None else None

    # The calendar phase is only known when no earlier phase lacks its date
    segun_calendario, sin_fecha, vencido = None, [], False
    for nombre, m in cronograma:
        if m is None:
            sin_fecha.append(nombre)
        elif m >= hoy:
            segun_calendario = None if sin_fecha else nombre
            break
    else:
        vencido = bool(cronograma) and not sin_fecha

    entregables = []
    if "entregables por fase" in partes:
        entregables = tabla(partes["entregables por fase"], "Entregables por fase", ("Fase", "Entregable", "Estado"))
    for e in entregables:
        if clave(e["estado"]) not in [clave(x) for x in ESTADOS]:
            sys.exit(f"Error: estado '{e['estado']}' de '{e['entregable']}'. Usa: {', '.join(ESTADOS)}")
        if cronograma and clave(e["fase"]) not in fases:
            sys.exit(f"Error: el entregable '{e['entregable']}' tiene la fase '{e['fase']}', que no está en el "
                     "Cronograma. Escribe la fase en cada fila, igual que en el Cronograma")

    pasos = []
    if actual is not None:
        # Open work of the current phase and of earlier ones comes first, in phase order
        for i, (nombre, _) in enumerate(cronograma[:actual + 1]):
            pasos += [f"{nombre}: {e['entregable']} ({e['estado']})" for e in entregables
                      if clave(e["fase"]) == fases[i] and clave(e["estado"]) in ABIERTOS]
        # A tollgate is only suggested when the deliverables of the phase could be read
        if len(pasos) < PASOS and any(clave(e["fase"]) == fases[actual] for e in entregables):
            pasos.append(f"Tollgate de {cronograma[actual][0]}")

    alertas = []
    for linea in partes.get("alertas abiertas", []):
        if TITULO.match(linea) or re.fullmatch(r"(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,}", linea):
            continue  # a subheading or a horizontal rule, not an alert
        m = re.fullmatch(r"(?:[-*+]\s*)?(?:\[\s*([xX]?)\s*\]\s*)?(.*)", linea)
        if linea and not m.group(1) and m.group(2):
            alertas.append(m.group(2))
    return {
        "hoy": hoy.isoformat(),
        "fase_actual": fase or None,
        "fecha_meta": meta.isoformat() if meta else None,
        "dias_para_la_meta": (meta - hoy).days if meta else None,
        "fase_segun_calendario": segun_calendario,
        "fases_sin_fecha": sin_fecha,
        "cronograma_vencido": vencido,
        "alertas": alertas,
        "siguientes_pasos": pasos[:PASOS],
        "secciones_que_faltan": faltan,
        "secciones_con_otro_nivel": [s for s in faltan if re.search(
            rf"^(?:#|###+)[ \t]*{re.escape(s)}[ \t]*$", texto, flags=re.MULTILINE | re.IGNORECASE)],
        "fase_fuera_del_cronograma": bool(cronograma) and actual is None,
    }


def texto_de(r: dict) -> str:
    lineas = [f"Hoy: {r['hoy']}", f"Fase actual: {r['fase_actual'] or 'sin escribir en estado.md'}"]
    dias = r["dias_para_la_meta"]
    if dias is None:
        lineas.append("Fecha meta de la fase: sin escribir en estado.md")
    elif dias >= 0:
        lineas.append(f"Fecha meta de la fase: {r['fecha_meta']} (faltan {dias} días)")
    else:
        lineas.append(f"Fecha meta de la fase: {r['fecha_meta']} (vencida hace {-dias} días)")
    if r["fase_segun_calendario"]:
        lineas.append(f"Fase que tocaría por el calendario: {r['fase_segun_calendario']}")
    elif r["cronograma_vencido"]:
        lineas.append("Todas las fechas meta del cronograma ya pasaron")
    if r["fases_sin_fecha"]:
        lineas.append(f"Fases sin fecha meta: {', '.join(r['fases_sin_fecha'])}")
    if r["fase_fuera_del_cronograma"]:
        lineas.append("La fase actual no está en el cronograma: revisa cómo está escrita")
    if r["secciones_que_faltan"]:
        lineas.append(f"Faltan en estado.md las secciones: {', '.join(r['secciones_que_faltan'])}")
    if r["secciones_con_otro_nivel"]:
        lineas.append(f"Están escritas con otro nivel de título: {', '.join(r['secciones_con_otro_nivel'])}. "
                      "Escríbelas con \"## \"")
    lineas.append("Alertas abiertas:" if r["alertas"] else "Alertas abiertas: ninguna escrita")
    lineas += [f"* {a}" for a in r["alertas"]]
    lineas.append("Siguientes pasos:" if r["siguientes_pasos"] else "Siguientes pasos: no se pueden leer de estado.md")
    lineas += [f"{n}. {p}" for n, p in enumerate(r["siguientes_pasos"], 1)]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("estado", help="ruta del estado.md del proyecto")
    ap.add_argument("--hoy", help="fecha a usar como hoy, AAAA-MM-DD (por defecto, la del equipo)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    p = Path(args.estado)
    if not p.is_file():
        sys.exit(f"Error: no existe el archivo '{args.estado}'")
    try:
        texto = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        sys.exit(f"Error: '{args.estado}' no está en UTF-8")
    hoy = fecha(args.hoy, "--hoy") if args.hoy else date.today()
    r = resumen(texto, hoy)
    print(json.dumps(r, ensure_ascii=False, indent=2) if args.json else texto_de(r))


if __name__ == "__main__":
    main()
