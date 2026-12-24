#!/usr/bin/env python3
"""Cobertura de pruebas de hipótesis sobre las causas (X) del AMEF.

Uso: python herramientas/cobertura_pruebas.py AMEF.csv REGISTRO.csv [--minimo 50] [--json]

Cuenta cuántas causas del AMEF tienen una prueba de hipótesis completa en el registro
(plantillas/registro-pruebas-hipotesis.csv) y avisa si la cobertura baja del mínimo (50 % por defecto,
el que pediría el programa de certificación Green Belt, por confirmar). Solo cuenta filas: no calcula ninguna estadística.

Una prueba cuenta cuando su fila tiene la causa, un valor p numérico entre 0 y 1, la conclusión y la acción
en el AMEF. Una fila incompleta o con una causa que no está en el AMEF no cuenta, y se lista aparte.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path

COL_CAUSA_AMEF = "Causa"
COL_CAUSA_REGISTRO = "Causa del AMEF (X)"
COL_VALOR_P = "Valor p"
COL_CONCLUSION = "Conclusión"
COL_ACCION = "Acción en el AMEF"
COL_NUMERO = "Número"


def clave(texto: str) -> str:
    """Compare causes ignoring capital letters and repeated spaces."""
    return re.sub(r"\s+", " ", texto.strip()).casefold()


def leer_csv(ruta: str) -> tuple[list[str], list[dict[str, str]]]:
    p = Path(ruta)
    if not p.is_file():
        sys.exit(f"Error: no existe el archivo '{ruta}'")
    try:
        texto = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        sys.exit(f"Error: '{ruta}' no está en UTF-8. Guárdalo como CSV UTF-8")
    if not texto.strip():
        sys.exit(f"Error: '{ruta}' está vacío")
    lector = csv.DictReader(io.StringIO(texto, newline=""))
    columnas = [c.strip() for c in (lector.fieldnames or [])]
    filas = []
    for fila in lector:
        # A text with a comma and no quotes spills into extra fields, which DictReader stores under None
        if None in fila:
            sys.exit(f"Error: la fila que termina en la línea {lector.line_num} de '{ruta}' tiene más campos que el "
                     "encabezado. Pon comillas al texto que lleve comas, por ejemplo \"Se rechaza H0, hay efecto\"")
        filas.append({(k or "").strip(): (v or "").strip() for k, v in fila.items()})
    return columnas, filas


def exigir(columnas: list[str], necesarias: list[str], ruta: str) -> None:
    faltan = [c for c in necesarias if c not in columnas]
    if faltan:
        sys.exit(f"Error: a '{ruta}' le faltan las columnas {faltan}. Columnas: {columnas}")


def valor_p_valido(texto: str) -> bool:
    """A number from 0 to 1, or a bound such as <0.001 (a bound must be above 0)."""
    texto = texto.strip()
    cota = texto.startswith("<")
    try:
        v = float(texto.lstrip("<").strip().replace(",", "."))
    except ValueError:
        return False
    return math.isfinite(v) and ((0 < v <= 1) if cota else (0 <= v <= 1))


def calcular(amef: str, registro: str, minimo: float) -> dict:
    if not 0 < minimo <= 100:
        sys.exit("Error: --minimo debe estar entre 0 y 100")
    cols_a, filas_a = leer_csv(amef)
    exigir(cols_a, [COL_CAUSA_AMEF], amef)
    causas: dict[str, str] = {}
    for f in filas_a:
        if f[COL_CAUSA_AMEF]:
            causas.setdefault(clave(f[COL_CAUSA_AMEF]), f[COL_CAUSA_AMEF])
    if not causas:
        sys.exit(f"Error: el AMEF '{amef}' no tiene causas en la columna '{COL_CAUSA_AMEF}': no hay nada que cubrir")

    cols_r, filas_r = leer_csv(registro)
    exigir(cols_r, [COL_CAUSA_REGISTRO, COL_VALOR_P, COL_CONCLUSION, COL_ACCION], registro)
    cubiertas: dict[str, list[str]] = {}
    incompletas, desconocidas = [], []
    for i, f in enumerate(filas_r, start=2):
        causa = f[COL_CAUSA_REGISTRO]
        if not any(f.values()):
            continue
        etiqueta = f.get(COL_NUMERO) or f"fila {i}"
        if not causa:
            incompletas.append({"prueba": etiqueta, "falta": f"{COL_CAUSA_REGISTRO}"})
            continue
        if clave(causa) not in causas:
            desconocidas.append({"prueba": etiqueta, "causa": causa})
            continue
        falta = []
        if not valor_p_valido(f[COL_VALOR_P]):
            falta.append(f"{COL_VALOR_P} entre 0 y 1")
        if not f[COL_CONCLUSION]:
            falta.append(COL_CONCLUSION)
        if not f[COL_ACCION]:
            falta.append(COL_ACCION)
        if falta:
            incompletas.append({"prueba": etiqueta, "causa": causa, "falta": ", ".join(falta)})
        else:
            cubiertas.setdefault(clave(causa), []).append(etiqueta)

    total, con_prueba = len(causas), len(cubiertas)
    pct = 100 * con_prueba / total
    requeridas = math.ceil(total * minimo / 100 - 1e-9)
    res = {
        "causas_en_el_amef": total,
        "causas_con_prueba": con_prueba,
        "cobertura_pct": round(pct, 1),
        "minimo_pct": minimo,
        "causas_requeridas": requeridas,
        "veredicto": ("CUMPLE" if con_prueba >= requeridas
                      else f"NO CUMPLE: faltan {requeridas - con_prueba} causas con prueba para llegar a {minimo:g} %"),
        "causas_sin_prueba": [causas[k] for k in causas if k not in cubiertas],
        "pruebas_por_causa": {causas[k]: v for k, v in cubiertas.items()},
        "pruebas_incompletas": incompletas,
        "pruebas_con_causa_fuera_del_amef": desconocidas,
    }
    return res


def imprimir(res: dict) -> None:
    print(f"Causas del AMEF: {res['causas_en_el_amef']}")
    print(f"Causas con prueba completa: {res['causas_con_prueba']}")
    print(f"Cobertura: {res['cobertura_pct']} % (mínimo {res['minimo_pct']:g} %, {res['causas_requeridas']} causas)")
    print(f"Veredicto: {res['veredicto']}")
    for titulo, clave_res in (("Causas sin prueba", "causas_sin_prueba"),):
        for c in res[clave_res]:
            print(f"  {titulo}: {c}")
    for p in res["pruebas_incompletas"]:
        print(f"  Prueba incompleta {p['prueba']}: falta {p['falta']}")
    for p in res["pruebas_con_causa_fuera_del_amef"]:
        print(f"  Prueba {p['prueba']} con una causa que no está en el AMEF: {p['causa']}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Cobertura de pruebas de hipótesis sobre las causas del AMEF")
    ap.add_argument("amef", help=f"CSV del AMEF, con la columna '{COL_CAUSA_AMEF}'")
    ap.add_argument("registro", help="CSV del registro de pruebas de hipótesis")
    ap.add_argument("--minimo", type=float, default=50.0, help="Cobertura mínima en porcentaje (50 por defecto)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = calcular(a.amef, a.registro, a.minimo)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        imprimir(res)


if __name__ == "__main__":
    main()
