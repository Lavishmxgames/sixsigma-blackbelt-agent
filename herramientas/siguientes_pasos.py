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


def secciones(texto: str) -> dict[str, list[str]]:
    """Lines of each "## " section, without HTML comments."""
    partes: dict[str, list[str]] = {"": []}
    actual = ""
    for linea in re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL).splitlines():
        if linea.startswith("## "):
            actual = linea[3:].strip()
            partes[actual] = []
        else:
            partes[actual].append(linea.strip())
    return partes


def tabla(lineas: list[str]) -> list[dict[str, str]]:
    """Rows of the first Markdown table in the lines, keyed by the header."""
    filas = [[c.strip() for c in l.strip("|").split("|")] for l in lineas if l.startswith("|")]
    if len(filas) < 3:
        return []
    return [dict(zip(filas[0], fila)) for fila in filas[2:]]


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
    faltan = [s for s in ("Cronograma", "Entregables por fase", "Alertas abiertas") if s not in partes]
    campos = {l.split("|")[1].strip(): l.split("|")[2].strip()
              for l in partes[""] if l.count("|") >= 3}
    fase = campos.get("Fase actual", "")

    cronograma = [(f.get("Fase", ""), fecha(f.get("Fecha meta", ""), "Cronograma"))
                  for f in tabla(partes.get("Cronograma", []))]
    fases = [nombre for nombre, _ in cronograma]
    metas = dict(cronograma)
    meta = metas.get(fase)
    con_fecha = [(nombre, m) for nombre, m in cronograma if m]
    segun_calendario = next((nombre for nombre, m in con_fecha if m >= hoy), None)

    entregables = tabla(partes.get("Entregables por fase", []))
    for e in entregables:
        if e.get("Estado", "").casefold() not in [x.casefold() for x in ESTADOS]:
            sys.exit(f"Error: estado '{e.get('Estado', '')}' de '{e.get('Entregable', '')}'. Usa: {', '.join(ESTADOS)}")
    abiertos = [e for e in entregables if e["Estado"].casefold() in ABIERTOS]
    pasos = []
    if fase in fases:
        # Open work of the current phase and of earlier ones comes first, in phase order
        hasta = fases[:fases.index(fase) + 1]
        for nombre in hasta:
            pasos += [f"{nombre}: {e.get('Entregable', '')} ({e['Estado']})" for e in abiertos if e.get("Fase") == nombre]
        if len(pasos) < PASOS:
            pasos.append(f"Tollgate de {fase}")

    alertas = [m.group(1).strip() for l in partes.get("Alertas abiertas", [])
               if (m := re.match(r"\* \[ \] (\S.*)", l))]
    return {
        "hoy": hoy.isoformat(),
        "fase_actual": fase or None,
        "fecha_meta": meta.isoformat() if meta else None,
        "dias_para_la_meta": (meta - hoy).days if meta else None,
        "fase_segun_calendario": segun_calendario,
        "cronograma_vencido": bool(con_fecha) and segun_calendario is None,
        "alertas": alertas,
        "siguientes_pasos": pasos[:PASOS],
        "secciones_que_faltan": faltan,
        "fase_fuera_del_cronograma": bool(cronograma) and fase not in fases,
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
    if r["fase_fuera_del_cronograma"]:
        lineas.append("La fase actual no está en el cronograma: revisa cómo está escrita")
    if r["secciones_que_faltan"]:
        lineas.append(f"Faltan en estado.md las secciones: {', '.join(r['secciones_que_faltan'])}")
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
