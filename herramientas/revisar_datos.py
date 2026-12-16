#!/usr/bin/env python3
"""Lista las filas con problemas de un archivo de datos, sin modificarlo.

Uso: python herramientas/revisar_datos.py ARCHIVO [--id COL...] [--fecha COL...] [--inicio COL --fin COL]
     [--numero COL...] [--json]

La salida solo trae números de fila (la fila 1 es el encabezado) y nombres de columna, nunca valores de las celdas.
La primera fila del archivo se imprime como nombres de columna: si parece tener datos (un número o una fecha) o un
título, el script se detiene sin mostrarla. Una primera fila de datos que solo tiene texto no se puede distinguir de
un encabezado: confirma que el archivo tiene encabezado antes de compartir la salida.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I does not add the folder of the script

import pandas as pd  # noqa: E402

import sixsigma_stats as ss  # noqa: E402

# The file is untrusted: these limits bound memory and time. Green Belt project data is far below them.
MAX_BYTES = 20_000_000
MAX_BYTES_DESCOMPRIMIDOS = 100_000_000  # an .xlsx is a zip file, and a small one can expand without bound
MAX_FILAS = 200_000
MAX_CELDAS = 2_000_000
MAX_COLUMNAS = 16_384  # the column limit of an Excel sheet

# What pandas.read_excel reads as missing, so the analyses see these cells as empty: the default `na_values` of
# pandas.read_excel (pandas documentation) and the Excel error values. A CSV is different: leer() only takes
# an empty cell as missing.
_SIN_DATO_EN_EXCEL = frozenset((
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND", "1.#QNAN", "<NA>", "N/A", "NA",
    "NULL", "NaN", "None", "n/a", "nan", "null", "#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!"))

_NUMERO_O_FECHA = re.compile(r"[-+]?\$?\s?[.,]?\d[\d.,]*\s?%?"
                             r"|\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}([ T].*)?"
                             r"|\d{1,2}:\d{2}(:\d{2})?")


def _vacia(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _parece_dato(v) -> bool:
    """A number or a date, valid or not, so not the name of a column."""
    if isinstance(v, str):
        v = v.strip()
        return bool(_NUMERO_O_FECHA.fullmatch(v)) or ss._leer_fecha_celda(v)[0] is not None
    return isinstance(v, (int, float, datetime.date, datetime.time, datetime.timedelta))


def _exigir_encabezado(fila: list, nombre: str) -> None:
    """The first row is printed as column names, also by the error messages: it stops here, without showing
    it, when it looks like data."""
    if len(fila) > MAX_COLUMNAS:
        sys.exit(f"Error: '{nombre}' tiene más de {MAX_COLUMNAS} columnas y no se revisa.")
    for posicion, v in enumerate(fila, start=1):
        if _parece_dato(v):
            sys.exit(f"Error: la primera fila de '{nombre}' tiene un número o una fecha en la columna {posicion}, "
                     f"así que no parece un encabezado y no se muestra. Pon en la fila 1 el nombre de cada columna "
                     f"(texto) y guarda el archivo de nuevo.")


def _acotar(filas, nombre: str):
    """Yields the rows of an iterator and stops with a clear message when there are too many."""
    celdas = 0
    for numero, fila in enumerate(filas, start=1):
        celdas += len(fila)
        if numero > MAX_FILAS + 1 or celdas > MAX_CELDAS:
            sys.exit(f"Error: '{nombre}' pasa de {MAX_FILAS} filas o de {MAX_CELDAS} celdas y no se revisa. "
                     f"Divide el archivo (por periodo, por ejemplo) y revisa cada parte.")
        yield list(fila)


def _filas_csv(p: Path) -> tuple[list[list], str]:
    """Every record of the file, empty ones included (leer() drops them), with the separator."""
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            texto = f.read()
    except UnicodeDecodeError:
        sys.exit(f"Error: '{p.name}' no está guardado como UTF-8 (probablemente es ANSI y tiene acentos o ñ). "
                 f"Ábrelo en Excel y usa Guardar como > CSV UTF-8, y vuelve a intentar.")
    if not texto.strip():
        sys.exit(f"Error: '{p.name}' está vacío. Revisa que sea el archivo correcto y que se haya guardado con datos.")
    sep = ss._elegir_separador(texto.split("\n", 1)[0].split("\r", 1)[0])
    try:
        primera = next(csv.reader(io.StringIO(texto, newline=""), delimiter=sep), [])
    except csv.Error:
        primera = []  # the strict reading below reports it
    _exigir_encabezado(primera, p.name)  # before any message that names the columns
    ss._revisar_encabezado(p, sep)
    filas: list[list] = []
    try:
        # strict: without it an unclosed quote swallows the following rows into one cell without a word
        for fila in _acotar(csv.reader(io.StringIO(texto, newline=""), delimiter=sep, strict=True), p.name):
            filas.append(fila)
    except csv.Error as e:
        if "unexpected end of data" in str(e):
            sys.exit(ss._mensaje_csv_malo("EOF inside string", p.name))
        sys.exit(f"Error: no se pudo leer '{p.name}' como CSV cerca de la fila {len(filas) + 1}: hay comillas mal "
                 f"puestas o una celda demasiado larga. Revisa esa fila.")
    return filas, sep


def _filas_excel(p: Path) -> tuple[list[list], int]:
    """Rows of the first sheet, as pandas.read_excel reads it, and the number of sheets."""
    import openpyxl

    try:
        with zipfile.ZipFile(p) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_BYTES_DESCOMPRIMIDOS:
                sys.exit(f"Error: '{p.name}' es demasiado grande al descomprimirlo y no se revisa. "
                         f"Guarda solo la hoja de datos en un archivo nuevo o en CSV UTF-8.")
        libro = openpyxl.load_workbook(p, read_only=True, data_only=True, keep_links=False)
        try:
            hoja = libro.worksheets[0]
            hoja.reset_dimensions()  # the declared size of a sheet can be wrong, pandas does the same
            filas = list(_acotar(hoja.iter_rows(values_only=True), p.name))
            hojas = len(libro.worksheets)
        finally:
            libro.close()
    except Exception:  # a damaged or hostile file raises many different errors: one clear message for all
        sys.exit(f"Error: no se pudo leer '{p.name}' como libro de Excel. Puede estar dañado, protegido con "
                 f"contraseña o no ser un .xlsx. Ábrelo en Excel y guárdalo de nuevo como .xlsx o CSV UTF-8.")
    return filas, hojas


def _tabla(p: Path) -> tuple[list[str], list[tuple[int, list]], str, list[str]]:
    """(column names, [(file row, cells)], separator, notes). Every row has one cell per column."""
    notas: list[str] = []
    sep = ","
    if p.suffix.lower() == ".xls":
        sys.exit(f"Error: no se puede leer '{p.name}': el formato .xls antiguo no está soportado. Ábrelo en "
                 f"Excel y usa Guardar como > Libro de Excel (.xlsx) o CSV UTF-8.")
    if p.suffix.lower() == ".xlsx":
        filas, hojas = _filas_excel(p)
        notas.append(f"Excel: solo se revisó la primera hoja (el libro tiene {hojas}).")
        for fila in filas:
            while fila and _vacia(fila[-1]):
                fila.pop()
        sobran = 0
        while filas and not filas[-1]:
            filas.pop()
            sobran += 1
        if sobran:
            notas.append(f"{sobran} filas vacías al final de la hoja no se cuentan, igual que en los análisis.")
        if not filas:
            sys.exit(f"Error: '{p.name}' no tiene datos en la primera hoja.")
        _exigir_encabezado(filas[0], p.name)
        for fila in filas[1:]:
            fila[:] = [None if isinstance(v, str) and v in _SIN_DATO_EN_EXCEL else v for v in fila]
    else:
        filas, sep = _filas_csv(p)
    encabezado, datos = filas[0], filas[1:]
    if all(_vacia(v) for v in encabezado):
        sys.exit(f"Error: '{p.name}' empieza con una línea vacía y el encabezado debe estar en la primera línea. "
                 f"Borra esa línea y guarda el archivo de nuevo.")
    if not datos:
        sys.exit(f"Error: '{p.name}' solo tiene el encabezado y no tiene filas de datos. "
                 f"Agrega las mediciones y guarda el archivo de nuevo.")
    # One named cell over a table is a title: with ';' or tab data the title line also hides the separator
    if sum(not _vacia(v) for v in encabezado) == 1 and any(
            sum(not _vacia(v) for v in f) > 1 or any(isinstance(v, str) and (";" in v or "\t" in v) for v in f)
            for f in datos):
        sys.exit(f"Error: la primera fila de '{p.name}' parece un título y no el encabezado, y no se muestra. "
                 f"Borra las filas de arriba del encabezado y guarda el archivo de nuevo.")
    if p.suffix.lower() != ".xlsx":
        for numero, fila in enumerate(datos, start=2):
            if any(not _vacia(v) for v in fila[len(encabezado):]):
                sys.exit(ss._mensaje_filas_desiguales(len(encabezado), numero, len(fila), p.name))
            del fila[len(encabezado):]
    ancho = max(len(encabezado), *(len(f) for f in datos))
    if ancho * len(datos) > MAX_CELDAS:
        sys.exit(f"Error: '{p.name}' pasa de {MAX_CELDAS} celdas y no se revisa. Divide el archivo.")
    for fila in [encabezado, *datos]:
        fila.extend([None] * (ancho - len(fila)))
    nombres = [f"Unnamed: {i}" if v is None or str(v) == "" else str(v) for i, v in enumerate(encabezado)]
    sobran = 0
    while ancho and _vacia(encabezado[ancho - 1]) and all(_vacia(f[ancho - 1]) for f in datos):
        ancho -= 1
        sobran += 1
    if sobran:
        notas.append(f"{sobran} columnas sin nombre y sin datos al final no se revisaron.")
        nombres = nombres[:ancho]
        datos = [f[:ancho] for f in datos]
    if ancho > MAX_COLUMNAS:
        sys.exit(f"Error: '{p.name}' tiene más de {MAX_COLUMNAS} columnas y no se revisa.")
    repetidos = [n for n, veces in Counter(nombres).items() if veces > 1]
    if repetidos:
        sys.exit(f"Error: '{p.name}' repite nombres en el encabezado "
                 f"({', '.join(repr(ss._recortar(n)) for n in repetidos)}). Cada columna debe tener un nombre distinto.")
    return nombres, list(enumerate(datos, start=2)), sep, notas


def _no_numericas(celdas: list[tuple[int, object]], sep: str) -> list[int]:
    """Rows whose cell the statistics script would not read as a number. With ';' the comma is the decimal mark."""
    valores = [v.strip().replace(",", ".") if sep == ";" and isinstance(v, str) else v for _, v in celdas]
    numeros = pd.to_numeric(pd.Series([v if isinstance(v, (int, float, str)) and not isinstance(v, bool) else None
                                       for v in valores], dtype=object), errors="coerce")
    return [fila for (fila, _), n in zip(celdas, numeros) if pd.isna(n) or abs(n) == float("inf")]


def _miles_con_punto(celdas: list[tuple[int, object]]) -> list[int]:
    """In a ';' CSV the comma is the decimal mark and leer() reads 1.200 as 1.2. Same rule as
    sixsigma_stats._columna_europea: only in a column where most cells are numbers."""
    texto = pd.Series([str(v).strip() for _, v in celdas], dtype=object)
    if texto.empty or pd.to_numeric(texto.str.replace(",", ".", regex=False), errors="coerce").notna().mean() <= 0.5:
        return []
    return [fila for (fila, _), v in zip(celdas, texto) if re.fullmatch(ss._MILES_CON_PUNTO, v)]


def revisar(archivo, ids=(), fechas=(), inicio=None, fin=None, numeros=()) -> dict:
    p = Path(archivo)
    if (inicio is None) != (fin is None):
        sys.exit("Error: --inicio y --fin van juntos. Indica las dos columnas.")
    if inicio is not None and inicio == fin:
        sys.exit("Error: --inicio y --fin son la misma columna. Indica la columna de la fecha de inicio y la del fin.")
    try:
        if not p.is_file():
            sys.exit(f"Error: no existe el archivo '{p.name}'. Revisa la ruta.")
        if p.stat().st_size > MAX_BYTES:
            sys.exit(f"Error: '{p.name}' pasa de {MAX_BYTES // 1_000_000} MB y no se revisa. Divide el archivo.")
        nombres, filas, sep, notas = _tabla(p)
    except OSError:
        sys.exit(f"Error: no se pudo abrir '{p.name}'. Revisa que no esté abierto en otro programa y que tengas permiso.")

    columnas_fecha = list(dict.fromkeys([*fechas, *([inicio, fin] if inicio else [])]))
    ss.exigir_columnas(pd.DataFrame(columns=nombres), *ids, *columnas_fecha, *numeros)
    col = {n: i for i, n in enumerate(nombres)}

    vacias = [fila for fila, c in filas if all(_vacia(v) for v in c)]
    llenas = [(fila, c) for fila, c in filas if not all(_vacia(v) for v in c)]

    primeras: dict[tuple, int] = {}
    duplicados = []
    for fila, c in llenas:
        primera = primeras.setdefault(tuple("" if v is None else v for v in c), fila)  # a missing cell is an empty one
        if primera != fila:
            duplicados.append({"fila": fila, "repite": primera})

    grupos: dict[tuple, list[int]] = {}
    if ids:  # several columns form one identifier together
        for fila, c in llenas:
            if not any(_vacia(c[col[n]]) for n in ids):
                grupos.setdefault(tuple(str(c[col[n]]).strip() for n in ids), []).append(fila)

    celdas_vacias = {n: [fila for fila, c in llenas if _vacia(c[i])] for n, i in col.items()}

    leidas: dict[str, dict[int, object]] = {}
    ilegibles, sin_hora, con_diagonal = {}, {}, False
    for n in columnas_fecha:
        leidas[n], ilegibles[n], sin_hora[n] = {}, [], []
        for fila, c in llenas:
            crudo = c[col[n]]
            if _vacia(crudo):
                continue
            d, motivo = ss._leer_fecha_celda(crudo)  # the same reading as tiempo-habil
            if motivo:
                ilegibles[n].append(fila)
                continue
            leidas[n][fila] = d
            con_diagonal = con_diagonal or (isinstance(crudo, str) and "/" in crudo)
            if d.time() == d.time().min and not (isinstance(crudo, str) and ":" in crudo):
                sin_hora[n].append(fila)
    if con_diagonal:
        notas.append("Las fechas con diagonal se leyeron como día/mes/año, igual que en tiempo-habil. Confírmalo.")
    antes = [fila for fila, d in leidas[inicio].items() if fila in leidas[fin] and leidas[fin][fila] < d] \
        if inicio else []

    no_numericos = {n: _no_numericas([(fila, c[col[n]]) for fila, c in llenas if not _vacia(c[col[n]])], sep)
                    for n in numeros}

    miles = {n: _miles_con_punto([(fila, c[i]) for fila, c in llenas if not _vacia(c[i])])
             for n, i in col.items()} if sep == ";" else {}
    miles = {n: f for n, f in miles.items() if f}
    notas += [f"{n!r}: las filas {_rangos(f)} parecen usar punto como separador de miles. Con coma decimal el punto "
              "se lee como decimal y el número sale mil veces menor. Revísalo con quien captó los datos."
              for n, f in miles.items()]

    no_revisado = [texto for pedido, texto in (
        (ids, "identificadores repetidos (--id)"),
        (columnas_fecha, "fechas ilegibles y fechas sin hora (--fecha)"),
        (inicio, "fin antes del inicio (--inicio y --fin)"),
        (numeros, "celdas no numéricas (--numero)")) if not pedido]

    return {
        "filas_de_datos": len(filas),
        "columnas": nombres,
        "filas_vacias": vacias,
        "duplicados_exactos": duplicados,
        "ids_repetidos": {"columnas": list(ids), "grupos": [g for g in grupos.values() if len(g) > 1]},
        "celdas_vacias": {n: f for n, f in celdas_vacias.items() if f},
        "fechas_ilegibles": {n: f for n, f in ilegibles.items() if f},
        "fin_antes_inicio": antes,
        "fechas_sin_hora": {n: f for n, f in sin_hora.items() if f},
        "no_numericos": {n: f for n, f in no_numericos.items() if f},
        "posibles_miles_con_punto": miles,
        "no_revisado": no_revisado,
        "notas": notas,
    }


def _rangos(filas: list[int]) -> str:
    """5, 6, 7, 9 -> '5 a 7, 9': short and complete."""
    bloques: list[list[int]] = []
    for f in filas:
        if bloques and f == bloques[-1][1] + 1:
            bloques[-1][1] = f
        else:
            bloques.append([f, f])
    return ", ".join(str(a) if a == b else f"{a} a {b}" if b > a + 1 else f"{a}, {b}" for a, b in bloques)


def texto(res: dict) -> str:
    lineas = [f"Filas de datos: {res['filas_de_datos']} (la fila 1 es el encabezado)",
              f"Columnas: {', '.join(map(repr, res['columnas']))}",
              f"Filas vacías ({len(res['filas_vacias'])}): {_rangos(res['filas_vacias']) or 'ninguna'}",
              f"Duplicados exactos ({len(res['duplicados_exactos'])}):"
              + ("" if res["duplicados_exactos"] else " ninguno")]
    lineas += [f"  * La fila {d['fila']} repite la fila {d['repite']}" for d in res["duplicados_exactos"]]
    if res["ids_repetidos"]["columnas"]:
        grupos = res["ids_repetidos"]["grupos"]
        lineas.append(f"Identificadores repetidos ({len(grupos)}):" + ("" if grupos else " ninguno"))
        lineas += [f"  * Filas {_rangos(g)}" for g in grupos]
    sin_fechas = any("--fecha" in x for x in res["no_revisado"])
    sin_numeros = any("--numero" in x for x in res["no_revisado"])
    for clave, titulo, omitir in (("celdas_vacias", "Celdas vacías", False),
                                  ("fechas_ilegibles", "Fechas ilegibles", sin_fechas),
                                  ("fechas_sin_hora", "Fechas sin hora", sin_fechas),
                                  ("no_numericos", "Celdas no numéricas", sin_numeros)):
        if not omitir:
            lineas.append(f"{titulo}:" + ("" if res[clave] else " ninguna"))
            lineas += [f"  * {n!r} ({len(f)}): filas {_rangos(f)}" for n, f in res[clave].items()]
    if not any("--inicio" in x for x in res["no_revisado"]):
        lineas.append(f"Fin antes del inicio ({len(res['fin_antes_inicio'])}): "
                      f"{_rangos(res['fin_antes_inicio']) or 'ninguna'}")
    if res["no_revisado"]:
        lineas.append("No se revisó: " + "; ".join(res["no_revisado"]) + ".")
    lineas += [f"Nota: {n}" for n in res["notas"]]
    return "\n".join(lineas)


def main() -> None:
    ss.usar_utf8_en_la_salida()
    ap = argparse.ArgumentParser(description="Lista las filas con problemas de un archivo de datos, sin modificarlo")
    ap.add_argument("archivo", help="CSV o Excel (.xlsx, solo la primera hoja)")
    ap.add_argument("--id", nargs="+", default=[], help="Columnas que juntas identifican un registro")
    ap.add_argument("--fecha", nargs="+", default=[], help="Columnas de fecha")
    ap.add_argument("--inicio", help="Columna de la fecha de inicio (con --fin)")
    ap.add_argument("--fin", help="Columna de la fecha de fin (con --inicio)")
    ap.add_argument("--numero", nargs="+", default=[], help="Columnas que deben ser números")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = revisar(a.archivo, a.id, a.fecha, a.inicio, a.fin, a.numero)
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else texto(res))


if __name__ == "__main__":
    main()
