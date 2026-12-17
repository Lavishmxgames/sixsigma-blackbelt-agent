#!/usr/bin/env python3
"""Cálculos estadísticos Six Sigma para el agente Black Belt.

Uso: python herramientas/sixsigma_stats.py <comando> [opciones]
Ejecuta con --help o <comando> --help para ver las opciones.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import itertools
import json
import math
import re
import sys
from functools import lru_cache
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import integrate, special, stats

ALFA = 0.05


# ---------------------------------------------------------------- utilidades
def leer(ruta) -> pd.DataFrame:
    if isinstance(ruta, pd.DataFrame):  # a stratum that estratificar() already split from the file
        return ruta
    p = Path(ruta)
    if p.suffix.lower() in (".xlsx", ".xls"):
        try:
            df = pd.read_excel(p)
        except ImportError:  # the old .xls format needs a reader that requirements.txt does not install
            if p.suffix.lower() != ".xls":  # a missing openpyxl is an installation problem, not an old file
                raise
            sys.exit(f"Error: no se puede leer '{p.name}': el formato .xls antiguo no está soportado. Ábrelo en "
                     f"Excel y usa Guardar como > Libro de Excel (.xlsx) o CSV UTF-8.")
        if df.empty:
            sys.exit(f"Error: '{p.name}' no tiene filas de datos (solo el encabezado o nada). "
                     f"Agrega las mediciones y guarda el archivo de nuevo.")
        return df
    # The whole file is decoded once, so a file saved as ANSI fails here with a clear message and not with
    # a traceback in the middle of pandas. The first line is the header.
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            texto = f.read()
    except UnicodeDecodeError:
        sys.exit(f"Error: '{p.name}' no está guardado como UTF-8 (probablemente es ANSI y tiene acentos o ñ). "
                 f"Ábrelo en Excel y usa Guardar como > CSV UTF-8, y vuelve a intentar.")
    if not texto.strip():
        sys.exit(f"Error: '{p.name}' está vacío. Revisa que sea el archivo correcto y que se haya guardado con datos.")
    # Only \r\n, \r and \n end the header line: str.splitlines() also cuts at U+2028, U+0085 or a form feed,
    # which can sit inside a header cell and would change the separator.
    encabezado = re.split(r"\r\n|\r|\n", texto, maxsplit=1)[0]
    if not encabezado.strip("\r\n"):
        # A first line without characters is read by the csv module as a header of 0 fields.
        sys.exit(f"Error: '{p.name}' empieza con una línea vacía y el encabezado debe estar en la primera línea. "
                 f"Borra esa línea y guarda el archivo de nuevo.")
    sep = _elegir_separador(encabezado)
    _revisar_encabezado(p, sep)
    _revisar_primera_fila(p, sep)
    try:
        # Con punto y coma (Excel en configuración europea) la coma es el separador decimal.
        if sep == ";":
            df = _sin_lineas_vacias(pd.read_csv(p, sep=sep, dtype=str, encoding="utf-8-sig", skip_blank_lines=False,
                                              **_SIN_NA_DE_TEXTO))
            df = pd.DataFrame({c: _columna_europea(df[c], str(c)) for c in df.columns})
        else:
            df = _sin_lineas_vacias(pd.read_csv(p, sep=sep, encoding="utf-8-sig", skip_blank_lines=False,
                                                **_SIN_NA_DE_TEXTO))
            if sep == ",":  # with a tab, 10,125 is a decimal comma and there is nothing to ask
                _avisar_miles_con_coma(df)
    except pd.errors.ParserError as e:
        sys.exit(_mensaje_csv_malo(str(e), p.name))
    except pd.errors.EmptyDataError:
        sys.exit(f"Error: '{p.name}' está vacío. Revisa que sea el archivo correcto y que se haya guardado con datos.")
    if df.empty:
        sys.exit(f"Error: '{p.name}' solo tiene el encabezado y no tiene filas de datos. "
                 f"Agrega las mediciones y guarda el archivo de nuevo.")
    return df


_CAMPO_ENTRE_COMILLAS = re.compile(r'(^|[,;\t])"(?:[^"]|"")*"')


def _elegir_separador(encabezado: str) -> str:
    """Separator of the header (comma, semicolon or tab): the one that appears most, not counting the cells
    between quotes. In `"Peso, g";lote` and in `lote;"Peso, g"` the comma is inside a cell and the separator
    is the semicolon. A tie goes to the comma, then the semicolon. With no separator at all (a one column
    file) it is the comma."""
    sin_comillas = _CAMPO_ENTRE_COMILLAS.sub(r"\1", encabezado)
    return max((",", ";", "\t"), key=sin_comillas.count) if any(c in sin_comillas for c in ",;\t") else ","


def _revisar_encabezado(p: Path, sep: str) -> None:
    """pandas renames a repeated header (x, x) to x, x.1 without a word, and then --col x silently reads
    the first one. A repeated name is reported with its columns so the file can be fixed."""
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            nombres = next(csv.reader(f, delimiter=sep), [])
    except csv.Error:
        return
    vistos: dict[str, list[int]] = {}
    for i, n in enumerate(nombres, start=1):
        if n.strip():  # empty names (x,y,, left by Excel) are not repeats: pandas calls them Unnamed: N
            vistos.setdefault(n.strip(), []).append(i)
    repetidos = {n: cols for n, cols in vistos.items() if len(cols) > 1}
    if repetidos:
        detalle = "; ".join(f"'{_recortar(n)}' en las columnas {', '.join(map(str, cols))}" for n, cols in repetidos.items())
        sys.exit(f"Error: '{p.name}' repite nombres en el encabezado ({detalle}). "
                 f"Cada columna debe tener un nombre distinto: renombra una de ellas y guarda el archivo de nuevo.")


def exigir_columnas(df: pd.DataFrame, *nombres) -> None:
    """Spanish exit instead of a KeyError when a column given on the command line is not in the file."""
    for c in nombres:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")


_MILES_CON_COMA = r"[-+]?[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?"  # 1,200 or 1,234,567.5


def _avisar_miles_con_coma(df: pd.DataFrame) -> None:
    """In a comma CSV a quoted cell such as "1,200" is text, so it is ignored and reported as such. It can be
    a thousands separator (1200) or a decimal comma (1.2): the script cannot tell, so the warning says so and
    asks the owner of the data. Only columns that are numbers (more than half of their cells are numbers or
    look like one with a comma) get it: a group label such as "1,200" in a text column is not a number."""
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):  # text columns are "object" or "str" depending on pandas
            continue
        celdas = df[c].dropna().astype(str).str.strip()
        if len(celdas) == 0:
            continue
        miles = celdas[celdas.str.fullmatch(_MILES_CON_COMA)]
        parecen_numero = pd.to_numeric(celdas, errors="coerce").notna() | celdas.str.fullmatch(_MILES_CON_COMA)
        if len(miles) and parecen_numero.mean() > 0.5:
            filas = ", ".join(str(int(i) + 2) for i in miles.index[:5])
            _AVISOS_LECTURA[str(c)] = (
                f"{len(miles)} celdas de '{c}' tienen un número con coma (filas {filas}"
                f"{', ...' if len(miles) > 5 else ''}), por ejemplo '{miles.iloc[0]}'. Puede ser un separador de "
                "miles (1,200 es 1200) o una coma decimal (1,200 es 1.2): es ambiguo. No se leen como números y "
                "se ignoran. Pregunta a quien captó los datos y escribe el número sin comillas, con punto decimal "
                "y sin separador de miles.")


def _revisar_primera_fila(p: Path, sep: str) -> None:
    """If the first data row has more fields than the header, pandas does not fail: it takes the leading
    columns as the index and shifts the data, and the index can even look like a default one. So the two
    first records are counted here with the csv module (it follows the same quoting rules) and the same
    message as for a later row is given. Row 2 is the first data row (row 1 is the header). A row with
    fewer fields is fine (pandas fills it), and a read problem is left to pandas."""
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            filas = list(itertools.islice(csv.reader(f, delimiter=sep), 2))
    except csv.Error:
        return
    if len(filas) == 2 and len(filas[1]) > len(filas[0]):
        sys.exit(_mensaje_filas_desiguales(len(filas[0]), 2, len(filas[1]), p.name))


def _mensaje_filas_desiguales(esperadas, fila, halladas, archivo: str) -> str:
    return (f"Error: la fila {fila} de '{archivo}' tiene {halladas} columnas y el encabezado tiene {esperadas}. "
            f"Revisa esa fila: una coma o separador de más, o una celda con comas sin comillas.")


def _mensaje_csv_malo(detalle: str, archivo: str) -> str:
    """Spanish message for a pandas ParserError. pandas reports the file line (line 1 is the header),
    the same row number the rest of the script uses. Without that line (an unclosed quote) it says so."""
    m = re.search(r"Expected (\d+) fields in line (\d+), saw (\d+)", detalle)
    if m:
        esperadas, fila, halladas = m.groups()
        return _mensaje_filas_desiguales(esperadas, fila, halladas, archivo)
    if "EOF inside string" in detalle:
        return (f"Error: '{archivo}' tiene unas comillas (\") sin cerrar y no se puede leer. "
                f"Revisa que cada celda entre comillas termine con comillas.")
    return f"Error: no se pudo leer '{archivo}' como CSV ({detalle.strip()}). Revisa que todas las filas tengan las mismas columnas."


# Only an empty cell is missing when reading. A literal "NA" or "null" stays as text, so a row made of
# them is not mistaken for a blank line: numerico() ignores it and reports it with its file row.
_SIN_NA_DE_TEXTO = {"keep_default_na": False, "na_values": [""]}


def _sin_lineas_vacias(df: pd.DataFrame) -> pd.DataFrame:
    """pandas skips blank lines and then the row number of a cell is not its line in the file. The blank
    lines are read as empty rows and dropped here, and the others keep their number (row = index + 2)."""
    return df.dropna(how="all")


# Cells ignored while reading numbers and warnings about the file, reported in the output of every
# command that reads a file (issue #45): the agent reads the --json output, not stderr.
_IGNORADAS: dict[tuple, dict] = {}
_AVISOS_LECTURA: dict[str, str] = {}  # column -> warning
_COLUMNAS_USADAS: set[str] = set()
MAX_DETALLE_IGNORADAS = 50
MAX_LARGO_VALOR = 40  # a free text cell is cut, so one long cell cannot fill the output 50 times

_MILES_CON_PUNTO = r"[-+]?[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?"  # 0.125 cannot be a thousands number


def _columna_europea(s: pd.Series, nombre: str) -> pd.Series:
    """Column of a ';' CSV, read as text. Decimal commas become dots when most cells are numbers, and
    text cells (for example "n/d") stay as they are so they can be reported. A cell such as "1.200"
    may use the dot as a thousands separator, and is read as 1.2: it is warned about, not guessed.
    Limit: a group column that mixes labels such as "1,5" with text labels would have "1,5" renamed "1.5"."""
    celdas = s.dropna().astype(str).str.strip()
    if len(celdas) == 0:
        return s
    normal = celdas.str.replace(",", ".", regex=False)
    numerica = pd.to_numeric(normal, errors="coerce").notna()
    if numerica.mean() <= 0.5:
        return s  # a text column such as a group name: leave it alone
    miles = celdas[celdas.str.fullmatch(_MILES_CON_PUNTO)]
    if len(miles):
        filas = ", ".join(str(int(i) + 2) for i in miles.index[:5])
        _AVISOS_LECTURA[nombre] = (
            f"{len(miles)} celdas de '{nombre}' parecen usar punto como separador de miles (filas {filas}"
            f"{', ...' if len(miles) > 5 else ''}). Con coma decimal el punto se lee como decimal, así que "
            "'1.200' se lee como 1.2. Revisa esas celdas con quien captó los datos.")
    limpia = s.map(lambda v: v.strip().replace(",", ".") if isinstance(v, str) else v)
    es_numero = pd.to_numeric(limpia, errors="coerce").notna()
    if (es_numero | s.isna()).all():
        return pd.to_numeric(limpia)
    return s.where(~es_numero, limpia)  # numeric cells get the dot, text cells stay as they were


def _recortar(valor: str) -> str:
    return valor if len(valor) <= MAX_LARGO_VALOR else valor[:MAX_LARGO_VALOR] + "..."


def numerico(s: pd.Series, avisar: bool = True) -> pd.Series:
    """Numbers of a column. Text and blanks become NaN. The text "inf" or "-inf" becomes infinity,
    which is not a measurement and breaks every statistic: it is dropped like a blank, with a warning
    (unless the caller already warns about every ignored value). Every ignored cell is kept in
    _IGNORADAS with its file row and its value, for the output of the command."""
    _COLUMNAS_USADAS.add(str(s.name))
    # Excel gives a real date column. pandas turns it into a count since 1970, and an empty cell into -9.2e18,
    # without any warning: it is not a measurement.
    if pd.api.types.is_datetime64_any_dtype(s) or pd.api.types.is_timedelta64_dtype(s):
        sys.exit(f"Error: la columna '{s.name}' tiene fechas o duraciones, no mediciones. Elige la columna con los "
                 "números; si lo que mides es un tiempo, calcúlalo en minutos u horas en una columna de números.")
    n = pd.to_numeric(s, errors="coerce")
    infinitos = int(np.isinf(n).sum())
    if infinitos and avisar:
        print(f"Aviso: {infinitos} valores infinitos en '{s.name}' se ignoraron.", file=sys.stderr)
    malos = (n.isna() | np.isinf(n)).to_numpy()
    for idx, valor in zip(s.index[malos], s[malos]):
        fila = int(idx) + 2 if isinstance(idx, (int, np.integer)) else idx  # row 1 of the file is the header
        _IGNORADAS[(s.name, fila)] = {"columna": str(s.name), "fila": fila,
                                      "valor": None if pd.isna(valor) else _recortar(str(valor))}
    return n.where(np.isfinite(n))


def informe_lectura(res: dict) -> dict:
    """Adds to a result what was ignored or doubtful while reading the file."""
    filas = sorted(_IGNORADAS.values(), key=lambda d: (str(d["columna"]), isinstance(d["fila"], str), d["fila"]
                                                       if isinstance(d["fila"], int) else 0, str(d["fila"])))
    res["filas_ignoradas"] = {
        "cantidad": len(filas),
        "detalle": filas[:MAX_DETALLE_IGNORADAS],
        "nota": "cantidad cuenta celdas ignoradas, no filas: una fila con 2 celdas ignoradas suma 2. "
                "fila es el número de fila del archivo (la fila 1 es el encabezado); valor null es una celda en blanco o con NA, n/a o null. Los valores largos se cortan a 40 caracteres. "
                "Revisa estas filas antes de interpretar el resultado.",
    }
    if len(filas) > MAX_DETALLE_IGNORADAS:
        res["filas_ignoradas"]["detalle_truncado"] = f"se muestran las primeras {MAX_DETALLE_IGNORADAS}"
    avisos = [m for c, m in _AVISOS_LECTURA.items() if c in _COLUMNAS_USADAS]
    if avisos:
        res["avisos_lectura"] = avisos
    return res


def registrar_vacias(df: pd.DataFrame, columnas) -> None:
    """Blank cells that a command drops without converting the column to numbers (a part, an appraiser, a
    category): they are reported like any other ignored cell."""
    for c in columnas:
        _COLUMNAS_USADAS.add(str(c))
        for idx in df.index[df[c].isna()]:
            fila = int(idx) + 2 if isinstance(idx, (int, np.integer)) else idx
            _IGNORADAS.setdefault((c, fila), {"columna": str(c), "fila": fila, "valor": None})


def detalle_ignoradas(maximo: int = 5) -> str:
    """Text with the first ignored cells and their file rows, to add to an error message. A command that
    fails does not print filas_ignoradas, and the ignored cells are often why it failed."""
    if not _IGNORADAS:
        return ""
    vistas = sorted(_IGNORADAS.values(), key=lambda d: (isinstance(d["fila"], str), str(d["columna"]),
                                                       d["fila"] if isinstance(d["fila"], int) else 0))[:maximo]
    resto = len(_IGNORADAS) - len(vistas)
    return (" Primeras filas ignoradas: "
            + "; ".join(f"fila {d['fila']} de '{d['columna']}' = {d['valor']!r}" for d in vistas)
            + (f"; y {resto} más" if resto > 0 else "") + ".")


def sin_variacion(valores, escala) -> bool:
    """True when the values are equal up to the rounding of numbers of the size of `escala`."""
    return float(np.ptp(valores)) <= 4 * np.spacing(float(np.max(np.abs(escala))))


def exigir_variacion(grupos, que: str) -> None:
    """Stops when no group varies: indices and limits then come from dividing by zero, or by the rounding
    noise (30 times 10.1 was "capaz"). One group that varies is enough."""
    if all(sin_variacion(v, v) for v in grupos):
        sys.exit(f"Error: no hay variación {que} y el cálculo no se puede hacer. Revisa que la columna sea la "
                 "medición correcta y la resolución del instrumento.")


def exigir_variacion_subgrupos(df: pd.DataFrame, col: str, subgrupo: str) -> None:
    """The within-subgroup sigma of values that do not vary inside their subgroup is 0 or rounding noise."""
    datos = pd.DataFrame({"g": df[subgrupo], "y": numerico(df[col], avisar=False)}).dropna()
    exigir_variacion([v.to_numpy() for _, v in datos.groupby("g")["y"]], "dentro de los subgrupos")


def columna(df: pd.DataFrame, nombre: str, minimo: int = 2) -> pd.Series:
    """Numbers of a column. Stops with fewer than `minimo`: with no data a chart was called stable."""
    if nombre not in df.columns:
        sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    # "inf" is dropped like a blank, with the same warning below.
    s = numerico(df[nombre], avisar=False)
    faltantes = int(s.isna().sum())
    if faltantes:
        print(f"Aviso: {faltantes} valores vacíos, no numéricos o infinitos en '{nombre}' se ignoraron.", file=sys.stderr)
    s = s.dropna()
    if len(s) < minimo:
        sys.exit(f"Error: la columna '{nombre}' tiene {len(s)} número(s) y este cálculo necesita al menos {minimo}. "
                 f"Revisa que sea la columna de mediciones y que estén escritas como números.{detalle_ignoradas()}")
    return s


def r(x, n=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def r_sig(x, cifras: int = 6) -> float | None:
    """x with a number of significant figures, for values whose size is not known in advance."""
    if x is None or not math.isfinite(x):
        return None
    return float(f"{x:.{cifras}g}")


def r_p(p: float, alfa: float = ALFA, cifras: int = 4) -> float | None:
    """p value with 4 significant figures, or more when needed so the shown value stays on the
    same side of alfa as the exact one (0.04996 is shown as 0.04996, never as 0.05)."""
    if p is None or not math.isfinite(p):
        return None
    while cifras < 17 and (float(f"{p:.{cifras}g}") >= alfa) != (p >= alfa):
        cifras += 1
    return float(f"{p:.{cifras}g}")


def salida(res: dict, como_json: bool) -> None:
    if como_json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        return
    def imprimir(d, sangria=0):
        for k, v in d.items():
            if isinstance(v, dict):
                print(" " * sangria + f"{k}:")
                imprimir(v, sangria + 2)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                print(" " * sangria + f"{k}:")
                for item in v:
                    print(" " * (sangria + 2) + "- " + ", ".join(f"{a}={b}" for a, b in item.items()))
            else:
                print(" " * sangria + f"{k}: {v}")
    imprimir(res)


def decision(p: float, alfa: float = ALFA) -> str:
    return (f"p={p:.4g} < {alfa}: se rechaza H0 (diferencia/efecto significativo)"
            if p < alfa else f"p={p:.4g} ≥ {alfa}: no se rechaza H0 (sin evidencia suficiente)")


def anderson_darling_normal(x: np.ndarray) -> tuple[float, float]:
    """Anderson-Darling statistic A² and p value for normality, mean and sigma estimated.

    A² = -n - (1/n) Σ (2i-1) [ln F(z_i) + ln(1 - F(z_(n+1-i)))], z = (x - mean) / s with s (n-1).
    p value from the modified statistic A*² = A²(1 + 0.75/n + 2.25/n²) and the piecewise
    exponential fit of D'Agostino and Stephens (1986), Goodness-of-Fit Techniques, Table 4.9,
    the same formulas Minitab documents in "Methods and formulas for Normality Test".
    The fit reproduces the published case 3 critical values A*² 0.631, 0.752, 0.873, 1.035
    for 10 %, 5 %, 2.5 % and 1 %. It does not use SciPy's tabulated critical values, which
    SciPy 1.18 deprecates and 1.19 removes.
    """
    z = np.sort(x)
    n = len(z)
    z = (z - z.mean()) / z.std(ddof=1)
    i = np.arange(1, n + 1)
    # logcdf and logsf stay finite in the tails, where ln(F) and ln(1 - F) lose precision.
    a2 = -n - np.sum((2 * i - 1) * (stats.norm.logcdf(z) + stats.norm.logsf(z[::-1]))) / n
    return float(a2), anderson_darling_p(float(a2), n)


def anderson_darling_p(a2: float, n: int) -> float:
    """p value of the Anderson-Darling normality test, D'Agostino and Stephens (1986) Table 4.9."""
    a = a2 * (1 + 0.75 / n + 2.25 / n ** 2)
    if a >= 0.6:
        # The quadratic term turns upward after its vertex at A*² = 5.709 / (2 * 0.0186), about 153.5.
        # Beyond it the fit is meaningless, so it is held at the vertex to keep p decreasing (p < 1e-150).
        a = min(a, 5.709 / (2 * 0.0186))
        p = math.exp(1.2937 - 5.709 * a + 0.0186 * a ** 2)
    elif a >= 0.34:
        p = math.exp(0.9177 - 4.279 * a - 1.38 * a ** 2)
    elif a >= 0.2:
        p = 1 - math.exp(-8.318 + 42.796 * a - 59.938 * a ** 2)
    else:
        p = 1 - math.exp(-13.436 + 101.14 * a - 223.73 * a ** 2)
    return min(max(p, 0.0), 1.0)


def prueba_normalidad(x: np.ndarray) -> dict:
    """Anderson-Darling and Shapiro-Wilk at ALFA, with an explicit rule when they disagree.

    Rule: both normal -> "normal"; both reject -> "no normal"; they disagree -> "no concluyente".
    A disagreement is reported as such, not as normal and not as a rejection, because each test
    is sensitive to a different kind of departure (Shapiro-Wilk is usually the more powerful one,
    Razali and Wah 2011, J. Stat. Modeling and Analytics 2(1) 21-33) and requiring both to reject
    or either to reject would change the 5 % error rate. The advice is conservative: do not assume
    normality, look at the probability plot and confirm with a non parametric method or a
    transformation, since capability indices assume normal data (AIAG SPC manual, 2nd ed., ch. 4;
    Montgomery, Introduction to Statistical Quality Control, ch. 8).
    """
    x = np.asarray(x, dtype=float)
    finitos = np.isfinite(x)
    res: dict = {}
    if not finitos.all():
        # Blanks, text and infinite values are dropped, as columna() does for the command line.
        res["valores_ignorados"] = int((~finitos).sum())
        x = x[finitos]
    if len(x) < 3:
        res.update({"veredicto": None, "conclusion": "No hay datos suficientes para evaluar normalidad (se necesitan al menos 3 valores)"})
        return res
    if np.ptp(x) == 0:
        res.update({"veredicto": None, "conclusion": "Todos los valores son iguales: no hay variación y no se puede evaluar normalidad"})
        return res
    a2, p_ad = anderson_darling_normal(x)
    solo_ad = len(x) > 5000
    # Shapiro-Wilk p value (Royston 1995, AS R94) is only valid up to n = 5000.
    w, p_sw = stats.shapiro(x) if not solo_ad else (None, None)
    if not all(math.isfinite(v) for v in (a2, p_ad) + (() if solo_ad else (w, p_sw))):
        # Only reachable with values so large that the arithmetic overflows. A test that did not
        # run gives no verdict: never report "no normal" without a p value.
        res.update({"veredicto": None, "conclusion": "No se pudo calcular la prueba de normalidad: "
                    "revisa que los datos no tengan valores fuera de escala"})
        return res
    # p values are shown with r_p so the rounded value never contradicts the decision at ALFA.
    res.update({"anderson_darling_A2": r(a2), "anderson_darling_p": r_p(p_ad), "normal_AD": bool(p_ad >= ALFA)})
    if not solo_ad:
        res.update({"shapiro_W": r(w), "shapiro_p": r_p(p_sw), "normal_shapiro": bool(p_sw >= ALFA)})
    veredictos = {res["normal_AD"], res.get("normal_shapiro", res["normal_AD"])}
    if veredictos == {True}:
        res["veredicto"] = "normal"
        res["conclusion"] = "Los datos son consistentes con una distribución normal"
    elif veredictos == {False}:
        res["veredicto"] = "no normal"
        res["conclusion"] = "Los datos NO parecen normales (considera transformar o métodos no paramétricos)"
    else:
        res["veredicto"] = "no concluyente"
        res["conclusion"] = ("Resultado NO CONCLUYENTE: Anderson-Darling y Shapiro-Wilk no coinciden. "
                             "No asumas normalidad: revisa la gráfica de probabilidad normal y los datos atípicos, "
                             "y confirma con un método no paramétrico o una transformación")
    if solo_ad:
        res["regla"] = (f"α = {ALFA}; con n > 5000 Shapiro-Wilk no aplica (su valor p solo es válido hasta n = 5000), "
                        "así que el veredicto sale solo de Anderson-Darling")
    else:
        res["regla"] = f"α = {ALFA}; si las dos pruebas no coinciden, el resultado es no concluyente"
    return res


def normalidad_supuesto(x) -> dict:
    """Normality verdict for the assumption of a test: the same rule as prueba_normalidad, reduced to what
    the Green Belt reads (verdict, both p values and the conclusion). Issue #40."""
    n = prueba_normalidad(np.asarray(x, dtype=float))
    return {k: n[k] for k in ("veredicto", "anderson_darling_p", "shapiro_p", "conclusion") if k in n}


def normalidad_residuos(residuos, y, grupos: bool = False) -> dict:
    """Normality of residuals. A fit with residuals at rounding noise (a perfect fit) has no residuals to test:
    the noise of 1e-15 would be tested and reported as "no concluyente", which means nothing.

    The scale to compare with is the spread of y around its mean, not its size: y = 1e9 +- 0.5 has residuals
    of 0.5 that are real, and a size based scale would call them noise. The floor is the float resolution at
    the size of y, so a constant y with rounding noise is still "no aplica". With grupos=True (ANOVA) the
    residuals are the deviations from each group mean, and the message says the data of each group are equal."""
    residuos = np.asarray(residuos, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(residuos):
        dispersion = float(np.max(np.abs(y - y.mean())))
        piso = 64 * float(np.spacing(float(np.max(np.abs(y)))))
        casi_cero = float(np.max(np.abs(residuos))) <= max(1e-9 * dispersion, piso)
    else:
        casi_cero = False
    if casi_cero and grupos:
        return {"veredicto": None, "conclusion": "No aplica: los datos de cada grupo son idénticos, así que no hay "
                "residuos que probar. Revisa que sean mediciones y no un valor repetido"}
    if casi_cero:
        return {"veredicto": None, "conclusion": "No aplica: los residuos son casi cero (ajuste perfecto), "
                "así que no hay nada que probar. Revisa que el modelo no sea un ajuste trivial"}
    return normalidad_supuesto(residuos)


# ------------------------------------------------------------- estratificar por grupo
# --grupo COL runs the command once per level of COL and adds a comparative table. Each stratum has its own
# mean, sigma, specification limits and control limits: strata are never pooled into one index, because a
# Cpk of values with different specifications means nothing. A stratum with too few data is listed with its
# reason and gets no index (issue #177).
N_MIN_ESTRATO = {"resumen": 1, "capacidad": 10, "carta-imr": 10, "carta-xbar-r": 10, "carta-xbar-s": 10,
                 "carta-p": 10, "carta-u": 10, "sigma": 10}
N_AVISO_CAPACIDAD_ESTRATO = 30  # below this the index is computed but flagged as imprecise


def _etiquetas_grupo(s: pd.Series) -> pd.Series:
    """Text label of each row's group. A blank turns integer codes into decimals (1 becomes 1.0): restored."""
    if pd.api.types.is_float_dtype(s) and (s.dropna() % 1 == 0).all():
        s = s.astype("Int64")
    return s.astype("string").str.strip().replace("", pd.NA)


def _archivo_del_grupo(ruta: str, grupo: str, usados: set) -> str:
    """Chart file of a group. Different labels can give the same clean name ("a b", "a_b" and "a/b"), and "a"
    and "A" are the same file on Windows: a taken name, compared in lowercase, gets a number so that one
    group never overwrites the chart of another."""
    p = Path(ruta)
    base = f"{p.stem}_{re.sub(r'[^0-9A-Za-zÀ-ÿ.-]+', '_', grupo)}"
    nombre, k = f"{base}{p.suffix}", 1
    while nombre.lower() in usados:
        k += 1
        nombre = f"{base}_{k}{p.suffix}"
    usados.add(nombre.lower())
    return str(p.with_name(nombre))


def _limites_por_estrato(ruta: str, columna_grupo: str) -> dict[str, tuple]:
    """Reads the small file of group, LIE and LSE. A blank limit means that side has no limit."""
    df = leer(ruta)
    faltan = [c for c in (columna_grupo, "LIE", "LSE") if c not in df.columns]
    if faltan:
        sys.exit(f"Error: el archivo de límites necesita las columnas '{columna_grupo}', 'LIE' y 'LSE'; "
                 f"faltan {faltan}. Columnas: {list(df.columns)}")
    et = _etiquetas_grupo(df[columna_grupo])
    lie, lse = numerico(df["LIE"], avisar=False), numerico(df["LSE"], avisar=False)
    limites = {}
    for i in df.index[et.notna()]:
        g = str(et[i])
        if g in limites:
            sys.exit(f"Error: el grupo '{g}' aparece más de una vez en el archivo de límites. Cada grupo lleva una "
                     "sola fila.")
        if pd.isna(lie[i]) and pd.isna(lse[i]):
            sys.exit(f"Error: el grupo '{g}' no tiene ni LIE ni LSE en el archivo de límites.")
        limites[g] = (None if pd.isna(lie[i]) else float(lie[i]), None if pd.isna(lse[i]) else float(lse[i]))
    return limites


def estratificar(a, fn, comando: str, resumir, columna_n: str | None = None) -> dict:
    """Runs fn(a) on each level of a.grupo. `resumir(resultado)` gives the row of that group in the
    comparative table; `columna_n` is the column whose numbers are counted against the minimum."""
    df = leer(a.archivo)
    exigir_columnas(df, a.grupo)
    if columna_n:
        exigir_columnas(df, columna_n)
    registrar_vacias(df, [a.grupo])
    etiquetas = _etiquetas_grupo(df[a.grupo])
    limites = None
    if getattr(a, "limites", None):
        limites = _limites_por_estrato(a.limites, a.grupo)
    if comando == "capacidad" and limites is None and a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse, o un archivo con los límites de cada grupo en --limites")
    niveles = sorted(etiquetas.dropna().unique())
    if not niveles:
        sys.exit(f"Error: la columna '{a.grupo}' no tiene ningún valor.")
    minimo = N_MIN_ESTRATO[comando]
    res = {"estratificado_por": a.grupo, "grupos": {}, "no_calculados": {}, "comparativo": [],
           "notas": ["Cada grupo se calcula por separado: no hay un resultado global, porque mezclar grupos con "
                     "medias o especificaciones distintas daría un índice sin significado"]}
    if len(niveles) == 1:
        res["notas"].append(f"Solo hay 1 grupo ({niveles[0]}) en '{a.grupo}': revisa que sea la columna que estratifica")
    archivos_usados: set = set()
    for g in niveles:
        sub = df.loc[etiquetas == g]
        ns = argparse.Namespace(**vars(a))
        ns.archivo, ns.grupo, ns.limites = sub, None, None
        if getattr(a, "grafica", None):
            ns.grafica = _archivo_del_grupo(a.grafica, g, archivos_usados)
        n = int(numerico(sub[columna_n], avisar=False).notna().sum()) if columna_n else len(sub)
        if n < minimo:
            res["no_calculados"][g] = (f"{n} dato(s); se necesitan al menos {minimo} para calcular {comando} "
                                       "de un grupo")
            continue
        if comando == "capacidad":
            if limites is not None and g in limites:
                ns.lie, ns.lse = limites[g]
            elif a.lie is None and a.lse is None:
                res["no_calculados"][g] = "sin límites de especificación: no está en --limites y no hay --lie ni --lse"
                continue
            if ns.lie is not None and ns.lse is not None and ns.lie >= ns.lse:
                res["no_calculados"][g] = f"LIE ({ns.lie:g}) debe ser menor que LSE ({ns.lse:g})"
                continue
        try:
            r_g = fn(ns)
        except SystemExit as e:
            res["no_calculados"][g] = str(e.code).removeprefix("Error: ")
            continue
        if comando == "capacidad":
            r_g["LIE"], r_g["LSE"] = ns.lie, ns.lse
            if n < N_AVISO_CAPACIDAD_ESTRATO:
                r_g["aviso_tamano_estrato"] = (f"Solo hay {n} datos en este grupo: el índice es poco preciso; se "
                                               f"recomiendan al menos {N_AVISO_CAPACIDAD_ESTRATO}")
        res["grupos"][g] = r_g
        res["comparativo"].append({"grupo": g, "n": n, **resumir(r_g)})
    if limites is not None:
        sin_datos = sorted(set(limites) - set(niveles))
        if sin_datos:
            res["notas"].append(f"El archivo de límites trae grupos que no están en los datos: {sin_datos}")
    if not res["grupos"]:
        res["notas"].append("Ningún grupo tiene datos suficientes: no se calculó nada")
    return res


def _fila_resumen(r_g: dict) -> dict:
    return {k: r_g[k] for k in ("media", "desv_est", "mediana", "minimo", "maximo")}


def _fila_capacidad(r_g: dict) -> dict:
    corto, largo = r_g.get("corto_plazo", {}), r_g.get("largo_plazo", {})
    fila = {"LIE": r_g.get("LIE"), "LSE": r_g.get("LSE"), "media": r_g.get("media"),
            "Cp": corto.get("Cp"), "Cpk": corto.get("Cpk"), "Pp": largo.get("Pp"), "Ppk": largo.get("Ppk"),
            "evaluacion_Ppk": largo.get("evaluacion")}
    if "normalidad" in r_g:
        fila["normalidad"] = r_g["normalidad"].get("veredicto")
    return fila


def exigir_sin_grupo_con_etapa(a) -> None:
    """--grupo (one result per group) and --etapa/--fecha (limits per stage) are not combined: each one
    splits the rows in its own way and a combined result would be hard to read. Exits with a clear message."""
    if getattr(a, "grupo", None) and (getattr(a, "etapa", None) or getattr(a, "fecha", None)):
        sys.exit("Error: --grupo no se puede combinar con --etapa ni con --fecha. Usa uno solo: --grupo da un "
                 "resultado por grupo y --etapa da límites por etapa")


def _fila_carta(clave: str, n_clave: str):
    def fila(r_g: dict) -> dict:
        return {n_clave: r_g.get(n_clave), "LC": r_g[clave].get("LC"), "LCS": r_g[clave].get("LCS"),
                "LCI": r_g[clave].get("LCI"), "estable": str(r_g["conclusion"]).startswith("Proceso estable")}
    return fila


def _entero_o_columna(v: str):
    """--defectos and --unidades are whole numbers, or column names when sigma reads a file with --grupo."""
    try:
        return int(v)
    except ValueError:
        try:
            float(v)
        except ValueError:
            return v
        raise argparse.ArgumentTypeError(f"invalid int value: '{v}'")


def sigma_estratificado(a) -> dict:
    if not getattr(a, "archivo", None) or not getattr(a, "grupo", None):
        sys.exit("Error: para estratificar, indica el archivo y --grupo, y en --defectos y --unidades los nombres "
                 "de las columnas. Sin archivo, --defectos y --unidades son números.")
    if not isinstance(a.defectos, str) or not isinstance(a.unidades, str):
        sys.exit("Error: con archivo, --defectos y --unidades son los nombres de las columnas, no números.")
    df = leer(a.archivo)
    exigir_columnas(df, a.grupo, a.defectos, a.unidades)
    registrar_vacias(df, [a.grupo])
    etiquetas = _etiquetas_grupo(df[a.grupo])
    d, u = numerico(df[a.defectos], avisar=False), numerico(df[a.unidades], avisar=False)
    validas = etiquetas.notna() & d.notna() & u.notna()
    if not validas.any():
        sys.exit("Error: no hay filas con grupo, defectos y unidades. Revisa los nombres de las columnas.")
    res = {"estratificado_por": a.grupo, "grupos": {}, "no_calculados": {}, "comparativo": [],
           "notas": ["Cada grupo se calcula por separado, sumando sus filas: no hay un resultado global"]}
    for g in sorted(etiquetas[validas].unique()):
        mask = validas & (etiquetas == g)
        defectos, unidades = float(d[mask].sum()), float(u[mask].sum())
        if not (defectos.is_integer() and unidades.is_integer()):
            sys.exit(f"Error: en el grupo '{g}' los defectos o las unidades suman un valor que no es entero "
                     f"({defectos:g} y {unidades:g}). Son conteos.")
        if unidades < N_MIN_ESTRATO["sigma"]:
            res["no_calculados"][g] = (f"{unidades:g} unidad(es); se necesitan al menos {N_MIN_ESTRATO['sigma']} "
                                       "para calcular el nivel sigma de un grupo")
            continue
        try:
            r_g = cmd_sigma(argparse.Namespace(defectos=int(defectos), unidades=int(unidades),
                                               oportunidades=a.oportunidades, archivo=None, grupo=None))
        except SystemExit as e:
            res["no_calculados"][g] = str(e.code).removeprefix("Error: ")
            continue
        res["grupos"][g] = r_g
        res["comparativo"].append({"grupo": g, **{k: r_g[k] for k in ("defectos", "unidades", "DPU", "DPMO",
                                                                    "rendimiento_pct",
                                                                    "nivel_sigma_corto_plazo (Z+1.5)")}})
    if not res["grupos"]:
        res["notas"].append("Ningún grupo tiene datos suficientes: no se calculó nada")
    return res


# ------------------------------------------------------------------ comandos
def cmd_resumen(a):
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_resumen, "resumen", _fila_resumen, a.col)
    x = columna(leer(a.archivo), a.col, minimo=1)  # describing one value is not a conclusion
    q1, q3 = np.percentile(x, [25, 75])
    return {"n": int(len(x)), "media": r(x.mean()), "desv_est": r(x.std(ddof=1)),
            "minimo": r(x.min()), "Q1": r(q1), "mediana": r(x.median()), "Q3": r(q3),
            "maximo": r(x.max()), "rango": r(x.max() - x.min()),
            "asimetria": r(stats.skew(x, bias=False)), "curtosis": r(stats.kurtosis(x, bias=False))}


def cmd_normalidad(a):
    x = columna(leer(a.archivo), a.col, minimo=1)
    return {"n": int(len(x)), **prueba_normalidad(x.values)}


def sigma_dentro(df: pd.DataFrame, col: str, subgrupo: str | None) -> tuple[float, str]:
    if subgrupo:
        exigir_columnas(df, subgrupo)
        registrar_vacias(df, [subgrupo])
        g = pd.DataFrame({subgrupo: df[subgrupo], col: numerico(df[col], avisar=False)}).dropna().groupby(subgrupo)[col]
        ss = sum(((v - v.mean()) ** 2).sum() for _, v in g)
        gl = sum(len(v) - 1 for _, v in g)
        if gl == 0:
            sys.exit(f"Error: cada subgrupo de '{subgrupo}' tiene un solo dato y no se puede estimar la "
                     "desviación dentro de subgrupos. Revisa la columna de subgrupo o no la uses.")
        return math.sqrt(ss / gl), "desviación agrupada (pooled) de subgrupos"
    x = numerico(df[col], avisar=False).dropna().values
    mr = np.abs(np.diff(x))
    return mr.mean() / 1.128, "rango móvil promedio / d2 (1.128)"


def indices_capacidad(media: float, s: float, lie: float | None, lse: float | None) -> tuple:
    """Cp, Cpk, CPU, CPL for a normal process (AIAG SPC manual, 2nd ed., ch. 4):
    CPU = (LSE - mean) / 3s, CPL = (mean - LIE) / 3s, Cp = (LSE - LIE) / 6s, Cpk = min(CPU, CPL).
    With the overall sigma the same formulas give Pp, Ppk, PPU, PPL. One-sided specs give None."""
    cpu = (lse - media) / (3 * s) if lse is not None else None
    cpl = (media - lie) / (3 * s) if lie is not None else None
    cp = (lse - lie) / (6 * s) if lse is not None and lie is not None else None
    ck = min(v for v in (cpu, cpl) if v is not None)
    return cp, ck, cpu, cpl


def nivel_capacidad(c: float | None) -> str | None:
    # An index that could not be computed (None, nan, inf) has no rating; "NO capaz" would be a false verdict.
    if c is None or not math.isfinite(c):
        return None
    return "capaz (≥1.33)" if c >= 1.33 else "marginal (1.00 a 1.33)" if c >= 1.0 else "NO capaz (<1.00)"


def cmd_capacidad(a):
    if getattr(a, "grafica", None) is not None and not getattr(a, "percentiles", None):
        sys.exit("Error: --grafica es la gráfica de probabilidad del método de percentiles: úsala con --percentiles.")
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_capacidad, "capacidad", _fila_capacidad, a.col)
    if getattr(a, "limites", None):
        sys.exit("Error: --limites se usa junto con --grupo")
    # Non-normal methods, see the block "capacidad para datos no normales" below.
    if getattr(a, "transformacion", None) == "box-cox":
        return capacidad_box_cox(a)
    if getattr(a, "lambda_", None) is not None:
        sys.exit("Error: --lambda solo se usa con --transformacion box-cox")
    if getattr(a, "lambda_metodo", None) not in (None, METODO_LAMBDA_ML):
        sys.exit("Error: --lambda-metodo solo se usa con --transformacion box-cox")
    if getattr(a, "percentiles", None):
        return capacidad_percentiles(a)
    df = leer(a.archivo)
    x = columna(df, a.col)
    if a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse")
    exigir_variacion([x], f"en '{a.col}'")
    media, s_total = x.mean(), x.std(ddof=1)
    s_dentro, metodo = sigma_dentro(df, a.col, a.subgrupo)
    if a.subgrupo:
        exigir_variacion_subgrupos(df, a.col, a.subgrupo)
    cp, cpk, cpu, cpl = indices_capacidad(media, s_dentro, a.lie, a.lse)
    pp, ppk, ppu, ppl = indices_capacidad(media, s_total, a.lie, a.lse)
    # PPM esperados (largo plazo, desviación total)
    ppm = 0.0
    if a.lse is not None:
        ppm += stats.norm.sf((a.lse - media) / s_total) * 1e6
    if a.lie is not None:
        ppm += stats.norm.cdf((a.lie - media) / s_total) * 1e6
    observados = int((x > a.lse).sum() if a.lse is not None else 0) + \
        int((x < a.lie).sum() if a.lie is not None else 0)

    res = {
        "n": int(len(x)), "media": r(media), "LIE": a.lie, "LSE": a.lse,
        "sigma_dentro": r(s_dentro), "metodo_sigma_dentro": metodo, "sigma_total": r(s_total),
        "corto_plazo": {"Cp": r(cp), "Cpk": r(cpk), "CPU": r(cpu), "CPL": r(cpl), "evaluacion": nivel_capacidad(cpk)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm, 1), "fuera_de_especificacion_observados": observados,
        "nivel_sigma_aprox (Ppk*3 + 1.5)": r(3 * ppk + 1.5, 2),
        "normalidad": prueba_normalidad(x.values),
        "advertencia": "La capacidad solo es válida si el proceso es estable (revisa la carta de control) y los datos son normales.",
    }
    if normalidad_dudosa(res["normalidad"]):
        res["sugerencia"] = SUGERENCIA_NO_NORMAL
    return res


# ------------------------------------------------- capacidad para datos no normales
# Two methods for capability when the data are not normal (issue #17):
# * Box-Cox: transform the data and the spec limits with the same lambda, then the normal formulas.
#   Box and Cox (1964), "An analysis of transformations", JRSS B 26(2) 211-252.
# * Percentiles: fit a distribution and use the ISO 22514-2 percentile method (Clements 1989,
#   "Process capability calculations for non-normal distributions", Quality Progress 22(9) 95-100):
#   Pp = (LSE - LIE) / (P99.865 - P0.135), PPU = (LSE - P50) / (P99.865 - P50),
#   PPL = (P50 - LIE) / (P50 - P0.135), Ppk = min(PPU, PPL).
#   This is also Minitab's default ("Methods and formulas for Nonnormal Capability Analysis", ISO method).
SUGERENCIA_NO_NORMAL = ("La normalidad no está verificada, así que Cp, Cpk, Pp y Ppk calculados con la normal pueden "
                        "estar equivocados, sobre todo en las colas. Elige --transformacion box-cox o "
                        "--percentiles (método ISO 22514-2) por la forma de los datos y lo que se sabe del proceso, "
                        "antes de ver sus índices.")
LAMBDA_MIN, LAMBDA_MAX = -5.0, 5.0  # Minitab searches lambda in [-5, 5]
METODO_LAMBDA_ML, METODO_LAMBDA_MINITAB = "max-verosimilitud", "minitab"
# Rounded values that Minitab lists as common in "Methods and formulas for Box-Cox Transformation"
# (table "Common lambda values": 2, 0.5, 0, -0.5, -1).
LAMBDAS_REDONDEADOS = (2.0, 0.5, 0.0, -0.5, -1.0)
N_MIN_NO_NORMAL = 100  # Minitab Assistant, Capability Analysis guidelines: at least 100 data points
# Tail probabilities of the ISO method: Φ(-3) and Φ(3), the 0.135 % and 99.865 % points. With a
# normal distribution P99.865 - P50 = 3σ exactly, so the method gives the classic Pp and Ppk.
P_BAJO, P_ALTO = stats.norm.cdf(-3), stats.norm.cdf(3)


def normalidad_dudosa(res: dict) -> bool:
    """True when the "veredicto" of prueba_normalidad() does not support the normal capability
    formulas: "no normal" or "no concluyente". None (too few or equal values) gives no suggestion."""
    return res.get("veredicto") in ("no normal", "no concluyente")


def datos_no_normales(a) -> tuple[pd.DataFrame, pd.Series]:
    """Reads the column for the non-normal methods and refuses data that cannot be analyzed."""
    df = leer(a.archivo)
    if getattr(a, "subgrupo", None):
        exigir_columnas(df, a.subgrupo)
    x = columna(df, a.col, minimo=1)  # already drops blanks, text and infinite values with a warning
    if a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse")
    if a.lie is not None and a.lse is not None and a.lie >= a.lse:
        sys.exit("Error: --lie debe ser menor que --lse")
    if len(x) < 3:
        sys.exit("Error: se necesitan al menos 3 valores para estimar la capacidad")
    if np.ptp(x.values) == 0:
        sys.exit("Error: todos los valores son iguales; sin variación no se puede estimar la capacidad")
    return df, x


def aviso_tamano(n: int) -> str | None:
    if n >= N_MIN_NO_NORMAL:
        return None
    return (f"Solo hay {n} datos. Las colas (0.135 % y 99.865 %) se extrapolan del ajuste y el índice es "
            f"poco preciso; se recomiendan al menos {N_MIN_NO_NORMAL} datos.")


def fuera_observados(x: pd.Series, lie: float | None, lse: float | None) -> int:
    return int((x > lse).sum() if lse is not None else 0) + int((x < lie).sum() if lie is not None else 0)


# Warnings for the case where the fitted model does not describe the tails.
ALFA_COLAS = 0.01   # stricter than ALFA: it runs on every analysis and must only speak when it is clear
A2_AJUSTE_POBRE = 1.035  # D'Agostino and Stephens (1986), Goodness-of-Fit Techniques, table 4.7: 1 % point of the
# modified A² (A² (1 + 0.75/n + 2.25/n²)) for the normal with estimated parameters (the same constants as
# scipy.stats.anderson; table numbers not checked against the book: the p value formulas of prueba_normalidad cite table 4.9
# for the same case). The Weibull point is 1.038 (table 4.17, also unchecked); gamma depends on the shape and 1.035 is used as
# an approximation. It is a warning, not a test: in simulation it fires on about 1 % of well fitted data sets.


def aviso_colas(x: pd.Series, lie: float | None, lse: float | None, ppm: float) -> str | None:
    """Warns when the model expects far fewer parts out of specification than the data show.

    Exact one sided binomial test: with n parts and an expected fraction p out of specification, the
    probability of seeing k or more is P(X >= k) = binom.sf(k - 1, n, p). Below ALFA_COLAS the model
    underestimates the tails, which is what heavy tailed data do (Student t, outliers, mixtures).
    `ppm` is the expected number out per million, as reported in the result.
    """
    n, k = len(x), fuera_observados(x, lie, lse)
    if k == 0:
        return None
    p = min(max(ppm / 1e6, 0.0), 1.0)
    p_valor = float(stats.binom.sf(k - 1, n, p))
    if p_valor >= ALFA_COLAS:
        return None
    return (f"Hay {k} de {n} piezas fuera de especificación ({k / n * 1e6:.0f} PPM observados) y el modelo espera "
            f"solo {ppm:.1f} PPM; ver {k} o más tendría una probabilidad de {p_valor:.2g} (binomial exacta). "
            "El modelo subestima las colas, así que el índice es demasiado optimista: no lo reportes como "
            "confiable. Revisa la gráfica de probabilidad y los datos atípicos.")


def aviso_ajuste_pobre(a2: float, n: int) -> str | None:
    """Warns when even the best candidate has a large Anderson-Darling A² (see A2_AJUSTE_POBRE)."""
    a2_mod = a2 * (1 + 0.75 / n + 2.25 / n ** 2)
    if a2_mod <= A2_AJUSTE_POBRE:
        return None
    return (f"Ninguna distribución ajusta bien: el menor A² es {a2:.2f} (ajustado por tamaño {a2_mod:.2f}, "
            f"mayor que {A2_AJUSTE_POBRE}, el valor crítico al 1 % de D'Agostino y Stephens). Las colas del "
            "ajuste no están respaldadas por los datos, así que el índice no es confiable. Revisa la gráfica "
            "de probabilidad y los datos atípicos.")


def lambda_box_cox(x: np.ndarray) -> tuple[float, list]:
    """Maximum likelihood lambda and its 95 % confidence interval (Box and Cox 1964, section 3).

    Profile log likelihood: llf(λ) = (λ - 1) Σ ln x - (n/2) ln(σ̂²(λ)), with σ̂² the variance
    (divisor n) of the transformed data. The interval holds every λ with
    llf(λ) ≥ llf(λ̂) - χ²(0.95, 1) / 2. The search is bounded to [-5, 5], as in Minitab.
    Minitab estimates λ from the within subgroup sigma, so its λ can differ slightly; use --lambda
    to reproduce a given value.
    """
    from scipy import optimize
    menos_llf = lambda lam: -stats.boxcox_llf(lam, x)  # noqa: E731
    opt = optimize.minimize_scalar(menos_llf, bounds=(LAMBDA_MIN, LAMBDA_MAX), method="bounded",
                                   options={"xatol": 1e-10})
    lam, llf_max = float(opt.x), -float(opt.fun)
    corte = llf_max - stats.chi2.ppf(0.95, 1) / 2
    g = lambda l: -menos_llf(l) - corte  # noqa: E731
    bajo = optimize.brentq(g, LAMBDA_MIN, lam) if g(LAMBDA_MIN) < 0 < g(lam) else None
    alto = optimize.brentq(g, lam, LAMBDA_MAX) if g(LAMBDA_MAX) < 0 < g(lam) else None
    return lam, [bajo, alto]


def lambda_minitab(x: pd.Series, subgrupo: pd.Series | None) -> tuple[float, list, float | None]:
    """λ that minimizes the within sigma of the standardized Box-Cox values, as Minitab documents.

    Source: Minitab, "Methods and formulas for Box-Cox Transformation" (support.minitab.com, Stat >
    Control Charts > Box-Cox Transformation) and "All statistics and graphs for Box-Cox Transformation".
    * Optimal λ is the value in [-5, 5] that minimizes σ of Z_i = (Y^λ - 1) / (λ G^(λ-1)), or
      Z_i = G ln Y when λ = 0, with G the geometric mean. σ is the pooled standard deviation for
      subgroups and the average moving range / d2 for individual values. Dividing σ by the constants
      c4 or d2 does not depend on λ, so it does not move the minimum and is left out of the search.
    * "If an appropriate rounded value for λ falls within the confidence interval, then you can use the
      rounded value": the rounded candidates are the ones in the table of common values (LAMBDAS_REDONDEADOS).
    Not documented by Minitab, so chosen here (see the PR): (1) the confidence interval, taken as the
    profile likelihood cut with σ in place of the ML sigma: ln σ(λ) <= ln σ(λ̂) + χ²(0.95, 1) / (2 n),
    since the log likelihood of Z is -n ln σ(λ) + constant (Box and Cox 1964); (2) with several rounded
    values inside the interval, the one closest to the optimal λ.
    Returns the optimal λ, its interval and the rounded value (None when no candidate falls inside).
    """
    from scipy import optimize
    y = x.values
    n = len(y)
    ln_g = float(np.log(y).mean())
    g = math.exp(ln_g)
    xg = y / g
    if subgrupo is not None:
        codigos, _ = pd.factorize(subgrupo.values)
        ok = codigos >= 0  # factorize marks blanks with -1, the same rows sigma_dentro drops
        codigos, xg_s = codigos[ok], xg[ok]
        cuenta = np.bincount(codigos)
        gl = int((cuenta - 1).sum())
        if gl == 0:
            sys.exit("Error: cada subgrupo tiene un solo dato y no se puede estimar la "
                     "desviación dentro de subgrupos. Revisa la columna de subgrupo o no la uses.")

    def ln_sigma(lam):
        # Z = G * boxcox(x / G) plus a constant, and a constant does not change sigma; G scales every λ equally.
        z = np.log(xg) if lam == 0 else np.expm1(lam * np.log(xg)) / lam
        if subgrupo is not None:
            zs = z[ok]
            medias = np.bincount(codigos, zs) / cuenta
            s = math.sqrt(((zs - medias[codigos]) ** 2).sum() / gl)
        else:
            s = float(np.abs(np.diff(z)).mean())
        # sigma 0 (all values equal after the transformation) is never the minimum we want
        return math.log(s) if s > 0 and math.isfinite(s) else math.inf

    rejilla = np.linspace(LAMBDA_MIN, LAMBDA_MAX, 2001)
    valores = np.array([ln_sigma(l) for l in rejilla])
    k = int(np.argmin(valores))
    a_, b_ = rejilla[max(k - 1, 0)], rejilla[min(k + 1, len(rejilla) - 1)]
    opt = optimize.minimize_scalar(ln_sigma, bounds=(a_, b_), method="bounded", options={"xatol": 1e-10})
    lam, ln_min = float(opt.x), float(opt.fun)
    corte = ln_min + stats.chi2.ppf(0.95, 1) / (2 * n)
    h = lambda l: ln_sigma(l) - corte  # noqa: E731
    bajo = optimize.brentq(h, LAMBDA_MIN, lam) if h(LAMBDA_MIN) > 0 > h(lam) else None
    alto = optimize.brentq(h, lam, LAMBDA_MAX) if h(LAMBDA_MAX) > 0 > h(lam) else None
    dentro = [c for c in LAMBDAS_REDONDEADOS if (bajo is None or c >= bajo) and (alto is None or c <= alto)]
    redondeado = min(dentro, key=lambda c: abs(c - lam)) if dentro else None
    return lam, [bajo, alto], redondeado


def capacidad_box_cox(a):
    """Capability on Box-Cox transformed data (Minitab, "Methods and formulas for Normal Capability
    Analysis" with the Box-Cox transformation option; Montgomery, Introduction to Statistical Quality
    Control, 8th ed., section 8.2.4).

    The transformation is y(λ) = (x^λ - 1) / λ, or ln x when λ = 0. It is increasing for every λ, so
    LIE stays the lower limit. Minitab uses x^λ, which reverses the order when λ < 0 and swaps the
    limits; both give the same indices because a capability index does not change under a positive
    linear rescaling. The data and both limits must be greater than 0.

    Data and limits are divided by G, the geometric mean of the data, before the transformation.
    ((x/G)^λ - 1) / λ = G^-λ (x^λ - 1) / λ + (G^-λ - 1) / λ is a positive linear function of the
    textbook y(λ), so λ and every index stay the same, but the values stay near 0 and keep their
    precision. Without it, data such as 1000 ± 0.5 with λ = -5 give x^λ ≈ 1e-15 and every value
    rounds to the same double (QA report of PR #48).
    """
    from scipy.special import boxcox
    df, x = datos_no_normales(a)
    no_positivos = int((x <= 0).sum())
    if no_positivos:
        sys.exit(f"Error: Box-Cox no aplica porque '{a.col}' tiene valores de 0 o menos ({no_positivos} de {len(x)}, "
                 f"mínimo {x.min():g}). Con esos valores --percentiles solo puede usar la normal y da el mismo "
                 "resultado que la capacidad normal, así que no corrige la falta de normalidad. Hace falta otra "
                 "distribución (Johnson o con umbral) que este script no tiene: pide ayuda al Black Belt. "
                 "No sumes una constante sin una justificación física: cambia el resultado.")
    for nombre, lim in (("--lie", a.lie), ("--lse", a.lse)):
        if lim is not None and lim <= 0:
            sys.exit(f"Error: Box-Cox no puede transformar {nombre} = {lim:g} porque no es mayor que 0. "
                     "Si 0 es un límite natural (no hay valores menores), quita ese límite y analiza solo el otro lado, "
                     "o usa --percentiles.")
    if a.lambda_ is not None and not LAMBDA_MIN <= a.lambda_ <= LAMBDA_MAX:
        sys.exit(f"Error: --lambda debe estar entre {LAMBDA_MIN:g} y {LAMBDA_MAX:g}")
    metodo_lambda = getattr(a, "lambda_metodo", None) or METODO_LAMBDA_ML
    if getattr(a, "lambda_metodo", None) is not None and a.lambda_ is not None:
        sys.exit("Error: --lambda fija el valor de λ y no se combina con --lambda-metodo; usa solo una de las dos")
    g_media = math.exp(np.log(x.values).mean())  # geometric mean G, see the docstring
    xg = x.values / g_media
    redondeado = None
    if metodo_lambda == METODO_LAMBDA_MINITAB:
        subg = df.loc[x.index, a.subgrupo] if a.subgrupo else None
        lam_opt, intervalo, redondeado = lambda_minitab(x, subg)
        lam = lam_opt if redondeado is None else redondeado
        origen = ("método de Minitab: λ que minimiza la sigma dentro (subgrupos o rango móvil) en [-5, 5], "
                  + (f"redondeado a {redondeado:g} porque cae dentro del intervalo de 95 %" if redondeado is not None
                     else "sin redondear porque ningún valor común (2, 0.5, 0, -0.5, -1) cae dentro del intervalo de 95 %"))
    else:
        lam_opt, intervalo = lambda_box_cox(xg)  # the profile likelihood of x / G has the same maximum
        lam = lam_opt if a.lambda_ is None else a.lambda_
        origen = ("máxima verosimilitud en [-5, 5]" if a.lambda_ is None else "indicada con --lambda")
    xt = pd.Series(boxcox(xg, lam), index=x.index)
    lie_t = float(boxcox(a.lie / g_media, lam)) if a.lie is not None else None
    lse_t = float(boxcox(a.lse / g_media, lam)) if a.lse is not None else None
    if not np.isfinite(xt).all() or any(v is not None and not math.isfinite(v) for v in (lie_t, lse_t)):
        sys.exit("Error: la transformación se desborda con estos datos y este λ; revisa las unidades o usa --percentiles")
    # The transformation is strictly increasing, so distinct values must stay distinct. If they merge,
    # double precision is not enough and any index would be wrong.
    if xt.nunique() < x.nunique():
        sys.exit(f"Error: con λ = {lam:g} la transformación Box-Cox pierde precisión y valores distintos quedan "
                 "iguales; los índices saldrían equivocados. Revisa si los datos necesitan transformación "
                 "(prueba la capacidad normal o --lambda 1) o usa --percentiles.")
    # Same columns as the original file, so sigma_dentro sees the same subgroups and the same order.
    dft = df.copy()
    dft[a.col] = np.nan
    dft.loc[xt.index, a.col] = xt.values
    media, s_total = xt.mean(), xt.std(ddof=1)
    s_dentro, metodo = sigma_dentro(dft, a.col, a.subgrupo)
    for nombre, s_ in (("total", s_total), ("dentro de subgrupos", s_dentro)):
        if not (math.isfinite(s_) and s_ > 0):
            sys.exit(f"Error: la desviación {nombre} de los datos transformados es {s_:g}, así que no se pueden "
                     "calcular los índices con Box-Cox. Revisa los datos y los subgrupos, o usa --percentiles.")
    if a.subgrupo:  # after the check above: a sigma that is not exactly 0 can still be only rounding
        exigir_variacion_subgrupos(df, a.col, a.subgrupo)
    cp, cpk, cpu, cpl = indices_capacidad(media, s_dentro, lie_t, lse_t)
    pp, ppk, ppu, ppl = indices_capacidad(media, s_total, lie_t, lse_t)
    # PPM from the normal fit on the transformed scale. The transformation is increasing, so
    # P(x > LSE) = P(y > LSE transformed).
    ppm = (stats.norm.sf((lse_t - media) / s_total) if lse_t is not None else 0.0) + \
        (stats.norm.cdf((lie_t - media) / s_total) if lie_t is not None else 0.0)
    bajo, alto = intervalo
    lectura = []
    if bajo is None and alto is None:
        # The 95 % interval covers all of [-5, 5]: the likelihood is flat and λ̂ means nothing.
        lectura.append("el intervalo del 95 % cubre todo el rango de -5 a 5: con estos datos no se puede estimar λ "
                       "y el λ óptimo no tiene significado. Si los datos son normales usa la capacidad normal; "
                       "si quieres Box-Cox, fija --lambda 1 (sin transformación)")
    else:
        if (bajo is None or bajo <= 1) and (alto is None or alto >= 1):
            lectura.append("el intervalo incluye λ = 1: los datos quizá no necesitan transformación")
        if (bajo is None or bajo <= 0) and (alto is None or alto >= 0):
            lectura.append("el intervalo incluye λ = 0: el logaritmo natural (--lambda 0) es una opción más fácil de explicar")
    normalidad = prueba_normalidad(xt.values)
    res = {
        "metodo": "Transformación Box-Cox de datos y límites con el mismo λ; índices con la normal en la escala transformada",
        "n": int(len(x)), "LIE": a.lie, "LSE": a.lse,
        "lambda_usada": r(lam), "metodo_lambda": "indicado con --lambda" if a.lambda_ is not None else (
            "minitab (mínima sigma dentro)" if metodo_lambda == METODO_LAMBDA_MINITAB
            else "máxima verosimilitud (por defecto)"),
        "origen_lambda": origen,
        "lambda_optima": r(lam_opt),
        "intervalo_95_lambda": [r(bajo) if bajo is not None else "< -5", r(alto) if alto is not None else "> 5"],
        "lectura_lambda": "; ".join(lectura) or "el intervalo no incluye 0 ni 1",
        "media_geometrica_G": r(g_media, 6),
        "transformacion": "ln(x / G)" if lam == 0 else f"((x / G)^{r(lam)} - 1) / {r(lam)}",
        # Significant figures, not decimals: on the x / G scale the values can be as small as 1e-4.
        "LIE_transformado": r_sig(lie_t), "LSE_transformado": r_sig(lse_t),
        "media_transformada": r_sig(media), "sigma_dentro_transformada": r_sig(s_dentro),
        "metodo_sigma_dentro": metodo, "sigma_total_transformada": r_sig(s_total),
        "corto_plazo": {"Cp": r(cp), "Cpk": r(cpk), "CPU": r(cpu), "CPL": r(cpl), "evaluacion": nivel_capacidad(cpk)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm * 1e6, 1),
        "fuera_de_especificacion_observados": fuera_observados(x, a.lie, a.lse),
        "normalidad_datos_transformados": normalidad,
    }
    avisos = [t for t in (aviso_colas(x, a.lie, a.lse, res["ppm_esperado_largo_plazo"]), aviso_tamano(len(x))) if t]
    if normalidad_dudosa(normalidad):
        avisos.append("Los datos transformados tampoco parecen normales: los índices no son confiables. "
                      "Prueba --percentiles con otra distribución.")
    avisos.append("La capacidad solo es válida si el proceso es estable (revisa la carta de control).")
    res["advertencia"] = " ".join(avisos)
    return res


def _ajuste_normal(x):
    # Mean and s with divisor n - 1, as in the normal capability, so the ISO method reproduces Pp and Ppk.
    m, s = x.mean(), x.std(ddof=1)
    return stats.norm(loc=m, scale=s), {"media": r(m, 6), "desv_est": r(s, 6)}


def _ajuste_lognormal(x):
    # Closed form maximum likelihood: mean and standard deviation (divisor n) of ln x.
    ln = np.log(x)
    mu, sigma = ln.mean(), ln.std(ddof=0)
    return stats.lognorm(s=sigma, scale=math.exp(mu)), {"ubicacion (media de ln x)": r(mu, 6), "escala (desv. de ln x)": r(sigma, 6)}


def _ajuste_weibull(x):
    # Two parameter maximum likelihood, threshold fixed at 0.
    forma, _, escala = stats.weibull_min.fit(x, floc=0)
    return stats.weibull_min(forma, scale=escala), {"forma": r(forma, 6), "escala": r(escala, 6)}


def _ajuste_gamma(x):
    # Two parameter maximum likelihood, threshold fixed at 0.
    forma, _, escala = stats.gamma.fit(x, floc=0)
    return stats.gamma(forma, scale=escala), {"forma": r(forma, 6), "escala": r(escala, 6)}


# name: (fit function, needs every value > 0)
DISTRIBUCIONES = {"normal": (_ajuste_normal, False), "lognormal": (_ajuste_lognormal, True),
                  "weibull": (_ajuste_weibull, True), "gamma": (_ajuste_gamma, True)}


def anderson_darling_ajuste(x: np.ndarray, dist) -> float:
    """Anderson-Darling A² of the data against a fitted distribution, the statistic Minitab shows in
    Individual Distribution Identification: A² = -n - (1/n) Σ (2i - 1) [ln F(x_i) + ln(1 - F(x_(n+1-i)))].
    Lower means a closer fit. logcdf and logsf keep the tails finite."""
    z = np.sort(x)
    n = len(z)
    i = np.arange(1, n + 1)
    return float(-n - np.sum((2 * i - 1) * (dist.logcdf(z) + dist.logsf(z[::-1]))) / n)


def capacidad_percentiles(a):
    """Overall capability with the ISO 22514-2 percentile method on a fitted distribution.

    With --percentiles (auto) every candidate that fits the data is fitted by maximum likelihood and
    the one with the lowest Anderson-Darling A² is used. A² compares the candidates; it is not a p value,
    so look at the probability plot too. Only overall indices (Pp, Ppk) are given, as in Minitab.
    """
    df, x = datos_no_normales(a)
    v = x.values.astype(float)
    elegida = a.percentiles
    positivos = bool((v > 0).all())
    if elegida != "auto" and DISTRIBUCIONES[elegida][1] and not positivos:
        sys.exit(f"Error: la distribución {elegida} solo admite valores mayores que 0 y '{a.col}' tiene valores "
                 f"de 0 o menos ({int((v <= 0).sum())} de {len(v)}). --percentiles normal da el mismo resultado que la "
                 "capacidad normal; para datos no normales con ceros hace falta otra distribución (Johnson o con "
                 "umbral) que este script no tiene: pide ayuda al Black Belt.")
    candidatas = list(DISTRIBUCIONES) if elegida == "auto" else [elegida]
    ajustes, descartadas = {}, []
    for nombre in candidatas:
        ajustar, solo_positivos = DISTRIBUCIONES[nombre]
        if solo_positivos and not positivos:
            descartadas.append(f"{nombre}: solo admite valores mayores que 0")
            continue
        dist, parametros = ajustar(v)
        a2 = anderson_darling_ajuste(v, dist)
        if math.isfinite(a2):
            ajustes[nombre] = (dist, parametros, a2)
        else:
            descartadas.append(f"{nombre}: el ajuste no converge con estos datos")
    if not ajustes:
        sys.exit("Error: ninguna distribución se pudo ajustar a estos datos")
    mejor = min(ajustes, key=lambda k: ajustes[k][2])
    dist = ajustes[mejor][0]
    p_bajo, p50, p_alto = (float(dist.ppf(q)) for q in (P_BAJO, 0.5, P_ALTO))
    ppu = (a.lse - p50) / (p_alto - p50) if a.lse is not None else None
    ppl = (p50 - a.lie) / (p50 - p_bajo) if a.lie is not None else None
    pp = (a.lse - a.lie) / (p_alto - p_bajo) if a.lse is not None and a.lie is not None else None
    ppk = min(c for c in (ppu, ppl) if c is not None)
    ppm = (float(dist.sf(a.lse)) if a.lse is not None else 0.0) + (float(dist.cdf(a.lie)) if a.lie is not None else 0.0)
    res = {
        "metodo": "Percentiles ISO 22514-2 (0.135 %, 50 % y 99.865 %) de la distribución ajustada",
        "n": int(len(v)), "LIE": a.lie, "LSE": a.lse,
        "distribucion": mejor,
        "seleccion": "menor Anderson-Darling entre las candidatas" if elegida == "auto" else "indicada con --percentiles",
        "ajustes": [{"distribucion": k, "anderson_darling_A2": r(ajustes[k][2]), **ajustes[k][1]}
                    for k in sorted(ajustes, key=lambda k: ajustes[k][2])],
        "percentiles": {"P0.135": r(p_bajo, 6), "P50 (mediana)": r(p50, 6), "P99.865": r(p_alto, 6)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm * 1e6, 1),
        "fuera_de_especificacion_observados": fuera_observados(x, a.lie, a.lse),
    }
    if descartadas:
        res["descartadas"] = descartadas
    avisos = []
    if mejor == "normal":
        causa = ("Hay valores de 0 o menos, así que lognormal, Weibull y gamma no aplican y solo queda la normal. "
                 if descartadas else "")
        avisos.append(causa + "Con la normal el método de percentiles da los mismos Pp y Ppk que la capacidad normal: "
                      "no se aplicó ningún método para datos no normales. Si los datos no son normales, este "
                      "resultado no los corrige; hace falta otra distribución (Johnson o con umbral) que este script "
                      "no tiene, o pide ayuda al Black Belt.")
    avisos += [t for t in (aviso_colas(x, a.lie, a.lse, res["ppm_esperado_largo_plazo"]),
                           aviso_ajuste_pobre(ajustes[mejor][2], len(v)), aviso_tamano(len(v))) if t]
    if a.subgrupo:
        avisos.append("El método de percentiles solo da índices de largo plazo (Pp, Ppk); --subgrupo no se usa.")
    avisos.append("Anderson-Darling compara las distribuciones entre sí pero no prueba que el ajuste sea bueno: "
                  "revisa la gráfica de probabilidad. La capacidad solo es válida si el proceso es estable.")
    res["advertencia"] = " ".join(avisos)
    if getattr(a, "grafica", None) is not None:
        ruta = a.grafica if Path(a.grafica).suffix else f"{a.grafica}.png"
        try:  # a plot that cannot be saved does not lose the indices, also with --grupo
            if not a.grafica.strip():
                raise ValueError("la ruta está vacía")
            grafica_de_probabilidad(v, dist, mejor, a.col, ruta)
            res["grafica"] = ruta
        except (OSError, ValueError) as e:
            res["grafica_error"] = f"No se pudo guardar la gráfica en '{ruta}': revisa la carpeta y la extensión ({e})"
    return res


def grafica_de_probabilidad(v: np.ndarray, dist, nombre: str, col: str, ruta: str) -> None:
    """Data against the quantiles of the fitted distribution, at the plotting positions (i - 0.375) / (n + 0.25)
    (Blom). A good fit follows the straight line, also at both ends, which is what the indices extrapolate."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n = len(v)
    teoricos = dist.ppf((np.arange(1, n + 1) - 0.375) / (n + 0.25))
    observados = np.sort(v)
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot(teoricos, observados, "o", markersize=4)
    extremos = [min(teoricos[0], observados[0]), max(teoricos[-1], observados[-1])]
    ax.plot(extremos, extremos, color="gray", linewidth=1)
    ax.set_title(f"Gráfica de probabilidad ({nombre}): {col}")
    ax.set_xlabel(f"Cuantiles de la distribución {nombre} ajustada")
    ax.set_ylabel("Datos ordenados")
    try:
        fig.tight_layout(); fig.savefig(ruta, dpi=120)
    finally:
        plt.close(fig)


def cmd_sigma(a):
    if (getattr(a, "archivo", None) or getattr(a, "grupo", None)
            or isinstance(a.defectos, str) or isinstance(a.unidades, str)):
        return sigma_estratificado(a)
    if a.unidades < 1 or a.oportunidades < 1:
        sys.exit("Error: --unidades y --oportunidades deben ser 1 o más.")
    oportunidades = a.unidades * a.oportunidades
    if not 0 <= a.defectos <= oportunidades:
        sys.exit(f"Error: --defectos debe estar entre 0 y {oportunidades} (unidades por oportunidades). Si una "
                 f"unidad puede tener varios defectos, indica cuántas oportunidades tiene con --oportunidades.")
    dpmo = a.defectos / oportunidades * 1e6
    rendimiento = 1 - a.defectos / oportunidades
    z_lp = stats.norm.ppf(rendimiento) if 0 < rendimiento < 1 else float("inf")
    return {"defectos": a.defectos, "unidades": a.unidades, "oportunidades_por_unidad": a.oportunidades,
            "DPU": r(a.defectos / a.unidades), "DPMO": r(dpmo, 1), "rendimiento_pct": r(rendimiento * 100, 4),
            "Z_largo_plazo": r(z_lp, 2), "nivel_sigma_corto_plazo (Z+1.5)": r(z_lp + 1.5, 2)}


ETIQUETA_REGLA1 = "Regla 1: fuera de los límites de control"
ETIQUETA_REGLA2 = "Regla 2: 9 seguidos del mismo lado (se marca el punto que completa los 9)"
ETIQUETA_CAMBIO = "Cambio de etapa"


def dibujar_carta(ax, x, valores, lc, lcs, lci, titulo, fuera=(), corridas=(), cortes=(), etapas=()) -> None:
    """Draw one control chart on `ax`, the same way for every chart.

    `lc`, `lcs` and `lci` are a number or one value per point (limits that change with the subgroup
    size); `lci` may be None. `fuera` and `corridas` are 0 based positions of the points that break
    rule 1 and rule 2. Rule 1 points get a red X, rule 2 points an orange diamond, and the legend
    says what each mark means. A point that breaks both rules gets both marks.

    `cortes` are the x positions where a new stage starts (each one gets a dotted vertical line) and
    `etapas` the name of each stage, one more than `cortes`. With cuts the limits are drawn as one flat
    segment per stage, so a limit changes exactly on the line."""
    x, valores = np.asarray(x), np.asarray(valores, dtype=float)
    bordes = [-math.inf, *cortes, math.inf]

    def linea(y, **estilo):
        if np.ndim(y) == 0:
            return ax.axhline(float(y), **estilo)
        if not len(cortes):
            return ax.plot(x, y, drawstyle="steps-mid", **estilo)[0]
        y = np.asarray(y, dtype=float)
        for k in range(len(bordes) - 1):
            dentro = (x >= bordes[k]) & (x < bordes[k + 1])
            if dentro.any():
                ax.plot(x[dentro], y[dentro], **{**estilo, "label": estilo.get("label") if k == 0 else "_nolegend_"})

    ax.plot(x, valores, "o-", ms=3, c="C0", label="Dato")
    linea(lc, c="g", label="Línea central")
    linea(lcs, ls="--", c="r", label="Límites de control")
    if lci is not None:
        linea(lci, ls="--", c="r")
    for posiciones, estilo in ((list(corridas), dict(marker="D", ms=10, mfc="none", mec="darkorange", mew=2,
                                                     label=ETIQUETA_REGLA2)),
                               (list(fuera), dict(marker="X", ms=9, c="red", label=ETIQUETA_REGLA1))):
        if posiciones:
            ax.plot(x[posiciones], valores[posiciones], ls="none", **estilo)
    for k, corte in enumerate(cortes):
        ax.axvline(corte, ls=":", c="gray", label=ETIQUETA_CAMBIO if k == 0 else "_nolegend_")
    for nombre, inicio in zip(etapas, [x.min(), *cortes]):
        ax.annotate(str(nombre), xy=(inicio, 0.0), xycoords=("data", "axes fraction"), xytext=(3, 3),
                    textcoords="offset points", ha="left", va="bottom", fontsize=8, color="dimgray")
    ax.set_title(titulo)
    ax.legend(fontsize=8, loc="best")


# ------------------------------------------------------ cartas por etapas
# --etapa COL gives each stage its own limits, computed only from the points of that stage, with the same
# formulas and rules as the chart without stages. A stage is a block of consecutive rows with the same label,
# in file order (the order of time), as a subgroup is in subgrupos_de. The limits of a stage are not carried
# to the next one: a rule 2 run or a moving range never crosses the change line.
# Minimum for a verdict: rule 2 needs 9 points on one side to fire, so a stage with fewer than 9 points cannot
# show the chart is "in control" (the same threshold as gage-estabilidad). From 9 to 19 points there is a
# verdict, marked as provisional, because the charts recommend 20 to 25 points to fix limits.
# A "month in control" is a calendar month (year and month of the date column) where the last stage has at
# least 1 point and no point with a signal: rule 1 and rule 2 of the main chart and the same rule on the
# range, standard deviation or moving range chart. A signal belongs to the month of the point that shows it
# (rule 2: the point that completes the 9). Months in control are counted backwards from the latest month
# of the last stage and the count stops at the first month with a signal or with no data. Consecutive months
# is a plain count of calendar months, not a statistical method.
MIN_PUNTOS_VEREDICTO = 9
PUNTOS_RECOMENDADOS = 20
MESES_EN_CONTROL = 4


def etapas_de(df: pd.DataFrame, etapa: str) -> list[tuple[str, pd.DataFrame]]:
    """Stages as consecutive runs of the same label in the column `etapa`, in file order. A label that comes
    back after another one is an error, as with subgroups: joining it would mix two moments in one set of
    limits. Rows with no stage are left out of every stage and reported as ignored cells."""
    exigir_columnas(df, etapa)
    registrar_vacias(df, [etapa])
    sin_etapa = int(df[etapa].isna().sum())
    if sin_etapa:
        print(f"Aviso: {sin_etapa} filas sin etapa en '{etapa}' se ignoraron.", file=sys.stderr)
    con = df[df[etapa].notna()]
    bloque = (con[etapa] != con[etapa].shift()).cumsum()
    fila = pd.Series(con.index + 2, index=con.index)
    bloques = fila.groupby(bloque, sort=False).agg(["min", "max"]).assign(g=con[etapa].groupby(bloque, sort=False).first())
    repetidas = bloques[bloques["g"].duplicated(keep=False)]
    if not repetidas.empty:
        detalle = []
        for g, b in list(repetidas.groupby("g", sort=False))[:3]:
            tramos = [f"{d}" if d == h else f"{d} a {h}" for d, h in zip(b["min"], b["max"])]
            detalle.append(f"'{etiqueta_subgrupo(g)}' (filas {' y '.join(tramos[:3])})")
        sys.exit("Error: cada etapa debe ser un bloque de filas seguidas con la misma etiqueta, en orden de "
                 f"tiempo, y estas etiquetas reaparecen después de otras: {', '.join(detalle)}. "
                 "Juntarlas mezclaría momentos distintos en un solo juego de límites. Usa una etiqueta distinta "
                 "para cada etapa, por ejemplo 'Antes' y 'Después'.")
    if con.empty:
        sys.exit(f"Error: la columna '{etapa}' no tiene ninguna etapa.{detalle_ignoradas()}")
    return [(etiqueta_subgrupo(c[etapa].iloc[0]), df.loc[c.index]) for _, c in con.groupby(bloque, sort=False)]


def leer_fechas(df: pd.DataFrame, columna_fecha: str) -> pd.Series:
    """Dates of a column, same index as `df`. Excel dates are read as they come. In a CSV only the ISO form is
    accepted (2026-03-15, optionally with a time), because 03/04/2026 is the 3rd of April or the 4th of March
    depending on who typed it. A blank cell is NaT; text that is not a date stops the command."""
    exigir_columnas(df, columna_fecha)
    s = df[columna_fecha]
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    if pd.api.types.is_numeric_dtype(s):
        sys.exit(f"Error: la columna '{columna_fecha}' tiene números, no fechas. Escribe las fechas como "
                 "AAAA-MM-DD o usa celdas de fecha de Excel.")
    texto = s.astype("object").where(s.notna(), None)
    fechas = pd.to_datetime(texto.map(lambda v: v.strip() if isinstance(v, str) else v), format="ISO8601",
                            errors="coerce")
    malas = [(int(i) + 2, str(v)) for i, v, f in zip(s.index, texto, fechas) if pd.isna(f) and v is not None
             and str(v).strip() != ""]
    if malas:
        vistas = "; ".join(f"fila {f} = {_recortar(v)!r}" for f, v in malas[:5])
        sys.exit(f"Error: {len(malas)} valores de '{columna_fecha}' no son fechas AAAA-MM-DD ({vistas}"
                 f"{f'; y {len(malas) - 5} más' if len(malas) > 5 else ''}). Escribe las fechas como AAAA-MM-DD "
                 "o usa celdas de fecha de Excel.")
    return fechas


def meses_en_control(fechas, senal, requeridos: int = MESES_EN_CONTROL) -> dict:
    """Consecutive calendar months in control at the end of a series, see the definition above.
    `fechas` are the dates of the points in time order and `senal` is True where a point shows a signal."""
    mes = pd.DatetimeIndex(pd.to_datetime(list(fechas))).to_period("M")
    tabla = (pd.DataFrame({"mes": mes, "senal": np.asarray(senal, dtype=bool)})
             .groupby("mes").agg(puntos=("senal", "size"), senales=("senal", "sum")))
    consecutivos, esperado, corte = 0, tabla.index[-1], None
    for m in reversed(tabla.index):
        if m != esperado:
            corte = f"no hay datos en {esperado}"
            break
        if tabla.loc[m, "senales"] > 0:
            corte = f"el mes {m} tiene {int(tabla.loc[m, 'senales'])} punto(s) con señal"
            break
        consecutivos += 1
        esperado = m - 1
    return {"meses": [{"mes": str(m), "puntos": int(t.puntos), "puntos_con_senal": int(t.senales),
                       "en_control": bool(t.senales == 0)} for m, t in tabla.iterrows()],
            "meses_consecutivos_en_control": consecutivos,
            "meses_requeridos": requeridos,
            "alcanza_los_meses_requeridos": consecutivos >= requeridos,
            "se_detuvo_porque": corte or "se llegó al primer mes de la etapa"}


def veredicto_de_etapa(puntos: int, estable: bool) -> tuple[bool | None, str]:
    """(stable or None, text). None when the stage has too few points for a verdict."""
    if puntos < MIN_PUNTOS_VEREDICTO:
        return None, (f"Sin veredicto: la etapa tiene {puntos} puntos y se necesitan al menos "
                      f"{MIN_PUNTOS_VEREDICTO} (con menos, la regla 2 no puede dispararse y los límites no son "
                      "confiables). Las señales que se listan son solo observaciones.")
    provisional = (f" Provisional: con {puntos} puntos; se recomiendan {PUNTOS_RECOMENDADOS} a 25 o más."
                   if puntos < PUNTOS_RECOMENDADOS else "")
    if estable:
        return True, "En control (sin señales de causas especiales)." + provisional
    return False, "FUERA DE CONTROL: hay señales de causas especiales; investígalas." + provisional


def unir_paneles(infos: list[dict]) -> tuple[list[dict], list[float]]:
    """Panels of every stage joined into one per chart, and the x position of each change line (half way
    between the last point of a stage and the first of the next one in the main chart)."""
    unidos = []
    for k in range(len(infos[0]["paneles"])):
        trozos = [i["paneles"][k] for i in infos]
        junto = {"titulo": trozos[0]["titulo"], "x": [], "valores": [], "lc": [], "lcs": [],
                 "lci": None if trozos[0]["lci"] is None else [], "fuera": [], "corridas": []}
        for t in trozos:
            n = len(t["x"])
            base = len(junto["x"])
            for clave in ("x", "valores"):
                junto[clave] += [float(v) for v in t[clave]]
            for clave in ("lc", "lcs", "lci"):
                if junto[clave] is not None:
                    junto[clave] += [float(v) for v in np.broadcast_to(np.asarray(t[clave], dtype=float), n)]
            junto["fuera"] += [base + i for i in t["fuera"]]
            junto["corridas"] += [base + i for i in t["corridas"]]
        unidos.append(junto)
    x = [list(i["paneles"][0]["x"]) for i in infos]
    return unidos, [(a[-1] + b[0]) / 2 for a, b in zip(x[:-1], x[1:])]


def guardar_cartas(paneles: list[dict], ruta: str, xlabel: str | None = None, enteros: bool = False,
                   cortes=(), etapas=()) -> None:
    """One figure with a panel per chart, drawn by dibujar_carta."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    varios = len(paneles) > 1
    fig, ejes = plt.subplots(len(paneles), 1, figsize=(10, 6 if varios else 4), sharex=varios, squeeze=False)
    for ax, p in zip(ejes[:, 0], paneles):
        if enteros:
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        dibujar_carta(ax, p["x"], p["valores"], p["lc"], p["lcs"], p["lci"], p["titulo"], fuera=p["fuera"],
                      corridas=p["corridas"], cortes=cortes, etapas=etapas)
    if xlabel:
        ejes[-1, 0].set_xlabel(xlabel)
    fig.tight_layout(); fig.savefig(ruta, dpi=120)
    plt.close(fig)


def _en_etapa(nombre, mensaje) -> str:
    """The message of an error raised while computing one stage, saying which stage it was."""
    texto = str(mensaje)
    texto = texto[len("Error: "):] if texto.startswith("Error: ") else texto
    return f"Error: en la etapa '{nombre}': {texto}"


def exigir_subgrupos_en_una_etapa(df: pd.DataFrame, subgrupo: str, etapa: str) -> None:
    """A subgroup cannot straddle two stages: each stage would use half of it."""
    if subgrupo not in df.columns or etapa not in df.columns:
        return  # the commands report the missing column with the list of columns
    mezcla = df.dropna(subset=[subgrupo, etapa]).groupby(subgrupo)[etapa].nunique()
    if (mezcla > 1).any():
        sys.exit(f"Error: el subgrupo '{etiqueta_subgrupo(mezcla.index[mezcla > 1][0])}' tiene filas de más de una "
                 f"etapa en '{etapa}'. Un subgrupo debe quedar entero dentro de una etapa.")


def carta_por_etapas(a, calcular, tipo: str, xlabel: str | None = None, enteros: bool = False,
                     validar=None) -> dict:
    """Runs a chart once per stage (`--etapa`) and builds the summary, the months in control (`--fecha`) and
    the chart with one change line per stage. `calcular(df, desde, fechas)` computes one stage and returns
    (result, info) as the calculo_* functions do. Without --etapa the whole file is one stage."""
    df = leer(a.archivo)
    fechas = leer_fechas(df, a.fecha) if getattr(a, "fecha", None) else None
    etapas = etapas_de(df, a.etapa) if getattr(a, "etapa", None) else [("todo el archivo", df)]
    if validar:
        validar(df)
    resultados, desde = [], 1
    for nombre, sub in etapas:
        try:
            res, info = calcular(sub, desde, fechas)
        except SystemExit as error:
            sys.exit(_en_etapa(nombre, error.code))
        if fechas is not None:
            sin = [f for f, d in zip(info["filas"], info["fechas"]) if pd.isna(d)]
            if sin:
                sys.exit(f"Error: en la etapa '{nombre}': faltan fechas en '{a.fecha}' en las filas {sin[:5]}"
                         f"{' y más' if len(sin) > 5 else ''}. Sin fecha no se puede asignar el punto a un mes.")
        info["nombre"] = nombre
        resultados.append((res, info))
        desde += len(info["etiquetas"])
    infos = [i for _, i in resultados]
    avisos = []
    if len(etapas) == 1 and getattr(a, "etapa", None):
        avisos.append(f"La columna '{a.etapa}' tiene una sola etapa: es el mismo cálculo que sin --etapa.")
    if fechas is not None:
        todas = [(f, fila) for i in infos for f, fila in zip(i["fechas"], i["filas"])]
        for (f0, r0), (f1, r1) in zip(todas[:-1], todas[1:]):
            if f1 < f0:
                sys.exit(f"Error: las fechas de '{a.fecha}' no van en orden: la fila {r1} ({f1.date().isoformat()}) "
                         f"es anterior a la fila {r0} ({f0.date().isoformat()}). Las cartas toman el orden del "
                         "archivo como el orden del tiempo: ordena el archivo por fecha.")
    entradas = []
    for res, info in resultados:
        n = len(info["etiquetas"])
        ok, texto = veredicto_de_etapa(n, not info["senal"].any())
        if fechas is not None:
            periodo = {"desde": etiqueta_subgrupo(min(info["fechas"])), "hasta": etiqueta_subgrupo(max(info["fechas"]))}
        else:
            periodo = {"desde": info["etiquetas"][0], "hasta": info["etiquetas"][-1]}
        cuerpo = {k: v for k, v in res.items() if k != "conclusion"}
        entradas.append({"etapa": info["nombre"], "puntos": n, "periodo": periodo, **cuerpo,
                         "estable": ok, "veredicto": texto})
    ultima, info = entradas[-1], infos[-1]
    out = {"tipo": tipo}
    if getattr(a, "etapa", None):
        out["columna_etapa"] = a.etapa
    out["etapas"] = entradas
    conclusion = f"Última etapa '{ultima['etapa']}': {ultima['veredicto']}"
    if fechas is not None:
        meses = meses_en_control(info["fechas"], info["senal"])
        meses["nota"] = (f"Los meses van de {ultima['periodo']['desde']} a {ultima['periodo']['hasta']} (última "
                         f"etapa). Un mes cuenta si tiene al menos 1 punto y ninguno con señal. El primer y el "
                         f"último mes pueden estar incompletos: confirma que el periodo cubre "
                         f"{MESES_EN_CONTROL} meses completos.")
        if ultima["estable"] is None:
            for m in meses["meses"]:
                del m["en_control"]
            meses.update({"meses_consecutivos_en_control": None, "alcanza_los_meses_requeridos": False,
                          "motivo": "la última etapa no tiene veredicto por tener pocos puntos"})
            del meses["se_detuvo_porque"]
            conclusion += f" No se pueden contar meses en control."
        else:
            conclusion += (f" Meses consecutivos en control: {meses['meses_consecutivos_en_control']} de "
                           f"{MESES_EN_CONTROL}"
                           + (" (llega)." if meses["alcanza_los_meses_requeridos"] else " (no llega)."))
            if meses["alcanza_los_meses_requeridos"] and ultima["puntos"] < PUNTOS_RECOMENDADOS:
                conclusion += f" Provisional: la última etapa tiene menos de {PUNTOS_RECOMENDADOS} puntos."
        out["meses_en_control_ultima_etapa"] = meses
    if avisos:
        out["avisos"] = avisos
    out["conclusion"] = conclusion
    if a.grafica:
        paneles, cortes = unir_paneles(infos)
        guardar_cartas(paneles, a.grafica, xlabel, enteros, cortes,
                       [i["nombre"] for i in infos] if getattr(a, "etapa", None) else ())
        out["grafica"] = a.grafica
    return out


def calculo_imr(df: pd.DataFrame, a, desde: int = 1, fechas=None) -> tuple[dict, dict]:
    """I-MR chart of the rows of `df`. Points are numbered from `desde` (a stage goes on counting where the
    one before ended). Returns the result and the data that the stage summary and the chart need."""
    serie = columna(df, a.col)
    x = serie.values
    exigir_variacion([x], f"en '{a.col}'")
    mr = np.abs(np.diff(x))
    lc, mrb = x.mean(), mr.mean()
    lcs, lci = lc + 2.66 * mrb, lc - 2.66 * mrb
    mr_lcs = 3.267 * mrb
    fuera_pos = [i for i, v in enumerate(x) if v > lcs or v < lci]
    fuera = [{"punto": desde + i, "valor": r(x[i])} for i in fuera_pos]
    # Regla 2: 9 puntos seguidos del mismo lado de la línea central
    corridas_pos = corridas_mismo_lado(x, lc)
    corridas = [desde + i for i in corridas_pos]
    mr_pos = [i for i, v in enumerate(mr) if v > mr_lcs]  # moving range i belongs to point i + 1
    mr_fuera = [desde + i + 1 for i in mr_pos]
    estable = not fuera and not corridas and not mr_fuera
    res = {"n": int(len(x)),
           "carta_I": {"LC": r(lc), "LCS": r(lcs), "LCI": r(lci)},
           "carta_MR": {"MR_promedio": r(mrb), "LCS": r(mr_lcs)},
           "regla1_puntos_fuera_de_limites": fuera or "ninguno",
           "regla2_9_seguidos_mismo_lado_termina_en_punto": corridas or "ninguno",
           "MR_fuera_de_limite_en_punto": mr_fuera or "ninguno",
           "conclusion": "Proceso estable (sin señales de causas especiales)" if estable
           else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad"}
    # The text output counts points from `desde` and each moving range by its second point.
    n = np.arange(desde, desde + len(x))
    senal = np.zeros(len(x), dtype=bool)
    senal[fuera_pos + corridas_pos + [i + 1 for i in mr_pos]] = True
    info = {"paneles": [
        {"titulo": f"Carta I: {a.col}", "x": n, "valores": x, "lc": lc, "lcs": lcs, "lci": lci,
         "fuera": fuera_pos, "corridas": corridas_pos},
        {"titulo": "Carta MR", "x": n[1:], "valores": mr, "lc": mrb, "lcs": mr_lcs, "lci": None,
         "fuera": mr_pos, "corridas": []}],
        "etiquetas": [int(v) for v in n], "senal": senal, "filas": [int(i) + 2 for i in serie.index],
        "fechas": None if fechas is None else list(fechas.loc[serie.index])}
    return res, info


def cmd_carta_imr(a):
    exigir_sin_grupo_con_etapa(a)
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_carta_imr, "carta-imr", _fila_carta("carta_I", "n"), a.col)
    if getattr(a, "etapa", None) or getattr(a, "fecha", None):
        return carta_por_etapas(a, lambda df, desde, fechas: calculo_imr(df, a, desde, fechas), "I-MR por etapas")
    res, info = calculo_imr(leer(a.archivo), a)
    if a.grafica:
        guardar_cartas(info["paneles"], a.grafica)
        res["grafica"] = a.grafica
    return res


# ------------------------------------------------- cartas Xbar-R y Xbar-S
# Control chart constants are computed from their definitions instead of being copied from a
# table, so they keep full precision for any subgroup size. The tests check them against the
# NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.3.2 and 6.3.2.1 (n = 2 to 10),
# the usual rounded table (Montgomery, Introduction to Statistical Quality Control, chapter 6
# and appendix) and closed forms for n = 2 and 3.
#   d2(n) = E[R]/sigma = integral over x of 1 - Phi(x)^n - (1 - Phi(x))^n        (Tippett, 1925)
#   d3(n) = sd(R)/sigma, from E[R^2] = integral over w > 0 of 2 w P(R > w) dw, with
#           P(R <= w) = n * integral over x of phi(x) (Phi(x + w) - Phi(x))^(n - 1)
#           (David and Nagaraja, Order Statistics, 3rd ed., section 2.3)
#   c4(n) = sqrt(2 / (n - 1)) Gamma(n / 2) / Gamma((n - 1) / 2) = E[s]/sigma
#   A2 = 3 / (d2 sqrt(n)), D3 = max(0, 1 - 3 d3 / d2), D4 = 1 + 3 d3 / d2
#   A3 = 3 / (c4 sqrt(n)), B3 = max(0, 1 - 3 sqrt(1 - c4^2) / c4), B4 = 1 + 3 sqrt(1 - c4^2) / c4
@lru_cache(maxsize=None)
def constantes_s(n: int) -> dict:
    """Only the S chart constants (c4, A3, B3, B4). They are closed forms, so Xbar-S stays fast
    with many distinct subgroup sizes; it never needs d2 or d3."""
    if n < 2:
        raise ValueError("n must be at least 2")
    c4 = math.sqrt(2 / (n - 1)) * math.exp(math.lgamma(n / 2) - math.lgamma((n - 1) / 2))
    k_s = 3 * math.sqrt(1 - c4 * c4) / c4
    return {"c4": c4, "A3": 3 / (c4 * math.sqrt(n)), "B3": max(0.0, 1 - k_s), "B4": 1 + k_s}


@lru_cache(maxsize=None)
def constantes_carta(n: int) -> dict:
    if n < 2:
        raise ValueError("n must be at least 2")
    d2 = integrate.quad(lambda x: 1 - special.ndtr(x) ** n - special.ndtr(-x) ** n,
                        -math.inf, math.inf, epsabs=1e-12, epsrel=1e-12)[0]
    # d3 by the trapezoid rule on a fine grid. The integrands are smooth and vanish beyond
    # |x| = 8 (Phi(-8) is about 6e-16). The only sizable error is the Euler-Maclaurin end term
    # at w = 0, where g(w) = 2 w P(R > w) has slope 2, so h^2 / 6 is added back. The result
    # agrees with a grid of h = 0.004 to 1e-10, and gives d3(2) = sqrt(2 - 4 / pi) exactly.
    h = 0.01
    x = np.arange(-8.0, 8.0 + h / 2, h)
    w = np.arange(0.0, 16.0 + h / 2, h)
    phi = np.exp(-x * x / 2) / math.sqrt(2 * math.pi)
    cdf_x = special.ndtr(x)
    p_r_menor = n * h * ((special.ndtr(x[None, :] + w[:, None]) - cdf_x[None, :]) ** (n - 1) @ phi)
    e_r2 = h * float(np.sum(2 * w * (1 - p_r_menor))) + h * h / 6
    d3 = math.sqrt(e_r2 - d2 * d2)
    return {"n": n, "d2": d2, "d3": d3,
            "A2": 3 / (d2 * math.sqrt(n)), "D3": max(0.0, 1 - 3 * d3 / d2), "D4": 1 + 3 * d3 / d2,
            **constantes_s(n)}


def limites_xbar_r(media_global: float, r_prom: float, n: int) -> dict:
    """Xbar-R limits for subgroups of equal size n: mean +- A2 Rbar, D3 Rbar and D4 Rbar, sigma = Rbar / d2
    (Montgomery, Introduction to Statistical Quality Control, chapter 6; NIST e-Handbook 6.3.2.1)."""
    k = constantes_carta(n)
    return {"Xbar": {"LC": media_global, "LCS": media_global + k["A2"] * r_prom, "LCI": media_global - k["A2"] * r_prom},
            "R": {"LC": r_prom, "LCS": k["D4"] * r_prom, "LCI": k["D3"] * r_prom},
            "sigma": r_prom / k["d2"]}


def limites_xbar_s(media_global: float, sigma: float, n: int) -> dict:
    """Xbar-S limits for subgroups of size n, given the within subgroup sigma.

    Minitab, Xbar-S chart, methods and formulas: Xbar limits mean +- 3 sigma / sqrt(n),
    S chart center c4 sigma and limits c4 sigma +- 3 sigma sqrt(1 - c4^2), lower one cut at 0.
    With equal sizes and sigma = Sbar / c4 these are Montgomery's mean +- A3 Sbar, B3 Sbar
    and B4 Sbar (chapter 6; NIST e-Handbook 6.3.2).
    """
    c4 = constantes_s(n)["c4"]
    return {"Xbar": {"LC": media_global, "LCS": media_global + 3 * sigma / math.sqrt(n),
                     "LCI": media_global - 3 * sigma / math.sqrt(n)},
            "S": {"LC": c4 * sigma, "LCS": c4 * sigma + 3 * sigma * math.sqrt(1 - c4 * c4),
                  "LCI": max(0.0, c4 * sigma - 3 * sigma * math.sqrt(1 - c4 * c4))}}


def sigma_sbar(desv: np.ndarray, tamanos: np.ndarray) -> float:
    """Within subgroup sigma with Minitab's unbiased Sbar method (Xbar-S, methods and formulas):
    sigma = sum(h_i s_i / c4(n_i)) / sum(h_i), with h_i = c4(n_i)^2 / (1 - c4(n_i)^2).
    With equal sizes it reduces to Sbar / c4."""
    c4 = np.array([constantes_s(int(n))["c4"] for n in tamanos])
    h = c4 ** 2 / (1 - c4 ** 2)
    return float(np.sum(h * desv / c4) / np.sum(h))


def etiqueta_subgrupo(g):
    """Subgroup label as a plain value for the output: dates as text, whole numbers as int."""
    if isinstance(g, pd.Timestamp):
        return g.date().isoformat() if g == g.normalize() else g.isoformat(sep=" ")
    if hasattr(g, "item"):
        g = g.item()
    if isinstance(g, float) and g.is_integer():
        return int(g)
    return g if isinstance(g, (int, float, str)) else str(g)


def subgrupos_de(df: pd.DataFrame, col: str, subgrupo: str) -> list[tuple[object, np.ndarray]]:
    """Subgroups and their values, see subgrupos_con_filas."""
    return subgrupos_con_filas(df, col, subgrupo)[0]


def subgrupos_con_filas(df: pd.DataFrame, col: str, subgrupo: str) -> tuple[list[tuple[object, np.ndarray]], list[int]]:
    """Subgroups and the file row of the last value of each one, as consecutive runs of the same label, in file order, which is taken as time order.

    A label that comes back after a different one is an error, not a merge: joining rows taken at
    different times would put the variation between them into the within subgroup sigma and widen
    the limits (for example lot numbers that restart every day)."""
    for c in (col, subgrupo):
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    registrar_vacias(df, [subgrupo])
    datos = pd.DataFrame({"g": df[subgrupo], "y": numerico(df[col], avisar=False)})
    faltantes = int(datos.isna().any(axis=1).sum())
    if faltantes:
        print(f"Aviso: {faltantes} filas sin subgrupo o con un valor vacío o no numérico en '{col}' se ignoraron.",
              file=sys.stderr)
    # File row of each value: the header is row 1, so data row i (0 based) is row i + 2.
    datos["fila"] = datos.index + 2  # the index is the file row, so a stage cut out of a file keeps its rows
    # Runs are found on the rows that have a label, before dropping missing values, so a label
    # whose values are all missing still splits the label around it (A, A, B empty, A, A is an
    # error, not one A subgroup). A missing value inside one run keeps the run whole.
    datos = datos[datos["g"].notna()]
    datos = datos.assign(bloque=(datos["g"] != datos["g"].shift()).cumsum()).dropna(subset=["y"])
    bloques = datos.groupby("bloque", sort=False).agg(g=("g", "first"), desde=("fila", "min"), hasta=("fila", "max"))
    repetidas = bloques[bloques["g"].duplicated(keep=False)]
    if not repetidas.empty:
        detalle = []
        # At most 3 labels and 3 row ranges per label, so the message stays short with many repeats.
        for g, b in list(repetidas.groupby("g", sort=False))[:3]:
            tramos = [f"{d}" if d == h else f"{d} a {h}" for d, h in zip(b["desde"], b["hasta"])]
            texto = (", ".join(tramos[:3]) + f" y {len(tramos) - 3} tramos más" if len(tramos) > 3
                     else " y ".join(tramos))
            detalle.append(f"'{etiqueta_subgrupo(g)}' (filas {texto})")
        otras = repetidas["g"].nunique() - len(detalle)
        sys.exit("Error: cada subgrupo debe ser un bloque de filas seguidas con la misma etiqueta, en orden de "
                 f"tiempo, y estas etiquetas reaparecen después de otras: {', '.join(detalle)}"
                 + (f" y {otras} más" if otras > 0 else "") + ". "
                 "Juntarlas mezclaría datos de momentos distintos en un solo subgrupo. Si la numeración reinicia "
                 "(por día, turno o lote), haz cada etiqueta única, por ejemplo agregando la fecha: '2026-01-09 L01'.")
    grupos = [(etiqueta_subgrupo(g), v.to_numpy(dtype=float)) for g, v in datos.groupby("g", sort=False)["y"]]
    return grupos, [int(f) for f in datos.groupby("g", sort=False)["fila"].max()]


def corridas_mismo_lado(valores, lc: float, largo: int = 9) -> list[int]:
    """Positions (0 based) where a run of `largo` points on one side of the center line is reached.
    Rule 2 of Western Electric with 9 points, as Minitab test 2 and the carta-imr command."""
    fin, lado, cuenta = [], 0, 0
    for i, v in enumerate(valores):
        s = 1 if v > lc else -1 if v < lc else 0
        cuenta = cuenta + 1 if s == lado and s != 0 else 1
        lado = s
        if cuenta == largo:
            fin.append(i)
    return fin


def calculo_xbar(df: pd.DataFrame, a, tipo: str, desde: int = 1, fechas=None) -> tuple[dict, dict]:
    """Xbar-R (tipo "R") or Xbar-S (tipo "S") chart with rules 1 and 2, as carta-imr, of the rows of `df`.
    Subgroups are numbered from `desde` on the chart. Returns the result and the data that the stage
    summary and the chart need. The date of a subgroup is the one of its last row."""
    grupos, filas = subgrupos_con_filas(df, a.col, a.subgrupo)
    if len(grupos) < 2:
        sys.exit("Error: se necesitan al menos 2 subgrupos para calcular límites de control."
                 + detalle_ignoradas())
    etiquetas = [g for g, _ in grupos]
    tamanos = np.array([len(v) for _, v in grupos])
    chicos = [str(g) for g, v in grupos if len(v) < 2]
    if chicos:
        sys.exit(f"Error: cada subgrupo necesita al menos 2 datos. Subgrupos con 1 dato: {chicos}. "
                 "Si los datos son individuales, usa carta-imr." + detalle_ignoradas())
    medias = np.array([v.mean() for _, v in grupos])
    media_global = float(np.concatenate([v for _, v in grupos]).mean())
    avisos = []
    if tipo == "R":
        if len(set(tamanos)) > 1:
            sys.exit(f"Error: la carta Xbar-R necesita subgrupos del mismo tamaño y aquí van de {tamanos.min()} "
                     f"a {tamanos.max()}. Usa carta-xbar-s, que acepta tamaños distintos." + detalle_ignoradas())
        n = int(tamanos[0])
        disp = np.array([v.max() - v.min() for _, v in grupos])
        prom = float(disp.mean())
        if prom == 0:
            sys.exit("Error: todos los rangos son cero, no se pueden calcular límites. "
                     "Revisa la resolución del instrumento de medición.")
        lim = limites_xbar_r(media_global, prom, n)
        sigma = lim["sigma"]
        por_n = {n: lim}
        metodo = f"R promedio / d2 (d2 = {r(constantes_carta(n)['d2'], 4)})"
        if n >= 10:
            avisos.append(f"Los subgrupos son de {n} datos. Con subgrupos de 10 o más la guía recomienda carta-xbar-s.")
    else:
        disp = np.array([v.std(ddof=1) for _, v in grupos])
        prom = float(disp.mean())
        if prom == 0:
            sys.exit("Error: todas las desviaciones estándar son cero, no se pueden calcular límites. "
                     "Revisa la resolución del instrumento de medición.")
        sigma = sigma_sbar(disp, tamanos)
        por_n = {int(n): limites_xbar_s(media_global, sigma, int(n)) for n in sorted(set(tamanos))}
        metodo = "S promedio insesgada (Sbar / c4, ponderada por tamaño de subgrupo)"
    if len(grupos) < 20:
        avisos.append(f"Solo hay {len(grupos)} subgrupos; se recomiendan 20 a 25 o más para fijar límites confiables.")

    def de(i, carta, lim_):
        return por_n[int(tamanos[i])][carta][lim_]

    xbar_pos = [i for i, m in enumerate(medias) if m > de(i, "Xbar", "LCS") or m < de(i, "Xbar", "LCI")]
    xbar_fuera = [{"subgrupo": etiquetas[i], "media": r(medias[i], 6)} for i in xbar_pos]
    corridas_pos = corridas_mismo_lado(medias, media_global)
    corridas = [etiquetas[i] for i in corridas_pos]
    disp_pos = [i for i, d in enumerate(disp) if d > de(i, tipo, "LCS") or d < de(i, tipo, "LCI")]
    disp_fuera = [{"subgrupo": etiquetas[i], "rango" if tipo == "R" else "desv_est": r(disp[i], 6)} for i in disp_pos]
    nombre_disp = "R" if tipo == "R" else "S"
    if len(por_n) == 1:
        lim = next(iter(por_n.values()))
        carta_m = {k: r(v, 6) for k, v in lim["Xbar"].items()}
        carta_d = {k: r(v, 6) for k, v in lim[tipo].items()}
        tamano = int(tamanos[0])
        if tipo == "R":
            k = constantes_carta(tamano)
            constantes = {c: r(k[c], 4) for c in ("d2", "d3", "A2", "D3", "D4")}
        else:
            constantes = {c: r(v, 4) for c, v in constantes_s(tamano).items()}
    else:
        carta_m = {"LC": r(media_global, 6), "limites_por_tamano": [
            {"n": n, "LCS": r(l["Xbar"]["LCS"], 6), "LCI": r(l["Xbar"]["LCI"], 6)} for n, l in por_n.items()]}
        carta_d = {"limites_por_tamano": [
            {"n": n, "LC": r(l[tipo]["LC"], 6), "LCS": r(l[tipo]["LCS"], 6), "LCI": r(l[tipo]["LCI"], 6)}
            for n, l in por_n.items()]}
        tamano = f"variable ({tamanos.min()} a {tamanos.max()})"
        constantes = None
    estable = not xbar_fuera and not corridas and not disp_fuera
    conclusion = ("Proceso estable (sin señales de causas especiales)" if estable
                  else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad")
    if disp_fuera:
        conclusion += (f". La carta {nombre_disp} tiene señales: atiéndelas primero, porque los límites "
                       "de la carta Xbar dependen de ella")
    res = {"tipo": f"Xbar-{nombre_disp}", "subgrupos": len(grupos), "tamano_subgrupo": tamano,
           "n_total": int(tamanos.sum()),
           "carta_Xbar": carta_m, f"carta_{nombre_disp}": carta_d,
           "sigma_dentro": r(sigma, 6), "metodo_sigma_dentro": metodo}
    if constantes:
        res["constantes"] = constantes
    res.update({"regla1_Xbar_fuera_de_limites": xbar_fuera or "ninguno",
                "regla2_9_seguidos_mismo_lado_termina_en_subgrupo": corridas or "ninguno",
                f"regla1_{nombre_disp}_fuera_de_limites": disp_fuera or "ninguno"})
    if avisos:
        res["avisos"] = avisos
    res["conclusion"] = conclusion
    i = np.arange(desde, desde + len(grupos))
    paneles = []
    for valores, carta, titulo, fuera_pos, corridas_en in (
            (medias, "Xbar", f"Carta Xbar: {a.col}", xbar_pos, corridas_pos),
            (disp, tipo, f"Carta {nombre_disp}", disp_pos, [])):
        por_punto = {lim_: [de(j, carta, lim_) for j in range(len(i))] for lim_ in ("LC", "LCS", "LCI")}
        paneles.append({"titulo": titulo, "x": i, "valores": valores, "lc": por_punto["LC"],
                        "lcs": por_punto["LCS"], "lci": por_punto["LCI"], "fuera": fuera_pos,
                        "corridas": corridas_en})
    senal = np.zeros(len(grupos), dtype=bool)
    senal[xbar_pos + corridas_pos + disp_pos] = True
    fechas_g = None
    if fechas is not None:
        fechas_g = [fechas.loc[f - 2] for f in filas]  # file row f is the index f - 2
    return res, {"paneles": paneles, "etiquetas": etiquetas, "senal": senal, "filas": filas, "fechas": fechas_g}


def carta_xbar(a, tipo: str) -> dict:
    """Xbar-R (tipo "R") or Xbar-S (tipo "S") chart with rules 1 and 2, as carta-imr."""
    if getattr(a, "etapa", None) or getattr(a, "fecha", None):
        validar = ((lambda df: exigir_subgrupos_en_una_etapa(df, a.subgrupo, a.etapa))
                   if getattr(a, "etapa", None) else None)
        return carta_por_etapas(a, lambda df, desde, fechas: calculo_xbar(df, a, tipo, desde, fechas),
                                f"Xbar-{tipo} por etapas", xlabel=f"Subgrupo ({a.subgrupo}, en orden del archivo)",
                                validar=validar)
    res, info = calculo_xbar(leer(a.archivo), a, tipo)
    if a.grafica:
        guardar_cartas(info["paneles"], a.grafica, f"Subgrupo ({a.subgrupo}, en orden del archivo)")
        res["grafica"] = a.grafica
    return res


def cmd_carta_xbar_r(a):
    exigir_sin_grupo_con_etapa(a)
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_carta_xbar_r, "carta-xbar-r", _fila_carta("carta_Xbar", "subgrupos"), a.col)
    return carta_xbar(a, "R")


def cmd_carta_xbar_s(a):
    exigir_sin_grupo_con_etapa(a)
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_carta_xbar_s, "carta-xbar-s", _fila_carta("carta_Xbar", "subgrupos"), a.col)
    return carta_xbar(a, "S")


def _sin_mediciones_gage(con_ids: pd.DataFrame, validas: pd.DataFrame, a) -> None:
    """Exits naming each part and operator combination that has no valid measurement, with the file rows
    (row 1 is the header) and values of the ignored cells, or saying that the file has no rows for it."""
    partes, operadores = sorted(validas[a.parte].unique(), key=str), sorted(validas[a.operador].unique(), key=str)
    con_datos = set(zip(validas[a.parte], validas[a.operador]))
    faltan = [(pa, op) for pa in partes for op in operadores if (pa, op) not in con_datos]
    detalles = []
    for pa, op in faltan[:3]:
        filas = con_ids[(con_ids[a.parte] == pa) & (con_ids[a.operador] == op)]
        if len(filas):
            celdas = "; ".join(f"fila {int(i) + 2} = {('vacío' if pd.isna(v) else repr(_recortar(str(v))))}"
                               for i, v in filas[a.medicion].head(5).items())
            detalles.append(f"parte '{pa}' con operador '{op}' (todas sus mediciones se ignoraron: {celdas})")
        else:
            detalles.append(f"parte '{pa}' con operador '{op}' (no hay filas en el archivo)")
    mas = f" y {len(faltan) - 3} combinaciones más" if len(faltan) > 3 else ""
    sys.exit("Error: el estudio no está balanceado: no hay ninguna medición válida de " + "; ".join(detalles) + mas
             + ". Corrige o completa esas mediciones (un estudio cruzado necesita cada parte con cada operador, "
             "mínimo 2 repeticiones).")


# ------------------------------------------ Gage bias, linearity and stability
# AIAG, Measurement Systems Analysis (MSA) reference manual, 4th ed., chapter III, section B:
# * Bias: one sample t test of the measurements of a reference part against its reference value.
# * Linearity: least squares line of the individual biases against the reference value. There is no linearity
#   problem or bias only if the line "bias = 0" stays inside the confidence band of the fitted line.
# * Stability: control chart of a master part measured over time.
EV_MAXIMA_PCT = 30  # repeatability above this share of the base: fix it before judging the bias
SIN_EVALUAR_REPETIBILIDAD = ". OJO: no se evaluó la repetibilidad, así que esto no dice que la medición sirva"


def _base_gage(a) -> tuple[float, str] | None:
    """The spread that bias and repeatability are compared with: 6 sigma of the process, or the tolerance."""
    for valor, opcion, nombre in ((a.variacion_proceso, "--variacion-proceso", "variación del proceso"),
                                  (a.tolerancia, "--tolerancia", "tolerancia")):
        if valor is not None:
            if not (math.isfinite(valor) and valor > 0):
                sys.exit(f"Error: {opcion} debe ser un número mayor que 0.")
            return valor, nombre
    return None


def cmd_gage_sesgo(a):
    if not math.isfinite(a.referencia):
        sys.exit("Error: --referencia debe ser un número.")
    base = _base_gage(a)
    x = columna(leer(a.archivo), a.col).to_numpy(dtype=float)
    exigir_variacion([x], f"en '{a.col}'")
    n, media, s = len(x), float(x.mean()), float(x.std(ddof=1))
    sesgo = media - a.referencia
    ee = s / math.sqrt(n)
    margen = float(stats.t.ppf(1 - ALFA / 2, n - 1)) * ee
    valor_p = float(2 * stats.t.sf(abs(sesgo / ee), n - 1))
    avisos = []
    if n < 10:
        avisos.append(f"Solo hay {n} mediciones; el manual de AIAG pide al menos 10.")
    res = {"tipo": "estudio de sesgo", "n": n, "referencia": a.referencia, "media": r_sig(media, 8),
           "sesgo": r_sig(sesgo), "repetibilidad_desv_est": r_sig(s), "t": r(sesgo / ee), "gl": n - 1,
           "p": r_p(valor_p), "ic95_sesgo": [r_sig(sesgo - margen), r_sig(sesgo + margen)],
           "normalidad": prueba_normalidad(x)["conclusion"] if n >= 3 else None}
    if base:
        valor, nombre = base
        res["base"] = {"tipo": nombre, "valor": valor, "sesgo_pct": r(100 * abs(sesgo) / valor, 1),
                       "repetibilidad_6s_pct": r(600 * s / valor, 1)}
        if 600 * s / valor > EV_MAXIMA_PCT:
            avisos.append(f"La repetibilidad (6s) es más de {EV_MAXIMA_PCT} % de la {nombre}: arréglala antes de "
                          "juzgar el sesgo, porque con tanta variación casi cualquier sesgo pasa la prueba.")
    if valor_p < ALFA:
        res["conclusion"] = (f"Hay sesgo significativo: el instrumento mide en promedio {r_sig(abs(sesgo), 4)} "
                             f"{'de más' if sesgo > 0 else 'de menos'}. Calibra o ajusta y repite el estudio")
    elif base and 600 * s / base[0] > EV_MAXIMA_PCT:
        res["conclusion"] = ("No se puede concluir sobre el sesgo: la repetibilidad es mala y esconde casi "
                             "cualquier sesgo. Arregla la medición y repite el estudio")
    else:
        res["conclusion"] = ("Sin evidencia de sesgo. No prueba que sea 0: mira el intervalo y decide si un sesgo "
                             "de ese tamaño importa para el proceso")
    if not base:
        avisos.append("No se evaluó si la repetibilidad es aceptable: da --tolerancia o --variacion-proceso.")
        if valor_p >= ALFA:
            res["conclusion"] += SIN_EVALUAR_REPETIBILIDAD
    if avisos:
        res["avisos"] = avisos
    return res


def cmd_gage_linealidad(a):
    if a.col == a.referencia:
        sys.exit("Error: --col y --referencia deben ser dos columnas distintas.")
    base = _base_gage(a)
    df = leer(a.archivo)
    exigir_columnas(df, a.col, a.referencia)
    df = df[[a.col, a.referencia]].apply(numerico).dropna()
    y, ref = df[a.col].to_numpy(dtype=float), df[a.referencia].to_numpy(dtype=float)
    niveles = np.unique(ref)
    n = len(y)
    if len(niveles) < 2 or n < 3:
        sys.exit(f"Error: se necesitan al menos 2 valores de referencia distintos y 3 mediciones, y hay "
                 f"{len(niveles)} y {n}.{detalle_ignoradas()}")
    exigir_variacion([y[ref == v] for v in niveles], "entre las repeticiones de cada referencia")
    sesgos = y - ref
    centro = float(ref.mean())
    xc = ref - centro
    sxx = float(xc @ xc)
    pendiente = float(xc @ (sesgos - sesgos.mean()) / sxx)
    intercepto = float(sesgos.mean() - pendiente * centro)
    residuos = sesgos - sesgos.mean() - pendiente * xc
    gl = n - 2
    s = math.sqrt(float(residuos @ residuos) / gl)
    total = float(np.sum((sesgos - sesgos.mean()) ** 2))
    r2 = 1 - float(residuos @ residuos) / total if total > 0 else 0.0
    ee_m = s / math.sqrt(sxx)
    ee_b = s * math.sqrt(1 / n + centro ** 2 / sxx)
    p_m = float(2 * stats.t.sf(abs(pendiente / ee_m), gl))
    p_b = float(2 * stats.t.sf(abs(intercepto / ee_b), gl))
    # The band of the fitted line, over the range of references
    malla = np.unique(np.concatenate([niveles, np.linspace(niveles[0], niveles[-1], 501)]))
    ajuste = sesgos.mean() + pendiente * (malla - centro)
    ancho = float(stats.t.ppf(1 - ALFA / 2, gl)) * s * np.sqrt(1 / n + (malla - centro) ** 2 / sxx)
    cero_dentro = bool(np.all(np.abs(ajuste) <= ancho))

    por_referencia, con_sesgo, fijas = [], [], []
    for v in niveles:
        grupo = sesgos[ref == v]
        valor_p = None
        if len(grupo) >= 2 and sin_variacion(grupo, y[ref == v]) and abs(grupo.mean()) > 4 * np.spacing(abs(v)):
            con_sesgo.append(r_sig(float(v)))
            fijas.append(r_sig(float(v)))
        if len(grupo) >= 2 and not sin_variacion(grupo, y[ref == v]):
            valor_p = float(stats.ttest_1samp(grupo, 0.0).pvalue)
            if valor_p < ALFA:
                con_sesgo.append(r_sig(float(v)))
        por_referencia.append({"referencia": r_sig(float(v), 8), "n": int(len(grupo)),
                               "sesgo_medio": r_sig(float(grupo.mean())), "p": r_p(valor_p)})

    avisos = []
    if len(niveles) < 5:
        avisos.append(f"Hay {len(niveles)} valores de referencia; el manual de AIAG pide al menos 5 que cubran el "
                      "rango de operación.")
    if min(int((ref == v).sum()) for v in niveles) < 10:
        avisos.append("Alguna referencia tiene menos de 10 mediciones; el manual de AIAG pide al menos 10.")
    if fijas:
        avisos.append(f"Las referencias {fijas} dan siempre la misma lectura, distinta de su valor: revisa la "
                      "resolución del instrumento.")
    # Repeatability: pooled standard deviation inside each reference
    dentro = sum(float(np.sum((y[ref == v] - y[ref == v].mean()) ** 2)) for v in niveles)
    repetibilidad = math.sqrt(dentro / (n - len(niveles))) if n > len(niveles) else None
    ev_pct = 600 * repetibilidad / base[0] if base and repetibilidad is not None else None
    mala = ev_pct is not None and ev_pct > EV_MAXIMA_PCT
    if mala:
        avisos.append(f"La repetibilidad (6s) es {ev_pct:.3g} % de la {base[1]}, más de {EV_MAXIMA_PCT} %: la "
                      "medición no sirve aunque la recta salga bien. Arréglala primero.")
    elif ev_pct is None:
        avisos.append("No se evaluó si la repetibilidad es aceptable: da --tolerancia o --variacion-proceso y "
                      "repite cada referencia.")
    pocos = n < 10 or min(int((ref == v).sum()) for v in niveles) < 2
    if p_m < ALFA:
        conclusion = ("Problema de linealidad: el sesgo cambia con el tamaño de lo que se mide (la pendiente es "
                      "significativa). Revisa y calibra el instrumento en todo el rango")
    elif not cero_dentro:
        conclusion = ("Sin evidencia de que el sesgo cambie con el tamaño, pero hay sesgo: la línea de sesgo 0 "
                      "sale de la banda de confianza. Calibra")
    elif con_sesgo:
        conclusion = (f"La recta no muestra problema, pero hay sesgo significativo en las referencias {con_sesgo}. "
                      "El sesgo puede seguir una curva que la recta no detecta: mira la gráfica")
    elif mala:
        conclusion = ("No se puede concluir: la repetibilidad es mala y esconde casi cualquier problema de sesgo o "
                      "de linealidad. Arregla la medición y repite el estudio")
    elif pocos:
        conclusion = "No se puede concluir con tan pocos datos: mide cada referencia al menos 10 veces"
    else:
        conclusion = "Sin evidencia de problema de linealidad ni de sesgo en el rango medido"
        if ev_pct is None:
            conclusion += SIN_EVALUAR_REPETIBILIDAD
    res = {"tipo": "estudio de linealidad y sesgo", "n": n, "referencias": len(niveles),
           "ecuacion": f"sesgo = {r_sig(intercepto)} + {r_sig(pendiente)}·referencia",
           "pendiente": r_sig(pendiente), "p_pendiente": r_p(p_m), "intercepto": r_sig(intercepto),
           "p_intercepto": r_p(p_b), "R2": r(r2), "desv_est_residual": r_sig(s),
           "repetibilidad_desv_est": r_sig(repetibilidad),
           "linealidad_pct": r(100 * abs(pendiente), 2), "sesgo_promedio": r_sig(float(sesgos.mean())),
           "cero_dentro_de_la_banda_95": cero_dentro, "por_referencia": por_referencia, "conclusion": conclusion}
    if base:
        valor, nombre = base
        res["base"] = {"tipo": nombre, "valor": valor, "linealidad": r_sig(abs(pendiente) * valor),
                       "sesgo_pct": r(100 * abs(float(sesgos.mean())) / valor, 1),
                       "sesgo_maximo_por_referencia_pct": r(100 * max(abs(float(sesgos[ref == v].mean()))
                                                                      for v in niveles) / valor, 1),
                       "repetibilidad_6s_pct": r(ev_pct, 1)}
    if avisos:
        res["avisos"] = avisos
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.scatter(ref, sesgos, s=14, label="Sesgo de cada medición")
        ax.scatter(niveles, [p_["sesgo_medio"] for p_ in por_referencia], marker="D", c="C3", label="Sesgo medio")
        ax.plot(malla, ajuste, c="C1", label="Recta ajustada")
        ax.plot(malla, ajuste - ancho, "--", c="C1", label="Banda de 95 %")
        ax.plot(malla, ajuste + ancho, "--", c="C1")
        ax.axhline(0, c="k", lw=0.8)
        ax.set_xlabel("Valor de referencia"); ax.set_ylabel("Sesgo"); ax.set_title("Linealidad y sesgo")
        ax.legend(fontsize=8)
        try:
            fig.tight_layout(); fig.savefig(a.grafica, dpi=120)
        except (OSError, ValueError) as error:
            sys.exit(f"Error: no se pudo guardar la gráfica en '{a.grafica}': {error}")
        finally:
            plt.close(fig)
        res["grafica"] = a.grafica
    return res


def cmd_gage_estabilidad(a):
    if a.referencia is not None and not math.isfinite(a.referencia):
        sys.exit("Error: --referencia debe ser un número.")
    carta = carta_xbar(a, "R") if a.subgrupo else cmd_carta_imr(a)
    estable = carta["conclusion"].startswith("Proceso estable")
    puntos = carta["subgrupos"] if a.subgrupo else carta["n"]
    res = {**carta, "tipo": "estudio de estabilidad del instrumento (patrón medido en el tiempo)"}
    if a.referencia is not None:
        # From the readings and not from the center line of the chart, which is already rounded
        df = leer(a.archivo)
        lecturas = numerico(df[a.col], avisar=False)
        if a.subgrupo:
            lecturas = lecturas[df[a.subgrupo].notna()]
        res["sesgo_del_periodo"] = r_sig(float(lecturas.dropna().mean()) - a.referencia)
    if not estable:
        res["conclusion"] = ("Medición INESTABLE: el instrumento o la forma de medir cambió en el tiempo. Busca la "
                             "causa antes de confiar en el sesgo, la linealidad o el Gage R&R")
        if "atiéndelas primero" in carta["conclusion"]:
            res["conclusion"] += ". La carta R tiene señales: atiéndelas primero"
    elif puntos < 9:
        res["conclusion"] = f"No se puede concluir con {puntos} puntos: sigue midiendo el patrón"
    else:
        res["conclusion"] = ("Medición estable: sin señales de causas especiales en el periodo. Estable no quiere "
                             "decir sin sesgo: compruébalo con gage-sesgo")
    if puntos < 20 and not a.subgrupo:
        res["avisos"] = [f"Solo hay {puntos} puntos; se recomiendan 20 o más para fijar límites."]
    return res


def cmd_gage_rr(a):
    if len({a.parte, a.operador, a.medicion}) < 3:
        sys.exit("Error: --parte, --operador y --medicion deben ser tres columnas distintas.")
    df = leer(a.archivo)
    exigir_columnas(df, a.parte, a.operador, a.medicion)
    df = df[[a.parte, a.operador, a.medicion]]
    registrar_vacias(df, [a.parte, a.operador])
    df = df.dropna(subset=[a.parte, a.operador])
    con_ids = df.copy()  # with the cells as they are in the file, to name the ignored ones
    df[a.medicion] = numerico(df[a.medicion])
    antes = len(df)
    df = df.dropna()
    ignoradas = antes - len(df)
    p, o = df[a.parte].nunique(), df[a.operador].nunique()
    if p < 2 or o < 2:
        # With one operator or one part there is nothing to compare: the variances divide by zero and the
        # verdict would be about nothing.
        sys.exit(f"Error: gage-rr necesita al menos 2 partes y 2 operadores con mediciones, y quedan {p} "
                 f"parte(s) y {o} operador(es).{detalle_ignoradas()}")
    reps = df.groupby([a.parte, a.operador]).size()
    if len(reps) < p * o:
        # A part and operator whose measurements were all ignored does not show up in the count by group, so
        # the balance check below would pass and the variance of the interaction would come out negative.
        _sin_mediciones_gage(con_ids, df, a)
    if reps.nunique() != 1 or reps.iloc[0] < 2:
        extra = (f" Se ignoraron {ignoradas} mediciones no numéricas o infinitas, y eso pudo desbalancear el estudio."
                 if ignoradas else "")
        sys.exit("Error: el estudio debe ser balanceado (mismas repeticiones por parte y operador, mínimo 2)."
                 + extra + detalle_ignoradas())
    if df[a.medicion].max() == df[a.medicion].min():
        sys.exit("Error: todas las mediciones son iguales y no hay variación que repartir. Revisa la resolución "
                 "del instrumento y que la columna sea la correcta.")
    # No difference at all between the trials of every part and operator: the repeatability cannot be estimated.
    # The sums of squares are then rounding noise (a traceback, or "ACEPTABLE" with an ndc of millions).
    celda = df.groupby([a.parte, a.operador])[a.medicion]
    if (celda.max() - celda.min()).max() <= 4 * np.spacing(float(df[a.medicion].abs().max())):
        sys.exit("Error: en cada parte y operador todas las repeticiones dan el mismo valor, así que no se puede "
                 "medir la repetibilidad. Revisa que el instrumento tenga resolución suficiente (al menos 10 "
                 "divisiones en la variación del proceso) y que las lecturas no se hayan copiado.")
    rep = int(reps.iloc[0])
    y = df[a.medicion]
    gm = y.mean()
    ss_t = ((y - gm) ** 2).sum()
    ss_p = o * rep * ((df.groupby(a.parte)[a.medicion].mean() - gm) ** 2).sum()
    ss_o = p * rep * ((df.groupby(a.operador)[a.medicion].mean() - gm) ** 2).sum()
    celdas = df.groupby([a.parte, a.operador])[a.medicion].mean()
    ss_po = rep * ((celdas - gm) ** 2).sum() - ss_p - ss_o
    ss_e = ss_t - ss_p - ss_o - ss_po
    gl_p, gl_o, gl_po, gl_e = p - 1, o - 1, (p - 1) * (o - 1), p * o * (rep - 1)
    ms_p, ms_o, ms_po, ms_e = ss_p / gl_p, ss_o / gl_o, ss_po / gl_po, ss_e / gl_e
    p_inter = stats.f.sf(ms_po / ms_e, gl_po, gl_e)
    interaccion = p_inter < 0.25  # criterio habitual (Minitab/AIAG) para conservar la interacción
    if interaccion:
        v_rep = ms_e
        v_po = max((ms_po - ms_e) / rep, 0)
        v_o = max((ms_o - ms_po) / (p * rep), 0)
        v_p = max((ms_p - ms_po) / (o * rep), 0)
    else:
        ms_e2 = (ss_po + ss_e) / (gl_po + gl_e)
        v_rep, v_po = ms_e2, 0.0
        v_o = max((ms_o - ms_e2) / (p * rep), 0)
        v_p = max((ms_p - ms_e2) / (o * rep), 0)
    v_repro = v_o + v_po
    v_grr = v_rep + v_repro
    v_tot = v_grr + v_p
    sd = {k: math.sqrt(v) for k, v in {"grr": v_grr, "rep": v_rep, "repro": v_repro, "parte": v_p, "total": v_tot}.items()}
    pct = lambda s: r(100 * s / sd["total"], 2)
    pct_grr = 100 * sd["grr"] / sd["total"]
    ndc = int(math.floor(1.41 * sd["parte"] / sd["grr"])) if sd["grr"] > 0 else None
    res = {
        "diseno": {"partes": p, "operadores": o, "repeticiones": rep},
        "interaccion_parte_operador": {"p": r_p(p_inter, 0.25), "incluida": interaccion},
        "pct_variacion_estudio": {"Gage_RR_total": pct(sd["grr"]), "Repetibilidad": pct(sd["rep"]),
                                  "Reproducibilidad": pct(sd["repro"]), "Parte_a_parte": pct(sd["parte"])},
        "pct_contribucion_varianza": {"Gage_RR_total": r(100 * v_grr / v_tot, 2), "Parte_a_parte": r(100 * v_p / v_tot, 2)},
        "ndc": ndc,
    }
    if a.tolerancia:
        res["pct_tolerancia_Gage_RR (6σ/tol)"] = r(100 * 6 * sd["grr"] / a.tolerancia, 2)
    res["conclusion"] = ("ACEPTABLE (<10 %)" if pct_grr < 10 else "CONDICIONAL (10 a 30 %)" if pct_grr <= 30
                         else "NO ACEPTABLE (>30 %)") + (f"; ndc={ndc} " + ("OK (≥5)" if ndc and ndc >= 5 else "insuficiente (<5)"))
    return res


def etiqueta(v) -> str:
    """Category label as text, so that 1, 1.0 and "1" are the same category."""
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v).strip()


def etiquetas_parecidas(etiquetas) -> list[list[str]]:
    """Groups of distinct labels that look like one category typed in different ways.

    Two labels match when they are equal after ignoring case, accents and repeated spaces, or when
    both read as the same number ("1", "1.0", "1,0"). They are only reported, never merged: merging
    could hide a real difference, so the Green Belt decides and cleans the data.
    """
    def clave(t: str) -> str:
        t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        t = " ".join(t.casefold().split())
        try:
            return etiqueta(float(t.replace(",", ".")))
        except ValueError:
            return t
    grupos: dict[str, set] = {}
    for t in set(etiquetas):
        grupos.setdefault(clave(t), set()).add(t)
    return sorted(sorted(g) for g in grupos.values() if len(g) > 1)


def kappa_fleiss(conteos: np.ndarray) -> float | None:
    """Fleiss' kappa for N subjects rated n times each into k categories.

    Source: Fleiss, J. L. (1971), "Measuring nominal scale agreement among many raters",
    Psychological Bulletin 76(5), 378-382, equations 2 to 9.
    conteos[i, j] = number of ratings of subject i in category j; every row sums to n.
      P_i  = (sum_j n_ij^2 - n) / (n (n - 1))     agreement on subject i
      P_o  = mean(P_i)                            observed agreement
      p_j  = sum_i n_ij / (N n)                   share of category j
      P_e  = sum_j p_j^2                          chance agreement
      kappa = (P_o - P_e) / (1 - P_e)
    Returns None when kappa is undefined: fewer than 2 ratings per subject, or a single
    category in every rating (P_e = 1, 0/0). Minitab reports "*" in that case.
    """
    conteos = np.asarray(conteos, dtype=float)
    n = conteos.sum(axis=1)
    if conteos.size == 0 or n.min() < 2 or n.min() != n.max():
        return None
    n = n[0]
    p_i = ((conteos ** 2).sum(axis=1) - n) / (n * (n - 1))
    p_j = conteos.sum(axis=0) / conteos.sum()
    p_e = float((p_j ** 2).sum())
    if math.isclose(p_e, 1.0):
        return None
    return (p_i.mean() - p_e) / (1 - p_e)


def kappa_cohen(x, y) -> float | None:
    """Cohen's kappa between two paired lists of ratings.

    Source: Cohen, J. (1960), "A coefficient of agreement for nominal scales", Educational and
    Psychological Measurement 20(1), 37-46. Used between pairs of appraisers only when each has one
    trial, as Minitab does (Attribute Agreement Analysis, methods and formulas for kappa statistics).
      P_o = share of pairs on the diagonal
      P_e = sum_k p_x(k) p_y(k), with each rater's own marginal shares
      kappa = (P_o - P_e) / (1 - P_e)
    Returns None when P_e = 1 (both raters used one and the same category).
    """
    x, y = np.asarray(x, dtype=object), np.asarray(y, dtype=object)
    cats = sorted(set(x) | set(y))
    p_o = float(np.mean(x == y))
    p_e = sum(float(np.mean(x == c)) * float(np.mean(y == c)) for c in cats)
    if math.isclose(p_e, 1.0):
        return None
    return (p_o - p_e) / (1 - p_e)


def nivel_kappa(k: float | None) -> str:
    # Criteria of conocimiento/dmaic-checklist.md (M2), the source of truth for this agent, and of
    # issue #12: 0.9 or more excellent, 0.7 to 0.9 acceptable, below 0.7 not acceptable. These are
    # common practice thresholds, not AIAG's: AIAG MSA 4th ed. (as quoted in Minitab's help for
    # Attribute Agreement Analysis) suggests kappa of at least 0.75 for good agreement.
    # The 1e-9 tolerance keeps an exact 0.7 from failing because of floating point error.
    if k is None:
        return "no calculable (una sola categoría en las calificaciones)"
    return ("excelente (≥0.9)" if k >= 0.9 - 1e-9 else "aceptable (0.7 a 0.9)" if k >= 0.7 - 1e-9
            else "NO aceptable (<0.7)")


def acuerdo(coinciden: int, partes: int, alfa: float = ALFA) -> dict:
    """Percent agreement with its exact 95 % confidence interval (Clopper-Pearson), as Minitab reports it.

    Source: Minitab, "Methods and formulas for assessment agreement in Attribute Agreement Analysis".
    With x of n parts in agreement and F the beta quantile function:
      0 < x < n:  lower = F(alfa/2; x, n - x + 1),  upper = F(1 - alfa/2; x + 1, n - x)
      x = 0:      lower = 0,                         upper = F(1 - alfa; 1, n) = 1 - alfa^(1/n)
      x = n:      lower = F(alfa; n, 1) = alfa^(1/n), upper = 1
    At 0 % and 100 % Minitab uses alfa instead of alfa/2, because only one side of the interval exists.
    """
    if coinciden == 0:
        bajo, alto = 0.0, float(stats.beta.ppf(1 - alfa, 1, partes))
    elif coinciden == partes:
        bajo, alto = float(stats.beta.ppf(alfa, partes, 1)), 1.0
    else:
        bajo = float(stats.beta.ppf(alfa / 2, coinciden, partes - coinciden + 1))
        alto = float(stats.beta.ppf(1 - alfa / 2, coinciden + 1, partes - coinciden))
    return {"partes_coinciden": coinciden, "partes": partes, "pct_acuerdo": r(100 * coinciden / partes, 2),
            "IC95_pct": [r(100 * bajo, 2), r(100 * alto, 2)]}


def cmd_kappa(a):
    """Attribute agreement analysis, as in Minitab "Attribute Agreement Analysis" and AIAG MSA 4th ed.

    * Within each appraiser: % of parts where all the appraiser's trials agree, and Fleiss' kappa
      with the trials as raters (Minitab, Attribute Agreement Analysis, methods and formulas)
    * Each appraiser vs standard: % of parts where every trial equals the standard, and Fleiss' kappa
      with a known standard: for each trial, the standard is a second rating of every part, then the
      mean over trials (Minitab default, "Methods and formulas for kappa statistics in Attribute
      Agreement Analysis"). AIAG MSA 4th ed. cross tabulates all trials against the reference with
      Cohen's kappa instead; the two differ slightly and Minitab's is the stricter one when an
      appraiser is biased, so the Green Belt sees the same number as in Minitab
    * Between appraisers: % of parts where every rating agrees, and Fleiss' kappa with every rating
      of every appraiser as a rater. Cohen's kappa for each pair of appraisers only when each has one
      trial, as Minitab does: with several trials, trial 1 of A and trial 1 of B are not linked, so
      pairing them would make kappa depend on the row order
    * All appraisers vs standard: % of parts where every rating equals the standard, and the mean of
      the per trial kappas of every appraiser against the standard (Minitab, same source)
    Trials: with --ensayo the trial number of each rating comes from that column, so the result does not
    depend on the row order (Minitab asks for the trial column too). Without it, trials are numbered in
    file order within each part and appraiser, and the per trial kappas against the standard can change
    when the rows are shuffled (a warning says so). The study must be balanced.
    """
    df = leer(a.archivo)
    ensayo = getattr(a, "ensayo", None)
    cols = [a.parte, a.evaluador, a.resultado] + ([a.estandar] if a.estandar else []) + ([ensayo] if ensayo else [])
    for c in cols:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    # Always runs, with or without --ensayo or --estandar: the same column cannot play two roles.
    if len(set(cols)) != len(cols):
        sys.exit("Error: parte, evaluador, resultado, estándar y ensayo deben ser columnas distintas.")
    df = df[cols].copy()
    obligatorias = [a.parte, a.evaluador, a.resultado] + ([ensayo] if ensayo else [])
    registrar_vacias(df, obligatorias)
    vacias = df[obligatorias].isna().any(axis=1)
    if vacias.all():
        sys.exit("Error: no hay filas completas con parte, evaluador y resultado"
                 + (" y ensayo." if ensayo else "."))
    if vacias.any():
        print(f"Aviso: {int(vacias.sum())} filas con parte, evaluador, resultado"
              f"{' o ensayo' if ensayo else ''} vacío se ignoraron.", file=sys.stderr)
    df = df[~vacias].copy()
    for c in cols:
        df[c] = df[c].map(lambda v: v if pd.isna(v) else etiqueta(v))
    avisos_ensayo: list = []  # kept out of "alertas": it is a warning about the input, not a finding
    if ensayo:
        # The trial number comes from the file, so shuffling the rows changes nothing.
        repetidos = df[df.duplicated([a.parte, a.evaluador, ensayo], keep=False)]
        if len(repetidos):
            casos = repetidos.groupby([a.parte, a.evaluador, ensayo]).apply(
                lambda g: f"parte {g.name[0]}, evaluador {g.name[1]}, ensayo {g.name[2]} "
                          f"(filas del archivo: {', '.join(str(int(i) + 2) for i in g.index[:5])})",
                include_groups=False)
            lista = "; ".join(casos[:10]) + (f"; y {len(casos) - 10} más" if len(casos) > 10 else "")
            sys.exit("Error: un evaluador repite el mismo número de ensayo en la misma parte: " + lista
                     + ". Cada calificación necesita un ensayo distinto; corrige la columna "
                     f"'{ensayo}'.")
        df["_ensayo"] = df[ensayo]
    else:
        df["_ensayo"] = df.groupby([a.parte, a.evaluador]).cumcount()
        if df.groupby([a.parte, a.evaluador]).size().max() > 1:
            aviso = ("No se dio --ensayo: el orden de las filas del archivo define el número de ensayo de cada "
                     "calificación. Si el orden cambia, el kappa contra el estándar puede cambiar. "
                     "Agrega una columna de ensayo y usa --ensayo.")
            avisos_ensayo.append(aviso)
            print(f"Aviso: {aviso}", file=sys.stderr)
    parecidas = etiquetas_parecidas(list(df[a.resultado]) + (list(df[a.estandar].dropna()) if a.estandar else []))
    aviso_etiquetas = None
    if parecidas:
        aviso_etiquetas = ("Etiquetas que parecen la misma categoría escrita de distinta forma (mayúsculas, "
                           f"acentos, espacios o formato numérico): {parecidas}. Se tratan como categorías "
                           "distintas; si son la misma, corrige los datos y vuelve a correr el análisis.")
        print(f"Aviso: {aviso_etiquetas}", file=sys.stderr)

    partes = list(dict.fromkeys(df[a.parte]))
    evaluadores = list(dict.fromkeys(df[a.evaluador]))
    reps = df.groupby([a.parte, a.evaluador]).size().reindex(
        pd.MultiIndex.from_product([partes, evaluadores]), fill_value=0)
    if reps.nunique() != 1:
        # The expected count is the most common one; ties go to the larger count.
        esperado = int(reps.value_counts().sort_index(ascending=False).idxmax())
        # With --ensayo the message also names the trial numbers each appraiser has on that part.
        con_ensayos = df.groupby([a.parte, a.evaluador])["_ensayo"].agg(lambda s: sorted(s, key=str)) if ensayo else {}
        malas = [f"parte {p}, evaluador {e}: {n}"
                 + (f" (ensayos {', '.join(map(str, con_ensayos[(p, e)]))})" if ensayo and n else "")
                 for (p, e), n in reps.items() if n != esperado]
        lista = "; ".join(malas[:10]) + (f"; y {len(malas) - 10} más" if len(malas) > 10 else "")
        sys.exit("Error: el estudio debe ser balanceado: cada evaluador califica cada parte el mismo número "
                 f"de veces. Se esperaban {esperado} calificaciones y hay otro número en: {lista}. "
                 "Revisa calificaciones faltantes o repetidas."
                 + (f" Se ignoraron {int(vacias.sum())} filas con parte, evaluador o resultado vacío (filas del archivo: "
                    f"{', '.join(str(int(i) + 2) for i in vacias.index[vacias][:10])})." if vacias.any() else ""))
    ensayos = int(reps.iloc[0])
    if ensayo:
        # Every part and appraiser must carry the same trial numbers, or the trials are not comparable.
        juegos = df.groupby([a.parte, a.evaluador])["_ensayo"].agg(frozenset)
        if juegos.nunique() != 1:
            esperado = juegos.value_counts().idxmax()
            malas = [f"parte {p}, evaluador {e}: {sorted(j, key=str)}" for (p, e), j in juegos.items()
                     if j != esperado]
            sys.exit("Error: todos los evaluadores deben tener los mismos números de ensayo en cada parte. "
                     f"Se esperaba {sorted(esperado, key=str)} y hay otros en: " + "; ".join(malas[:10]) + ".")
    categorias = sorted(set(df[a.resultado]) | (set(df[a.estandar].dropna()) if a.estandar else set()))

    estandar = None
    if a.estandar:
        por_parte = df.groupby(a.parte)[a.estandar].agg(lambda s: set(s.dropna()))
        malas = [str(p) for p, v in por_parte.items() if len(v) != 1]
        if malas:
            sys.exit(f"Error: cada parte necesita un solo valor de estándar; revisa las partes {malas}.")
        estandar = {p: next(iter(v)) for p, v in por_parte.items()}

    def matriz(sub: pd.DataFrame) -> np.ndarray:
        return pd.crosstab(sub[a.parte], sub[a.resultado]).reindex(columns=categorias, fill_value=0).values

    def todas_igual(sub: pd.DataFrame) -> int:
        return int((sub.groupby(a.parte)[a.resultado].nunique() == 1).sum())

    def kappas_vs_estandar(sub: pd.DataFrame) -> list:
        # Fleiss with a known standard (Minitab): each trial plus the standard gives 2 ratings per part.
        ref = pd.DataFrame({a.parte: list(estandar), a.resultado: list(estandar.values())})
        return [kappa_fleiss(matriz(pd.concat([t[[a.parte, a.resultado]], ref])))
                for _, t in sub.groupby("_ensayo")]

    def vs_estandar(sub: pd.DataFrame, kappas: list) -> dict:
        ref = sub[a.parte].map(estandar)
        ok = int((sub.assign(_ok=sub[a.resultado] == ref).groupby(a.parte)["_ok"].all()).sum())
        # The mean is undefined when any trial's kappa is (a single category in that trial and the standard).
        k = None if any(x is None for x in kappas) else float(np.mean(kappas))
        return {**acuerdo(ok, len(partes)), "kappa_fleiss": r(k), "evaluacion": nivel_kappa(k)}

    res: dict = {"diseno": {"partes": len(partes), "evaluadores": len(evaluadores), "ensayos": ensayos,
                            "categorias": categorias, "con_estandar": bool(a.estandar)}}
    alertas = [aviso_etiquetas] if aviso_etiquetas else []
    if avisos_ensayo:
        res["aviso_ensayo"] = avisos_ensayo[0]
    # Owner's rule (issue #55, decided 2026-12-09): the system is NOT acceptable when any appraiser has
    # kappa < 0.7, even if the global kappa is acceptable. It counts, per appraiser: kappa against the
    # standard (only with a standard) and kappa within themselves (repeatability, with or without
    # standard, when there are 2 or more trials). Between appraisers, the pairs and the global kappa
    # name nobody: the global one decides as before and the rest stay alerts. A kappa that is None
    # (one category) is neither pass nor fail: it is flagged and left out of the count.
    debiles: list = []
    sin_kappa: list = []

    if ensayos >= 2:
        dentro = []
        for ev in evaluadores:
            sub = df[df[a.evaluador] == ev]
            k = kappa_fleiss(matriz(sub))
            dentro.append({"evaluador": ev, **acuerdo(todas_igual(sub), len(partes)),
                           "kappa_fleiss": r(k), "evaluacion": nivel_kappa(k)})
            if nivel_kappa(k).startswith("NO"):
                alertas.append(f"Repetibilidad de {ev}: kappa {r(k)} < 0.7")
                debiles.append(f"{ev} (repetibilidad, kappa {r(k)})")
            elif k is None:
                sin_kappa.append(f"{ev} (repetibilidad)")
        res["dentro_de_cada_evaluador"] = dentro
    else:
        res["dentro_de_cada_evaluador"] = "no aplica: se necesitan al menos 2 ensayos por evaluador"

    kappas_todos = []
    if estandar:
        cada = []
        for ev in evaluadores:
            sub = df[df[a.evaluador] == ev]
            ks = kappas_vs_estandar(sub)
            kappas_todos += ks
            fila = {"evaluador": ev, **vs_estandar(sub, ks)}
            cada.append(fila)
            if fila["evaluacion"].startswith("NO"):
                alertas.append(f"{ev} contra el estándar: kappa {fila['kappa_fleiss']} < 0.7")
                debiles.append(f"{ev} (contra el estándar, kappa {fila['kappa_fleiss']})")
            elif fila["kappa_fleiss"] is None:
                sin_kappa.append(f"{ev} (contra el estándar)")
        res["cada_evaluador_vs_estandar"] = cada

    if len(evaluadores) >= 2:
        k = kappa_fleiss(matriz(df))
        res["entre_evaluadores"] = {**acuerdo(todas_igual(df), len(partes)), "kappa_fleiss": r(k),
                                    "evaluacion": nivel_kappa(k)}
        if nivel_kappa(k).startswith("NO"):
            alertas.append(f"Entre evaluadores: kappa de Fleiss {r(k)} < 0.7")
        if ensayos == 1:
            pares = []
            for i, e1 in enumerate(evaluadores):
                for e2 in evaluadores[i + 1:]:
                    x = df[df[a.evaluador] == e1].set_index(a.parte)[a.resultado]
                    y = df[df[a.evaluador] == e2].set_index(a.parte)[a.resultado].reindex(x.index)
                    kc = kappa_cohen(x.values, y.values)
                    pares.append({"par": f"{e1} vs {e2}", "kappa_cohen": r(kc), "evaluacion": nivel_kappa(kc)})
                    if nivel_kappa(kc).startswith("NO"):
                        alertas.append(f"{e1} vs {e2}: kappa {r(kc)} < 0.7")
            res["pares_de_evaluadores_cohen"] = pares
        else:
            res["pares_de_evaluadores_cohen"] = (
                "no aplica: con varios ensayos, el ensayo 1 de un evaluador no está ligado al ensayo 1 "
                "de otro, y el kappa cambiaría con el orden de las filas (Minitab tampoco lo calcula). "
                "Usa el kappa de Fleiss entre evaluadores")
    else:
        res["entre_evaluadores"] = "no aplica: hay un solo evaluador"

    if estandar:
        res["todos_vs_estandar"] = vs_estandar(df, kappas_todos)
        global_, base = res["todos_vs_estandar"], "todos los evaluadores contra el estándar"
    elif len(evaluadores) >= 2:
        global_, base = res["entre_evaluadores"], "entre evaluadores (sin estándar)"
    else:
        global_, base = None, None
        res["conclusion"] = ("No se puede evaluar: con un solo evaluador y sin estándar solo hay repetibilidad. "
                             "Agrega el estándar o más evaluadores.")
    if base:
        # The level comes from the unrounded kappa (the "evaluacion" field), never from the rounded value,
        # so 0.69996 is not reported as acceptable.
        k_global = global_["kappa_fleiss"]
        if k_global is None:
            res["conclusion"] = ("No se puede evaluar: el kappa no existe porque las calificaciones (o un "
                                 "ensayo junto con el estándar) tienen una sola categoría. Incluye partes "
                                 "buenas y malas en el estudio.")
        else:
            nivel = global_["evaluacion"].split(" (")[0]
            if debiles:
                # A weak appraiser decides even when the global level is acceptable or excellent.
                texto = ("Sistema de medición NO ACEPTABLE: evaluadores con kappa < 0.7: " + ", ".join(debiles)
                         + f". Kappa {base} = {k_global} ({nivel})")
            else:
                texto = f"Sistema de medición {nivel.upper()} según kappa {base} = {k_global}"
            if sin_kappa:
                texto += ("; kappa no calculable (una sola categoría), sin juzgar: " + ", ".join(sin_kappa))
                alertas.append("Kappa no calculable para " + ", ".join(sin_kappa))
            res["conclusion"] = texto + ("; revisa las alertas" if alertas else "")
    res["alertas"] = alertas or "ninguna"
    return res


def cmd_prueba_t(a):
    df = leer(a.archivo)
    if a.objetivo is not None:
        x = columna(df, a.col)
        if sin_variacion(x, x):
            sys.exit(f"Error: todos los valores de '{a.col}' son iguales: no hay variación y la prueba t no se puede "
                     "calcular. Revisa que la columna sea la medición correcta y la resolución del instrumento.")
        t, p = stats.ttest_1samp(x, a.objetivo)
        return {"tipo": "t de 1 muestra", "H0": f"media = {a.objetivo}", "n": int(len(x)), "media": r(x.mean()),
                "t": r(t), "p": r_p(p), "decision": decision(p), "normalidad": prueba_normalidad(x.values)["conclusion"]}
    if not a.grupo:
        sys.exit("Error: usa --objetivo (1 muestra) o --grupo (2 muestras)")
    exigir_columnas(df, a.col, a.grupo)
    registrar_vacias(df, [a.grupo])
    grupos = {k: numerico(v).dropna() for k, v in df.groupby(a.grupo)[a.col]}
    if len(grupos) != 2:
        sys.exit(f"Error: --grupo debe tener exactamente 2 niveles; tiene {list(grupos)}. Usa 'anova' para 3 o más.")
    sin_datos = [str(k) for k, v in grupos.items() if len(v) == 0]
    if sin_datos:
        sys.exit(f"Error: el grupo {', '.join(repr(k) for k in sin_datos)} no tiene datos numéricos en '{a.col}'. "
                 "Revisa que la columna de datos tenga números en ese grupo." + detalle_ignoradas())
    error_grupos_chicos({str(k): v for k, v in grupos.items()}, "la prueba t")
    juntos = np.concatenate([v.to_numpy() for v in grupos.values()])
    if sin_variacion(juntos, juntos):
        sys.exit(f"Error: todos los valores de '{a.col}' son iguales: no hay variación y la prueba t no se puede "
                 "calcular. Revisa que la columna sea la medición correcta y la resolución del instrumento.")
    (n1, g1), (n2, g2) = grupos.items()
    lev_p = stats.levene(g1, g2).pvalue
    t, p = stats.ttest_ind(g1, g2, equal_var=False)
    mw = mann_whitney(g1, g2) if np.ptp(np.concatenate([g1, g2])) > 0 else None
    u_p = mw["p"] if mw else None
    normalidad = {str(n1): normalidad_supuesto(g1), str(n2): normalidad_supuesto(g2)}
    sugerencia = sugerencia_no_parametrica([v.get("veredicto") for v in normalidad.values()], "mann-whitney",
                                           a.archivo, f"--col {a.col} --grupo {a.grupo}")
    res = {"tipo": "t de 2 muestras (Welch, varianzas no asumidas iguales)",
           "nota_varianzas": "Welch es el método por defecto: no supone varianzas iguales. Para probarlas usa `varianzas`",
           "H0": "las medias son iguales",
            "grupos": {str(n1): {"n": len(g1), "media": r(g1.mean()), "desv": r(g1.std())},
                       str(n2): {"n": len(g2), "media": r(g2.mean()), "desv": r(g2.std())}},
            "diferencia_medias": r(g1.mean() - g2.mean()), "t": r(t), "p": r_p(p), "decision": decision(p),
            "levene_p (varianzas)": r_p(lev_p), "mann_whitney_p (no paramétrica)": r_p(u_p) if mw else None,
            "normalidad_por_grupo": normalidad}
    if mw and not mw["concluyente"]:
        res["nota_mann_whitney"] = nota_p_no_concluyente("Mann-Whitney", f"mann-whitney {a.archivo} --col {a.col} "
                                                         f"--grupo {a.grupo}", mw["p_minimo"])
    if sugerencia:
        res["sugerencia"] = sugerencia
    return res


def cmd_pareada(a):
    df = leer(a.archivo)
    exigir_columnas(df, a.antes, a.despues)
    df = df[[a.antes, a.despues]].apply(numerico).dropna()
    d = df[a.despues] - df[a.antes]
    if len(d) < 2:
        sys.exit(f"Error: hay {len(d)} par(es) con los dos números y la prueba pareada necesita al menos 2."
                 f"{detalle_ignoradas()}")
    if sin_variacion(d, df.to_numpy()):
        sys.exit("Error: todas las diferencias son iguales: no hay variación y la prueba t pareada no se puede "
                 "calcular. Revisa que las dos columnas sean las correctas y la resolución del instrumento.")
    t, p = stats.ttest_rel(df[a.despues], df[a.antes])
    w = wilcoxon_pareado(d.to_numpy()) if len(d) > 5 else None
    w_p = w["p"] if w else None
    normalidad = normalidad_supuesto(d)
    sugerencia = sugerencia_no_parametrica([normalidad.get("veredicto")], "wilcoxon", a.archivo,
                                           f"--antes {a.antes} --despues {a.despues}")
    res = {"tipo": "t pareada", "H0": "la diferencia media es 0", "n": int(len(d)),
            "media_antes": r(df[a.antes].mean()), "media_despues": r(df[a.despues].mean()),
            "diferencia_media (después-antes)": r(d.mean()), "t": r(t), "p": r_p(p), "decision": decision(p),
            "wilcoxon_p (no paramétrica)": r_p(w_p) if w_p is not None else None,
            "normalidad_diferencias": normalidad}
    if w and not w["concluyente"]:
        res["nota_wilcoxon"] = nota_p_no_concluyente("Wilcoxon", f"wilcoxon {a.archivo} --antes {a.antes} "
                                                     f"--despues {a.despues}", w["p_minimo"])
    if sugerencia:
        res["sugerencia"] = sugerencia
    return res


def cmd_anova(a):
    df = leer(a.archivo)
    exigir_columnas(df, a.col, a.grupo)
    registrar_vacias(df, [a.grupo])
    grupos = {str(k): numerico(v).dropna() for k, v in df.groupby(a.grupo)[a.col]}
    if len(grupos) < 2:
        sys.exit(f"Error: el ANOVA necesita al menos 2 grupos y '{a.grupo}' tiene {len(grupos)}. "
                 "Revisa la columna de grupos." + detalle_ignoradas())
    sin_datos = [k for k, v in grupos.items() if len(v) == 0]
    if sin_datos:
        sys.exit(f"Error: el grupo {', '.join(repr(k) for k in sin_datos)} no tiene datos numéricos en '{a.col}'. "
                 "Revisa que la columna de datos tenga números en ese grupo." + detalle_ignoradas())
    juntos = np.concatenate([v.to_numpy() for v in grupos.values()])
    if sin_variacion(juntos, juntos):
        sys.exit(f"Error: todos los valores de '{a.col}' son iguales: no hay variación y el ANOVA no se puede "
                 "calcular. Revisa que la columna sea la medición correcta y la resolución del instrumento.")
    if sum(len(v) for v in grupos.values()) <= len(grupos):
        sys.exit(f"Error: hay {len(grupos)} grupos y solo {sum(len(v) for v in grupos.values())} datos: con 1 dato "
                 "por grupo no hay variación dentro de los grupos y el ANOVA no se puede calcular. Junta más datos.")
    f, p = stats.f_oneway(*grupos.values())
    residuos = normalidad_residuos(np.concatenate([(v - v.mean()).to_numpy() for v in grupos.values()]),
                                   np.concatenate([v.to_numpy() for v in grupos.values()]), grupos=True)
    # kruskal needs 3 or more groups: with 2 the rank test is mann-whitney
    sugerencia = sugerencia_no_parametrica([residuos.get("veredicto")], "kruskal" if len(grupos) > 2
                                           else "mann-whitney", a.archivo, f"--col {a.col} --grupo {a.grupo}")
    res = {"tipo": "ANOVA de 1 factor", "H0": "todas las medias son iguales",
            "grupos": {k: {"n": len(v), "media": r(v.mean()), "desv": r(v.std())} for k, v in grupos.items()},
            "F": r(f), "p": r_p(p), "decision": decision(p),
            "levene_p (varianzas iguales)": r_p(stats.levene(*grupos.values()).pvalue),
            "kruskal_wallis_p (no paramétrica)": r_p(kruskal_wallis(list(grupos.values()))["p"]),
            "normalidad_residuos": residuos}
    if len(grupos) == 2:  # the Kruskal p of 2 groups is a Mann-Whitney p: same limit on the smallest p
        mw = mann_whitney(*grupos.values())
        if not mw["concluyente"]:
            res["nota_mann_whitney"] = nota_p_no_concluyente(
                "Mann-Whitney (Kruskal con 2 grupos)", f"mann-whitney {a.archivo} --col {a.col} --grupo {a.grupo}",
                mw["p_minimo"])
    if sugerencia:
        res["sugerencia"] = sugerencia
    if getattr(a, "tukey", False):
        res["tukey"] = tukey_pares(grupos)
        p_levene = stats.levene(*grupos.values()).pvalue
        if p_levene < ALFA:
            res["tukey"]["nota_varianzas"] = (
                f"Levene da p={r_p(p_levene)} < {ALFA}: Tukey supone varianzas iguales, así que estos intervalos "
                "pueden ser engañosos. Revisa con `varianzas` y trata los pares como orientativos")
    return res


# ------------------------------------------------------- pruebas no paramétricas
# Rank based tests for data that fail the normality check of prueba-t, anova and pareada (issue #65).
# References:
# * Mann-Whitney: U1 = R1 - n1 (n1 + 1) / 2, with R1 the rank sum of the first group, W = R1 as Minitab
#   reports it. Exact p value (permutations of the ranks) without ties and with n1 + n2 < 50, the rule of
#   R's wilcox.test (Minitab documents the normal approximation instead); otherwise the normal approximation with continuity correction and the correction of the
#   variance for ties (Hollander and Wolfe, Nonparametric Statistical Methods, 2nd ed., sec. 4.1;
#   Minitab, Methods and formulas for Mann-Whitney Test). Published example: Hollander and Wolfe, p. 69,
#   U = 35 (printed as W by R), two sided exact p = 0.2544.
# * Kruskal-Wallis: H = 12 / (N (N + 1)) * sum(R_i^2 / n_i) - 3 (N + 1), divided by 1 - sum(t^3 - t) /
#   (N^3 - N) for ties, and compared with chi-square with k - 1 degrees of freedom (Hollander and Wolfe,
#   sec. 6.1; Minitab, Methods and formulas for Kruskal-Wallis Test). Published example: Hollander and
#   Wolfe, p. 116 (hardness of rubber), H = 0.7714, p = 0.68.
# * Wilcoxon signed rank: differences equal to zero are dropped, the rest are ranked by absolute value
#   (average ranks for ties) and W+ is the rank sum of the positive differences, as R's V and Minitab's
#   statistic. Exact p value without ties and with 50 or fewer differences, otherwise the normal
#   approximation with continuity correction (Hollander and Wolfe, sec. 3.1; Minitab, Methods and formulas
#   for 1-Sample Wilcoxon). The exact rule is R's; Minitab documents the normal approximation. Published example: Hollander and Wolfe, p. 29 (depression scores), W+ = 40,
#   two sided exact p = 0.03906.
# Smallest possible two sided p value, with or without ties: 2 / C(n1 + n2, n1) for Mann-Whitney and
# 2 / 2^n for Wilcoxon (the most extreme arrangement of the ranks; ties can only make it larger).
# When it is alfa or more, the test cannot reject H0 whatever the p value printed says.
# The two sided p value is the only one given: a one sided reading has to be decided before seeing the data.
N_EXACTO_MAX = 50  # exact p values below this size, as R's wilcox.test


def _p_minimo_informado(p_min: float) -> str | None:
    """Warning when the smallest p value the test can give is not below alfa: it can never reject H0."""
    if p_min >= ALFA:
        return (f"Con este tamaño de muestra el menor valor p posible es {p_min:.4g}, que no es menor que "
                f"{ALFA}: la prueba no puede rechazar H0 sin importar los datos. Junta más datos")
    return None


def decision_no_concluyente(p: float, p_min: float, alfa: float = ALFA) -> str:
    """Decision text when the smallest possible p value is alfa or more: H0 cannot be rejected or decided."""
    return (f"p={p:.4g}, pero el menor valor p posible con estos datos es {p_min:.4g} (no menor que {alfa}): "
            "no se puede concluir, ni rechazar H0 ni afirmar que no hay diferencia. Junta más datos")


def nota_p_no_concluyente(prueba: str, comando: str, p_min: float) -> str:
    """Note for the rank test p value that a parametric command shows next to its own. When the smallest
    possible p is alfa or more, that p cannot reject H0 and must not be read as evidence (issue #84)."""
    return (f"El menor valor p posible de {prueba} con estos datos es {p_min:.4g}, no menor que {ALFA}: "
            f"ese valor p no permite concluir, aunque salga menor que {ALFA}. Corre `{comando}` para ver la "
            "lectura completa y junta más datos")


def mann_whitney(g1, g2) -> dict:
    """Mann-Whitney U test for two independent samples, two sided. Returns the statistics, the p value and
    the notes about ties and small samples. Raises ValueError when there is nothing to rank."""
    g1, g2 = np.asarray(g1, dtype=float), np.asarray(g2, dtype=float)
    n1, n2 = len(g1), len(g2)
    todos = np.concatenate([g1, g2])
    if n1 == 0 or n2 == 0:
        raise ValueError("cada grupo necesita al menos 1 dato")
    if np.ptp(todos) == 0:
        raise ValueError("todos los valores son iguales: no hay nada que ordenar")
    empates = len(todos) - len(np.unique(todos))
    exacta = empates == 0 and n1 + n2 < N_EXACTO_MAX
    res = stats.mannwhitneyu(g1, g2, alternative="two-sided", method="exact" if exacta else "asymptotic",
                             use_continuity=True)
    u1 = float(res.statistic)  # U of the first sample
    w = u1 + n1 * (n1 + 1) / 2
    notas = []
    p_min = 2 / math.comb(n1 + n2, n1)
    if exacta:
        notas.append("Sin empates y con menos de 50 datos: valor p exacto (todas las formas de repartir los rangos). "
                     "Minitab documenta la aproximación normal con corrección de continuidad, así que su valor p "
                     "puede diferir un poco en muestras pequeñas")
    else:
        motivo = (f"hay {empates} valores repetidos (empates)" if empates
                  else f"hay {n1 + n2} datos, 50 o más")
        notas.append(f"Valor p por aproximación normal con corrección de continuidad y de empates, porque {motivo}")
        if empates and min(n1, n2) < 8:
            notas.append("Con empates y menos de 8 datos en un grupo la aproximación normal es débil: "
                         "toma el valor p como orientación")
    aviso = _p_minimo_informado(p_min)
    if aviso:
        notas.append(aviso)
    return {"n1": n1, "n2": n2, "U": u1, "W": w, "p": float(res.pvalue), "p_minimo": p_min,
            "concluyente": p_min < ALFA, "empates": int(empates),
            "metodo": "exacto" if exacta else "aproximación normal", "notas": notas}


def kruskal_wallis(grupos) -> dict:
    """Kruskal-Wallis H test for k independent samples (H corrected for ties, chi-square p value)."""
    grupos = [np.asarray(g, dtype=float) for g in grupos]
    todos = np.concatenate(grupos)
    if np.ptp(todos) == 0:
        raise ValueError("todos los valores son iguales: no hay nada que ordenar")
    empates = len(todos) - len(np.unique(todos))
    res = stats.kruskal(*grupos)
    notas = ["Valor p por la distribución chi-cuadrada con k - 1 grados de libertad (aproximación): "
             "el script no calcula el valor p exacto"]
    if empates:
        notas.append(f"Hay {empates} valores repetidos (empates): H ya trae la corrección por empates")
    if any(len(g) < 5 for g in grupos):
        notas.append("Algún grupo tiene menos de 5 datos: la aproximación chi-cuadrada es débil con muestras "
                     "tan pequeñas, toma el valor p como orientación y junta más datos")
    return {"H": float(res.statistic), "gl": len(grupos) - 1, "p": float(res.pvalue), "empates": int(empates),
            "notas": notas}


def wilcoxon_pareado(d) -> dict | None:
    """Wilcoxon signed rank test on the differences d (two sided). None when every difference is zero."""
    d = np.asarray(d, dtype=float)
    ceros = int((d == 0).sum())
    d = d[d != 0]
    if len(d) == 0:
        return None
    empates = len(d) - len(np.unique(np.abs(d)))
    exacta = empates == 0 and len(d) <= N_EXACTO_MAX
    rangos = stats.rankdata(np.abs(d))
    # scipy gets only the nonzero differences, which is the "wilcox" way of treating zeros
    p = float(stats.wilcoxon(d, alternative="two-sided", method="exact" if exacta else "approx",
                             correction=True).pvalue)
    notas = []
    if ceros:
        notas.append(f"{ceros} diferencias iguales a 0 se descartaron antes de ordenar: no indican dirección. "
                     f"n efectivo = {len(d)}")
    p_min = 2 / 2 ** len(d)
    if exacta:
        notas.append("Sin empates en las diferencias y con 50 o menos: valor p exacto. Minitab documenta la "
                     "aproximación normal con corrección de continuidad, así que su valor p puede diferir un "
                     "poco en muestras pequeñas")
    else:
        motivo = (f"hay {empates} diferencias con el mismo valor absoluto (empates)" if empates
                  else f"hay {len(d)} diferencias, más de {N_EXACTO_MAX}")
        notas.append(f"Valor p por aproximación normal con corrección de continuidad y de empates, porque {motivo}")
        if empates and len(d) < 10:
            notas.append("Con empates y menos de 10 diferencias la aproximación normal es débil: "
                         "toma el valor p como orientación")
    aviso = _p_minimo_informado(p_min)
    if aviso:
        notas.append(aviso)
    return {"n_efectivo": len(d), "diferencias_cero": ceros, "W_mas": float(rangos[d > 0].sum()),
            "W_menos": float(rangos[d < 0].sum()), "p": p, "p_minimo": p_min,
            "concluyente": p_min < ALFA, "empates": int(empates),
            "metodo": "exacto" if exacta else "aproximación normal", "notas": notas}


def _grupos_numericos(df: pd.DataFrame, col: str, grupo: str) -> dict:
    """Numbers of col per level of grupo. Blank cells are reported; a level with no numbers is left out."""
    for nombre in (col, grupo):
        if nombre not in df.columns:
            sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    registrar_vacias(df, [grupo])
    todos = {str(k): numerico(v).dropna() for k, v in df.groupby(grupo)[col]}
    return {k: v for k, v in todos.items() if len(v)}


def mood_mediana(grupos: dict) -> dict:
    """Mood's median test for 2 or more independent samples. Each value counts as above the overall median
    when it is greater than it; values equal to the median count as not above, as Minitab does. The p value
    is Pearson's chi-square without continuity correction, the Minitab way. Raises ValueError when the test
    cannot run: every value equal, or no value above (or none at or below) the overall median."""
    nombres = list(grupos)
    datos = [np.asarray(grupos[n], dtype=float) for n in nombres]
    todos = np.concatenate(datos)
    if np.ptp(todos) == 0:
        raise ValueError("todos los valores son iguales: no hay nada que comparar")
    mediana = float(np.median(todos))
    arriba = np.array([int((g > mediana).sum()) for g in datos])
    abajo = np.array([len(g) for g in datos]) - arriba
    if arriba.sum() == 0 or abajo.sum() == 0:
        raise ValueError(f"ningún dato queda {'arriba' if arriba.sum() == 0 else 'en o abajo'} de la mediana global "
                         f"({mediana:.6g}): hay demasiados valores iguales a ella y la tabla de conteos queda con "
                         "una fila vacía")
    tabla = np.vstack([abajo, arriba])
    chi2, p, gl, esperados = stats.chi2_contingency(tabla, correction=False)
    notas = []
    chicos = int((esperados < 5).sum())
    if chicos:
        notas.append(f"{chicos} de {esperados.size} conteos esperados {'es menor' if chicos == 1 else 'son menores'} "
                     "que 5: la aproximación chi-cuadrada es débil, toma el valor p como orientación y junta más datos")
    empatados = int((todos == mediana).sum())
    if empatados:
        iguales = ("dato es igual a la mediana global y se cuenta" if empatados == 1
                   else "datos son iguales a la mediana global y se cuentan")
        notas.append(f"{empatados} {iguales} como 'en o abajo', igual que Minitab")
    return {"mediana_global": mediana, "nombres": nombres, "abajo": abajo.tolist(), "arriba": arriba.tolist(),
            "chi2": float(chi2), "gl": int(gl), "p": float(p), "notas": notas}


def sugerencia_no_parametrica(veredictos: list, comando: str, archivo: str, opciones: str) -> str | None:
    """Suggests the non parametric command when a normality verdict is "no normal" or "no concluyente"."""
    if any(normalidad_dudosa({"veredicto": v}) for v in veredictos):
        return ("La normalidad no está confirmada: no presentes el valor p paramétrico como definitivo. "
                f"Confirma con la prueba no paramétrica: sixsigma_stats.py {comando} {archivo} {opciones}")
    return None


def cmd_mann_whitney(a):
    grupos = _grupos_numericos(leer(a.archivo), a.col, a.grupo)
    if len(grupos) != 2:
        sys.exit(f"Error: --grupo debe tener exactamente 2 niveles con datos; tiene {list(grupos)}. "
                 "Usa 'kruskal' para 3 o más.")
    (n1, g1), (n2, g2) = grupos.items()
    try:
        m = mann_whitney(g1, g2)
    except ValueError as e:
        sys.exit(f"Error: {e}")
    p = m["p"]
    concluyente = m["concluyente"]
    return {"tipo": "Mann-Whitney (2 grupos independientes, bilateral)",
            "H0": "las dos distribuciones son iguales (las medianas son iguales si tienen la misma forma)",
            "grupos": {n1: {"n": m["n1"], "mediana": r(g1.median())},
                       n2: {"n": m["n2"], "mediana": r(g2.median())}},
            "diferencia_medianas": r(g1.median() - g2.median()),
            "estadistico": {"U": r(m["U"]), "W (suma de rangos del primer grupo)": r(m["W"])},
            "p": r_p(p), "metodo": m["metodo"], "empates": m["empates"],
            "decision": decision(p) if concluyente else decision_no_concluyente(p, m["p_minimo"]),
            "lectura": (f"No se puede concluir: con {m['n1'] + m['n2']} datos el menor valor p posible es "
                        f"{m['p_minimo']:.4g}, no menor que {ALFA}" if not concluyente else
                        f"Los grupos {n1} y {n2} difieren (medianas {r(g1.median())} y {r(g2.median())})."
                        if p < ALFA else
                        f"No hay evidencia de que los grupos {n1} y {n2} difieran (medianas {r(g1.median())} y "
                        f"{r(g2.median())})."),
            "notas": m["notas"],
            "supuestos": "Datos independientes. Para decir que comparas medianas, los dos grupos deben tener la "
                         "misma forma de distribución; si no, la prueba dice si un grupo tiende a dar valores "
                         "mayores que el otro",
            "normalidad_por_grupo": {n1: normalidad_supuesto(g1), n2: normalidad_supuesto(g2)},
            "fuente": "Hollander y Wolfe, Nonparametric Statistical Methods, sec. 4.1; Minitab, Mann-Whitney"}


def cmd_kruskal(a):
    grupos = _grupos_numericos(leer(a.archivo), a.col, a.grupo)
    if len(grupos) < 3:
        sys.exit(f"Error: --grupo debe tener 3 o más niveles con datos; tiene {list(grupos)}. "
                 "Con 2 niveles usa 'mann-whitney'.")
    try:
        k = kruskal_wallis(list(grupos.values()))
    except ValueError as e:
        sys.exit(f"Error: {e}")
    p = k["p"]
    return {"tipo": "Kruskal-Wallis (3 o más grupos independientes)",
            "H0": "todos los grupos tienen la misma distribución (las medianas son iguales si tienen la misma forma)",
            "grupos": {n: {"n": len(v), "mediana": r(v.median())} for n, v in grupos.items()},
            "estadistico": {"H (corregido por empates)": r(k["H"]), "gl": k["gl"]},
            "p": r_p(p), "metodo": "chi-cuadrada", "empates": k["empates"], "decision": decision(p),
            "lectura": ("Al menos un grupo difiere de los demás: compara las medianas de arriba. Kruskal-Wallis "
                        "no dice cuál grupo es distinto" if p < ALFA else
                        "No hay evidencia de que algún grupo difiera de los demás"),
            "notas": k["notas"],
            "supuestos": "Datos independientes y grupos con la misma forma de distribución para leerlo como "
                         "comparación de medianas",
            "normalidad_por_grupo": {n: normalidad_supuesto(v) for n, v in grupos.items()},
            "fuente": "Hollander y Wolfe, Nonparametric Statistical Methods, sec. 6.1; Minitab, Kruskal-Wallis"}


def cmd_mood(a):
    grupos = _grupos_numericos(leer(a.archivo), a.col, a.grupo)
    if len(grupos) < 2:
        sys.exit(f"Error: --grupo debe tener 2 o más niveles con datos; tiene {list(grupos)}.")
    try:
        m = mood_mediana(grupos)
    except ValueError as e:
        sys.exit(f"Error: {e}")
    p = m["p"]
    return {"tipo": f"Mediana de Mood ({len(grupos)} grupos independientes)",
            "H0": "todos los grupos tienen la misma mediana",
            "mediana_global": r(m["mediana_global"]),
            "grupos": {n: {"n": len(v), "mediana": r(v.median())} for n, v in grupos.items()},
            "tabla_conteos": {"columnas": m["nombres"],
                              "en_o_abajo_de_la_mediana_global": m["abajo"],
                              "arriba_de_la_mediana_global": m["arriba"]},
            "estadistico": {"chi2": r(m["chi2"]), "gl": m["gl"]},
            "p": r_p(p), "metodo": "chi-cuadrada de Pearson sin corrección de continuidad", "decision": decision(p),
            "lectura": ("Al menos un grupo tiene una mediana distinta de las demás: compara las medianas de "
                        "arriba. La prueba no dice cuál grupo es distinto" if p < ALFA else
                        "No hay evidencia de que alguna mediana sea distinta de las demás"),
            "notas": m["notas"],
            "supuestos": "Datos independientes. Usa solo cuántos datos quedan arriba y abajo de la mediana global, "
                         "así que resiste colas largas y valores extremos, pero tiene menos potencia que "
                         "Kruskal-Wallis cuando los datos no son tan sesgados",
            "normalidad_por_grupo": {n: normalidad_supuesto(v) for n, v in grupos.items()},
            "fuente": "Mood, Introduction to the Theory of Statistics, 1950; Minitab, Mood's median test"}


def cmd_wilcoxon(a):
    df = leer(a.archivo)
    for nombre in (a.antes, a.despues):
        if nombre not in df.columns:
            sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    df = df[[a.antes, a.despues]].apply(numerico).dropna()
    d = df[a.despues] - df[a.antes]
    w = wilcoxon_pareado(d.to_numpy())
    if w is None:
        sys.exit("Error: todas las diferencias son 0 (o no hay pares completos): no hay nada que ordenar")
    p = w["p"]
    concluyente = w["concluyente"]
    mediana = d.median()
    return {"tipo": "Wilcoxon de rangos con signo (pareada, bilateral)", "H0": "la mediana de las diferencias es 0",
            "n_pares": int(len(d)), "mediana_antes": r(df[a.antes].median()),
            "mediana_despues": r(df[a.despues].median()), "mediana_diferencias (después-antes)": r(mediana),
            "estadistico": {"W+ (suma de rangos de las diferencias positivas)": r(w["W_mas"]),
                            "W- (suma de rangos de las negativas)": r(w["W_menos"])},
            "n_efectivo": w["n_efectivo"], "p": r_p(p), "metodo": w["metodo"], "empates": w["empates"],
            "decision": decision(p) if concluyente else decision_no_concluyente(p, w["p_minimo"]),
            "lectura": (f"No se puede concluir: con {w['n_efectivo']} diferencias el menor valor p posible es "
                        f"{w['p_minimo']:.4g}, no menor que {ALFA}" if not concluyente else
                        f"El cambio es significativo: la mediana de las diferencias es {r(mediana)}."
                        if p < ALFA else
                        f"No hay evidencia de cambio (mediana de las diferencias {r(mediana)})."),
            "notas": w["notas"],
            "supuestos": "Pares independientes entre sí y diferencias con distribución simétrica alrededor de su "
                         "mediana; sin simetría el resultado es solo orientativo",
            "normalidad_diferencias": normalidad_supuesto(d),
            "fuente": "Hollander y Wolfe, Nonparametric Statistical Methods, sec. 3.1; Minitab, 1-Sample Wilcoxon"}


# ------------------------------------------------- tamaño de muestra y potencia
# Power of each test as a function of n, the smallest n that reaches the target power, and the
# achieved power for an existing n. Equal n per group, sigma known from a pilot or history.
# References:
# * t tests: exact power with the noncentral t, ncp = delta / (sigma * sqrt(1/n)) for one sample or
#   paired, and delta / (sigma * sqrt(2/n)) per group for two samples (Montgomery, Design and
#   Analysis of Experiments, 8th ed., sec. 2.4; Cohen 1988, ch. 2; Minitab, Methods and formulas
#   for Power and Sample Size for 1-Sample t and 2-Sample t).
# * One proportion and two proportions: normal approximation, pooled p under H0 for two samples
#   (Montgomery and Runger, Applied Statistics and Probability for Engineers, sec. 9-5 and 10-6;
#   Minitab, Methods and formulas for Power and Sample Size for 1 Proportion and 2 Proportions, which
#   use the same normal approximation). Minitab's 1 proportion hypothesis test is exact (binomial) by
#   default and has less power with small n, see conocimiento/guia-herramientas-estadisticas.md.
# * One way ANOVA: noncentral F with lambda = n * D^2 / (2 * sigma^2), D the largest difference
#   between two means, the least favorable case (Montgomery, DOE, sec. 3.7.1, Phi^2 = n D^2 / (2 a
#   sigma^2) and lambda = a * Phi^2; Minitab, Power and Sample Size for One-Way ANOVA).
# * Estimating a mean within a margin E: smallest n with t(1 - alpha/2, n - 1) * sigma / sqrt(n) <= E
#   (Minitab, Sample Size for Estimation, mean with sigma as a planning value).
N_MAXIMO = 10_000_000

PRUEBAS_MUESTRA = {
    "t1": "t de 1 muestra", "pareada": "t pareada (sigma = desviación de las diferencias)",
    "t2": "t de 2 muestras (n igual por grupo)", "prop1": "1 proporción (aproximación normal)",
    "prop2": "2 proporciones (aproximación normal)", "anova": "ANOVA de 1 factor (n igual por grupo)",
    "margen": "estimar una media con un margen de error",
}
# Options each test uses. Any other option given stops with an error, so it is never silently ignored.
# --alfa and --n apply to every test. ANOVA's F test has no direction, and the margin is two sided.
OPCIONES_MUESTRA = {
    "t1": ("diferencia", "sigma", "potencia", "unilateral"),
    "pareada": ("diferencia", "sigma", "potencia", "unilateral"),
    "t2": ("diferencia", "sigma", "potencia", "unilateral"),
    "prop1": ("p0", "p1", "potencia", "unilateral"),
    "prop2": ("p1", "p2", "potencia", "unilateral"),
    "anova": ("diferencia", "sigma", "grupos", "potencia"),
    "margen": ("sigma", "margen"),
}
POTENCIA_DEFECTO = 0.80


def _potencia_t(delta: float, sigma: float, n: int, alfa: float, unilateral: bool, dos_muestras: bool) -> float:
    gl = 2 * n - 2 if dos_muestras else n - 1
    ncp = delta / (sigma * math.sqrt((2 if dos_muestras else 1) / n))
    if unilateral:
        return _finita(stats.nct.sf(stats.t.ppf(1 - alfa, gl), gl, ncp))
    tc = stats.t.ppf(1 - alfa / 2, gl)
    # Opposite tail P(T(ncp) < -tc) computed as P(T(-ncp) > tc), the same value by the symmetry of the
    # noncentral t. SciPy's nct.cdf returns NaN deep in that tail (ncp above about 4.9 with alpha <= 0.01),
    # nct.sf with -ncp stays finite.
    lejos = stats.nct.sf(tc, gl, -ncp)
    return _finita(stats.nct.sf(tc, gl, ncp) + lejos)


def _finita(p) -> float:
    p = float(p)
    if not math.isfinite(p):
        sys.exit("Error: el cálculo de potencia no convergió con estos valores. Revisa la diferencia y la desviación.")
    return p


def _potencia_prop(s0: float, s1: float, d: float, alfa: float, unilateral: bool) -> float:
    # s0: standard error under H0, s1: under H1, d: |true difference|. Both tails when two sided.
    if unilateral:
        return float(stats.norm.cdf((d - stats.norm.ppf(1 - alfa) * s0) / s1))
    z = stats.norm.ppf(1 - alfa / 2)
    return float(stats.norm.cdf((d - z * s0) / s1) + stats.norm.cdf((-d - z * s0) / s1))


def _potencia_prop1(p0: float, p1: float, n: int, alfa: float, unilateral: bool) -> float:
    return _potencia_prop(math.sqrt(p0 * (1 - p0) / n), math.sqrt(p1 * (1 - p1) / n), abs(p1 - p0), alfa, unilateral)


def _potencia_prop2(p1: float, p2: float, n: int, alfa: float, unilateral: bool) -> float:
    pm = (p1 + p2) / 2
    s0 = math.sqrt(2 * pm * (1 - pm) / n)
    s1 = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)
    return _potencia_prop(s0, s1, abs(p1 - p2), alfa, unilateral)


def _potencia_anova(diferencia: float, sigma: float, k: int, n: int, alfa: float) -> float:
    gl1, gl2 = k - 1, k * (n - 1)
    lam = n * diferencia ** 2 / (2 * sigma ** 2)
    return _finita(stats.ncf.sf(stats.f.ppf(1 - alfa, gl1, gl2), gl1, gl2, lam))


def _margen_t(sigma: float, n: int, alfa: float) -> float:
    return float(stats.t.ppf(1 - alfa / 2, n - 1) * sigma / math.sqrt(n))


NO_ALCANZABLE = "Se necesitarían más de 10 millones de datos. Revisa la diferencia a detectar y la desviación."


def _menor_n(cumple, n_min: int) -> int | None:
    """Smallest integer n >= n_min where cumple(n) is true, or None above N_MAXIMO. cumple must be monotone."""
    if cumple(n_min):
        return n_min
    bajo, alto = n_min, n_min * 2
    while not cumple(alto):
        if alto >= N_MAXIMO:
            return None
        bajo, alto = alto, min(alto * 2, N_MAXIMO)
    while alto - bajo > 1:
        medio = (bajo + alto) // 2
        bajo, alto = (bajo, medio) if cumple(medio) else (medio, alto)
    return alto


def _validar_muestra(a) -> None:
    def falta(*nombres):
        faltan = [f"--{x}" for x in nombres if getattr(a, x) is None]
        if faltan:
            sys.exit(f"Error: la prueba '{a.prueba}' necesita {', '.join(faltan)}.")

    usadas = OPCIONES_MUESTRA[a.prueba]
    sobran = [f"--{x}" for x in ("diferencia", "sigma", "p0", "p1", "p2", "grupos", "margen", "potencia")
              if x not in usadas and getattr(a, x) is not None]
    if a.unilateral and "unilateral" not in usadas:
        sobran.append("--unilateral")
    if sobran:
        sys.exit(f"Error: {', '.join(sobran)} no aplica a la prueba '{a.prueba}'. Quítalo para que no parezca "
                 f"que se usó; esta prueba usa {', '.join('--' + x for x in usadas)}.")
    for nombre in ("diferencia", "sigma", "p0", "p1", "p2", "margen", "alfa", "potencia"):
        v = getattr(a, nombre)
        if v is not None and not math.isfinite(v):
            sys.exit(f"Error: --{nombre} debe ser un número finito, no {v}.")
    if a.potencia is None:
        a.potencia = POTENCIA_DEFECTO
    if not 0 < a.alfa < 1:
        sys.exit("Error: --alfa debe estar entre 0 y 1 (por ejemplo 0.05).")
    if not 0 < a.potencia < 1:
        sys.exit("Error: --potencia debe estar entre 0 y 1 (por ejemplo 0.80).")
    if a.prueba != "margen" and a.potencia <= a.alfa:
        sys.exit("Error: --potencia debe ser mayor que --alfa; lo usual es 0.80 o 0.90.")
    if a.n is not None and a.n < 2:
        sys.exit("Error: --n debe ser al menos 2.")
    if a.prueba in ("t1", "pareada", "t2", "anova"):
        falta("diferencia", "sigma")
    elif a.prueba == "prop1":
        falta("p0", "p1")
    elif a.prueba == "prop2":
        falta("p1", "p2")
    else:
        falta("margen", "sigma")
    if a.diferencia is not None and a.diferencia <= 0:
        sys.exit("Error: --diferencia debe ser mayor que 0 (es la diferencia mínima que importa detectar).")
    if a.sigma is not None and a.sigma <= 0:
        sys.exit("Error: --sigma debe ser mayor que 0 (usa la desviación estándar de un piloto o de datos históricos).")
    if a.margen is not None and a.margen <= 0:
        sys.exit("Error: --margen debe ser mayor que 0.")
    for nombre in ("p0", "p1", "p2"):
        v = getattr(a, nombre)
        if v is not None and not 0 < v < 1:
            sys.exit(f"Error: --{nombre} debe ser una proporción entre 0 y 1 (sin incluirlos), por ejemplo 0.05.")
    if a.prueba == "prop1" and a.p0 == a.p1:
        sys.exit("Error: --p0 y --p1 son iguales; no hay diferencia que detectar.")
    if a.prueba == "prop2" and a.p1 == a.p2:
        sys.exit("Error: --p1 y --p2 son iguales; no hay diferencia que detectar.")
    if a.prueba == "anova" and (a.grupos is None or a.grupos < 2):
        sys.exit("Error: la prueba 'anova' necesita --grupos con 2 o más niveles.")


def cmd_tamano_muestra(a):
    _validar_muestra(a)
    alfa, objetivo = a.alfa, a.potencia
    res: dict = {"tipo": f"tamaño de muestra y potencia: {PRUEBAS_MUESTRA[a.prueba]}", "alfa": alfa}

    if a.prueba == "margen":
        cumple = lambda n: _margen_t(a.sigma, n, alfa) <= a.margen
        n_req = _menor_n(cumple, 2)
        if n_req is None and a.n is None:
            sys.exit("Error: se necesitarían más de 10 millones de datos. Revisa la diferencia a detectar y la desviación.")
        res.update({"confianza": r(1 - alfa, 4), "sigma": a.sigma, "margen_deseado": a.margen, "n_requerido": n_req})
        texto = []
        if a.n is not None:
            res["con_n_actual"] = {"n": a.n, "margen_logrado": r(_margen_t(a.sigma, a.n, alfa)),
                                   "suficiente": bool(cumple(a.n))}
            texto.append(f"Con n = {a.n}, el margen logrado es ±{_margen_t(a.sigma, a.n, alfa):.4g}.")
        if n_req is None:
            res["nota_n_requerido"] = NO_ALCANZABLE
            texto.append(NO_ALCANZABLE)
        else:
            res["margen_logrado_con_n_requerido"] = r(_margen_t(a.sigma, n_req, alfa))
            texto.append(f"Con {n_req} datos, el intervalo de confianza del {100 * (1 - alfa):g} % para la media "
                         f"queda dentro de ±{a.margen} si la desviación real es cercana a {a.sigma}.")
        res["interpretacion"] = " ".join(texto)
        return res

    lado = "unilateral" if a.unilateral else "bilateral"
    if a.prueba in ("t1", "pareada", "t2"):
        dos = a.prueba == "t2"
        potencia = lambda n: _potencia_t(a.diferencia, a.sigma, n, alfa, a.unilateral, dos)
        res.update({"hipotesis": lado, "diferencia_a_detectar": a.diferencia, "sigma": a.sigma,
                    "d_de_Cohen (diferencia/sigma)": r(a.diferencia / a.sigma)})
        que = f"una diferencia de {a.diferencia}"
    elif a.prueba == "anova":
        potencia = lambda n: _potencia_anova(a.diferencia, a.sigma, a.grupos, n, alfa)
        res.update({"hipotesis": "bilateral (F)", "grupos": a.grupos, "diferencia_maxima_entre_medias": a.diferencia,
                    "sigma": a.sigma})
        que = f"una diferencia de {a.diferencia} entre la media más alta y la más baja"
    elif a.prueba == "prop1":
        potencia = lambda n: _potencia_prop1(a.p0, a.p1, n, alfa, a.unilateral)
        res.update({"hipotesis": lado, "p0 (referencia)": a.p0, "p1 (a detectar)": a.p1})
        que = f"un cambio de proporción de {a.p0} a {a.p1}"
    else:
        potencia = lambda n: _potencia_prop2(a.p1, a.p2, n, alfa, a.unilateral)
        res.update({"hipotesis": lado, "p1": a.p1, "p2": a.p2})
        que = f"una diferencia entre {a.p1} y {a.p2}"

    por_grupo = a.prueba in ("t2", "prop2", "anova")
    grupos = a.grupos if a.prueba == "anova" else 2 if por_grupo else 1
    etiqueta = "n_por_grupo" if por_grupo else "n"
    # The achieved power with --n is computed first, so it is reported even when n required is out of reach.
    p_actual = potencia(a.n) if a.n is not None else None
    n_req = _menor_n(lambda n: potencia(n) >= objetivo, 2)
    if n_req is None and a.n is None:
        sys.exit("Error: se necesitarían más de 10 millones de datos. Revisa la diferencia a detectar y la desviación.")
    res.update({"potencia_objetivo": objetivo, f"{etiqueta}_requerido": n_req})
    if n_req is None:
        res["nota_n_requerido"] = NO_ALCANZABLE
    else:
        res["potencia_lograda_con_n_requerido"] = r(potencia(n_req))
        if por_grupo:
            res["n_total_requerido"] = n_req * grupos
    if a.n is not None:
        res["con_n_actual"] = {etiqueta: a.n, "potencia_lograda": r(p_actual),
                               "suficiente": bool(p_actual >= objetivo)}
    if a.prueba in ("prop1", "prop2"):
        ps = [v for v in (a.p0, a.p1, a.p2) if v is not None]
        n_ref = n_req if n_req is not None else a.n
        if n_ref * min(min(ps), 1 - max(ps)) < 5:
            res["advertencia"] = ("n·p < 5: la aproximación normal es pobre con proporciones tan extremas; "
                                  "confirma con un método exacto (binomial).")
    sufijo = " por grupo" if por_grupo else ""
    texto = [NO_ALCANZABLE if n_req is None else
             f"Se necesitan {n_req} datos{sufijo} para detectar {que} con potencia {objetivo} y α = {alfa}."]
    if a.n is not None:
        texto.insert(0, f"Con n = {a.n}{sufijo}, la potencia para detectar {que} es {p_actual:.2f}." + (
            "" if p_actual >= objetivo else
            f" Es menor que {objetivo}: si la prueba no encuentra diferencia, puede ser solo falta de muestra."))
    res["interpretacion"] = " ".join(texto)
    return res


def categoria(valor):
    """A date or time used as a category becomes text, so it can be a JSON key and prints readably."""
    if pd.isna(valor) or not isinstance(valor, (datetime.date, datetime.time, datetime.timedelta)):
        return valor
    if isinstance(valor, datetime.datetime) and valor.time() == datetime.time():
        return valor.date().isoformat()
    return str(valor)


def cmd_chi2(a):
    df = leer(a.archivo)
    exigir_columnas(df, a.fila, a.columna)
    registrar_vacias(df, [a.fila, a.columna])  # crosstab drops a row with an empty cell without a word
    tabla = pd.crosstab(df[a.fila].map(categoria), df[a.columna].map(categoria))
    chi, p, gl, esperados = stats.chi2_contingency(tabla)
    res = {"tipo": "chi-cuadrada de independencia", "H0": f"'{a.fila}' y '{a.columna}' son independientes",
           "tabla_observada": tabla.to_dict(), "chi2": r(chi), "gl": int(gl), "p": r_p(p), "decision": decision(p)}
    if (esperados < 5).any():
        res["advertencia"] = "Hay frecuencias esperadas < 5; el resultado puede no ser confiable."
    return res


# ------------------------------------------------------ pruebas de proporciones
# One and two proportion tests with a confidence interval. This is NOT a copy of Minitab's Stat > Basic
# Statistics > 1 Proportion and 2 Proportions: results can differ from Minitab and no comparison with
# Minitab was done. Minitab's 2 proportion z uses separate p estimates by default (pooled only as an
# option for a hypothesized difference of 0) and its default exact method for 1 proportion is adjusted
# Blaker (Clopper-Pearson for one sided alternatives). Here:
# * 1 proportion, normal: z = (p_hat - p0) / sqrt(p0 (1 - p0) / n) (Montgomery and Runger, Applied
#   Statistics and Probability for Engineers, sec. 9-5). Interval p_hat +- z sqrt(p_hat (1 - p_hat) / n)
#   (Wald, textbook form).
# * 1 proportion, exact: binomial p value (scipy.stats.binomtest; two sided as the sum of the
#   probabilities that are not larger than the observed one) and the Clopper-Pearson interval, also for
#   the two sided case (not Minitab's default adjusted Blaker).
# * 2 proportions, normal: z = (p1 - p2) / sqrt(p (1 - p) (1/n1 + 1/n2)) with the pooled p under H0, as in
#   the textbook, and the interval for p1 - p2 with the unpooled standard error
#   sqrt(p1 q1 / n1 + p2 q2 / n2) (Montgomery and Runger, sec. 10-6).
# * 2 proportions, Fisher: exact p value of the 2x2 table (scipy.stats.fisher_exact, two sided rule of
#   scipy). The normal interval for p1 - p2 is shown next to it.
# * Conditions of the normal approximation: expected successes and failures of at least 5 (Montgomery
#   and Runger, sec. 9-5 and 10-6). The interval needs 5 observed successes and 5 observed failures.
# No continuity correction.
ALTERNATIVAS_PROP = {"distinto": "two-sided", "menor": "less", "mayor": "greater"}
METODOS_PROP = {1: ("exacto", "normal"), 2: ("fisher", "normal")}
PROP_MIN_ESPERADO = 5


def _ic_normal_prop(estimado: float, ee: float, alfa: float, alternativa: str) -> tuple[float, float]:
    """Wald interval or one sided bound: estimado +- z * ee, with z at alfa/2 (two sided) or alfa."""
    z = float(stats.norm.isf(alfa / 2 if alternativa == "distinto" else alfa))
    bajo = -math.inf if alternativa == "menor" else estimado - z * ee
    alto = math.inf if alternativa == "mayor" else estimado + z * ee
    return bajo, alto


def _p_normal(z: float, alternativa: str) -> float:
    if alternativa == "mayor":
        return float(stats.norm.sf(z))
    if alternativa == "menor":
        return float(stats.norm.cdf(z))
    return float(2 * stats.norm.sf(abs(z)))


def _texto_ic(bajo: float, alto: float, conf: float, limitar: bool) -> dict:
    """Interval for the output. limitar keeps a proportion inside [0, 1]; a difference is not clipped."""
    if limitar:
        bajo, alto = (max(bajo, 0.0) if math.isfinite(bajo) else bajo), (min(alto, 1.0) if math.isfinite(alto) else alto)
    return {"nivel_confianza": r(conf, 4), "inferior": r(bajo, 6) if math.isfinite(bajo) else None,
            "superior": r(alto, 6) if math.isfinite(alto) else None}


def _texto_alt(alternativa: str, izq: str, der: str) -> str:
    return {"distinto": f"{izq} ≠ {der}", "menor": f"{izq} < {der}", "mayor": f"{izq} > {der}"}[alternativa]


def _lectura_p(p: float, alfa: float, afirmacion: str) -> str:
    if p < alfa:
        return f"p = {p:.4g} < {alfa}: hay evidencia de que {afirmacion}."
    return (f"p = {p:.4g} ≥ {alfa}: no hay evidencia suficiente para afirmar que {afirmacion}. "
            "Eso no prueba que sean iguales; con pocos datos la prueba tiene poca potencia (ver tamano-muestra).")


def prueba_1_proporcion(x: int, n: int, p0: float, alfa: float, alternativa: str, metodo: str | None) -> dict:
    """Test of one proportion against p0. metodo None picks the normal approximation when n p0 and
    n (1 - p0) are at least 5 and the exact binomial test otherwise."""
    esperados = (n * p0, n * (1 - p0))
    cumple = min(esperados) >= PROP_MIN_ESPERADO
    if metodo is None:
        metodo = "normal" if cumple else "exacto"
        motivo = ("n·p0 y n·(1-p0) son al menos 5, la aproximación normal es adecuada" if cumple else
                  "n·p0 o n·(1-p0) es menor que 5, la aproximación normal no es confiable: se usó el método exacto")
    else:
        motivo = "método elegido con --metodo"
    p_hat = x / n
    avisos = []
    if metodo == "exacto":
        prueba = stats.binomtest(x, n, p0, alternative=ALTERNATIVAS_PROP[alternativa])
        ci = prueba.proportion_ci(confidence_level=1 - alfa, method="exact")
        p, estadistico, nombre = float(prueba.pvalue), None, "binomial exacta"
        bajo = 0.0 if alternativa == "menor" else ci.low  # a one sided interval has one bound, the other is 0 or 1
        alto = 1.0 if alternativa == "mayor" else ci.high
        nombre_ic = "Clopper-Pearson (exacto)"
    else:
        z = (p_hat - p0) / math.sqrt(p0 * (1 - p0) / n)
        p, estadistico, nombre = _p_normal(z, alternativa), z, "z de 1 proporción (aproximación normal)"
        bajo, alto = _ic_normal_prop(p_hat, math.sqrt(p_hat * (1 - p_hat) / n), alfa, alternativa)
        nombre_ic = "normal (Wald)"
        if not cumple:
            avisos.append(f"Aproximación normal con n·p0 = {esperados[0]:.3g} y n·(1-p0) = {esperados[1]:.3g}: "
                          "alguno es menor que 5 y el valor p puede ser inexacto. Usa --metodo exacto.")
        if min(x, n - x) < PROP_MIN_ESPERADO:
            avisos.append(f"El intervalo normal tiene {x} éxitos y {n - x} fallos observados: con menos de 5 "
                          "de cualquiera no es confiable. Usa --metodo exacto.")
    afirmacion = ("la proporción del proceso difiere del objetivo" if alternativa == "distinto"
                  else f"la proporción del proceso es {alternativa} que el objetivo")
    res = {"tipo": "prueba de 1 proporción", "metodo": nombre, "motivo_metodo": motivo,
           "H0": f"proporción = {p0}", "alternativa": _texto_alt(alternativa, "proporción", f"{p0}"),
           "n": n, "eventos": x, "proporcion_muestral": r(p_hat, 6), "proporcion_objetivo": p0,
           "metodo_intervalo": nombre_ic,
           "intervalo_confianza": _texto_ic(bajo, alto, 1 - alfa, True),
           "estadistico_z": r(estadistico, 4), "p": r_p(p, alfa), "decision": decision(p, alfa)}
    if avisos:
        res["advertencias"] = avisos
    res["interpretacion"] = (f"Con {x} de {n} ({p_hat:.1%}) frente a {p0:.1%}, prueba {nombre}: "
                             + _lectura_p(p, alfa, afirmacion)
                             + " Mira el intervalo de confianza: dice cuánto puede valer la proporción real.")
    return res


def prueba_2_proporciones(x1: int, n1: int, x2: int, n2: int, alfa: float, alternativa: str,
                          metodo: str | None, nombres: tuple[str, str] = ("1", "2")) -> dict:
    """Test of two proportions. metodo None picks the normal approximation when the four expected counts
    of the 2x2 table (with the pooled p) are at least 5 and Fisher's exact test otherwise."""
    p1, p2 = x1 / n1, x2 / n2
    agrupada = (x1 + x2) / (n1 + n2)
    esperados = [n * q for n in (n1, n2) for q in (agrupada, 1 - agrupada)]
    cumple = min(esperados) >= PROP_MIN_ESPERADO
    if metodo is None:
        metodo = "normal" if cumple else "fisher"
        motivo = ("las 4 frecuencias esperadas son al menos 5, la aproximación normal es adecuada" if cumple else
                  "alguna frecuencia esperada es menor que 5, la aproximación normal no es confiable: se usó Fisher")
    else:
        motivo = "método elegido con --metodo"
    avisos = []
    odds = None
    if metodo == "fisher":
        odds, p = stats.fisher_exact([[x1, n1 - x1], [x2, n2 - x2]], alternative=ALTERNATIVAS_PROP[alternativa])
        p, estadistico, nombre = float(p), None, "exacta de Fisher"
    else:
        if agrupada in (0.0, 1.0):
            sys.exit("Error: no hay éxitos o no hay fallos en ninguno de los dos grupos, así que la prueba z no "
                     "se puede calcular. Usa --metodo fisher.")
        z = (p1 - p2) / math.sqrt(agrupada * (1 - agrupada) * (1 / n1 + 1 / n2))
        p, estadistico, nombre = _p_normal(z, alternativa), z, "z de 2 proporciones (aproximación normal)"
        if not cumple:
            avisos.append(f"Aproximación normal con frecuencias esperadas desde {min(esperados):.3g}: alguna es "
                          "menor que 5 y el valor p puede ser inexacto. Usa --metodo fisher.")
        elif min(x1, n1 - x1, x2, n2 - x2) < PROP_MIN_ESPERADO:
            # The rule of 5 expected holds (a group sits at the limit) but a group has fewer than 5 observed:
            # the z p value can still be optimistic. Example 2/10 vs 8/10: z gives 0.0073, Fisher 0.0230.
            avisos.append("Algún grupo tiene menos de 5 éxitos o 5 fallos observados aunque se cumpla la regla de "
                          "5 esperados: el valor p de z puede ser optimista. Confírmalo con --metodo fisher.")
    ee = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    bajo, alto = _ic_normal_prop(p1 - p2, ee, alfa, alternativa)
    # Without variation (0 events or only events in both groups) the Wald standard error is 0 and the interval
    # would collapse to a zero width [0, 0]: it is not estimable and is shown as such.
    ic_estimable = ee > 0
    if min(x1, n1 - x1, x2, n2 - x2) < PROP_MIN_ESPERADO:
        avisos.append("El intervalo de la diferencia es normal (Wald) y algún grupo tiene menos de 5 "
                      "éxitos o 5 fallos observados: no es confiable. Con pocos datos apóyate en el valor p de Fisher (--metodo fisher).")
    g1, g2 = nombres
    afirmacion = ("las proporciones son distintas" if alternativa == "distinto"
                  else f"la proporción de {g1} es {alternativa} que la de {g2}")
    res = {"tipo": "prueba de 2 proporciones", "metodo": nombre, "motivo_metodo": motivo,
           "H0": f"proporción({g1}) = proporción({g2})",
           "alternativa": _texto_alt(alternativa, f"proporción({g1})", f"proporción({g2})"),
           "grupos": {g1: {"n": n1, "eventos": x1, "proporcion": r(p1, 6)},
                      g2: {"n": n2, "eventos": x2, "proporcion": r(p2, 6)}},
           "diferencia": r(p1 - p2, 6), "metodo_intervalo": "normal (Wald, error estándar no agrupado)",
           "intervalo_confianza_diferencia": (_texto_ic(bajo, alto, 1 - alfa, False) if ic_estimable else
                                              {"nivel_confianza": r(1 - alfa, 4), "inferior": None, "superior": None,
                                               "nota": "no estimable: no hay variación dentro de cada grupo"}),
           "estadistico_z": r(estadistico, 4), "p": r_p(p, alfa), "decision": decision(p, alfa)}
    if odds is not None:
        res["razon_de_momios"] = r(odds, 4) if math.isfinite(odds) else "no definida o infinita"
    if avisos:
        res["advertencias"] = avisos
    res["interpretacion"] = (f"{g1}: {x1} de {n1} ({p1:.1%}); {g2}: {x2} de {n2} ({p2:.1%}), prueba {nombre}: "
                             + _lectura_p(p, alfa, afirmacion)
                             + " El intervalo de la diferencia dice cuánto puede valer: ¿esa diferencia importa al negocio?")
    return res


def _entero_no_negativo(v, nombre: str) -> int:
    if v is None or not math.isfinite(v) or int(v) != v or v < 0:
        sys.exit(f"Error: {nombre} debe ser un entero mayor o igual a 0.")
    return int(v)


def _conteos_archivo(a) -> tuple:
    """Successes and sample size of one column of results, or of each of the 2 groups of another column."""
    df = leer(a.archivo)
    usadas = [a.col, *([a.grupo] if a.grupo else [])]
    for c in usadas:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    registrar_vacias(df, usadas)  # blank cells are dropped and reported, never counted as failures
    df = df[usadas].dropna()
    resultado = df[a.col].map(etiqueta)
    niveles = sorted(resultado.unique())
    exito = etiqueta(a.exito)
    if len(niveles) > 2:
        sys.exit(f"Error: '{a.col}' tiene más de 2 valores distintos ({niveles[:10]}). Una proporción necesita "
                 "dos resultados, por ejemplo 1 y 0 o Defectuoso y Bueno. Revisa mayúsculas y espacios (por ejemplo "
                 "'SI' y 'si' cuentan como valores distintos) y corrige los datos antes de contar.")
    if exito not in niveles:
        sys.exit(f"Error: --exito '{exito}' no aparece en '{a.col}'. Valores encontrados: {niveles}.")
    es_exito = resultado == exito
    if not a.grupo:
        return int(es_exito.sum()), int(len(es_exito)), None
    grupo = df[a.grupo].map(etiqueta)
    if grupo.nunique() != 2:
        sys.exit(f"Error: '{a.grupo}' debe tener exactamente 2 grupos; tiene {sorted(grupo.unique())}.")
    g1, g2 = sorted(grupo.unique())
    return (int(es_exito[grupo == g1].sum()), int((grupo == g1).sum()),
            (int(es_exito[grupo == g2].sum()), int((grupo == g2).sum()), (g1, g2)))


def cmd_prueba_proporciones(a):
    if not 0 < a.alfa < 1:
        sys.exit("Error: --alfa debe estar entre 0 y 1 (por ejemplo 0.05).")
    desde_archivo = a.archivo is not None
    if desde_archivo == (a.eventos is not None):
        sys.exit("Error: da un archivo con --col y --exito, o los conteos con --eventos y --n (uno de los dos).")
    nombres = ("1", "2")
    x2 = n2 = None
    if desde_archivo:
        if not a.col or a.exito is None:
            sys.exit("Error: con un archivo usa --col (columna de resultados) y --exito (el valor que cuenta "
                     "como evento, por ejemplo el defecto).")
        if any(v is not None for v in (a.n, a.eventos2, a.n2)):
            sys.exit("Error: --n, --eventos2 y --n2 son para conteos; con un archivo no aplican.")
        x1, n1, segundo = _conteos_archivo(a)
        if segundo:
            x2, n2, nombres = segundo
    else:
        if a.col or a.exito is not None or a.grupo:
            sys.exit("Error: --col, --exito y --grupo son para un archivo; con conteos no aplican.")
        x1, n1 = _entero_no_negativo(a.eventos, "--eventos"), _entero_no_negativo(a.n, "--n")
        if a.eventos2 is not None or a.n2 is not None:
            x2, n2 = _entero_no_negativo(a.eventos2, "--eventos2"), _entero_no_negativo(a.n2, "--n2")
    dos = x2 is not None
    if dos and a.p0 is not None:
        sys.exit("Error: --p0 es el objetivo de la prueba de 1 proporción y no aplica a 2 grupos.")
    if not dos and a.p0 is None:
        sys.exit("Error: la prueba de 1 proporción necesita --p0 (el objetivo). Para comparar 2 proporciones "
                 "da un segundo grupo (--grupo, o --eventos2 y --n2).")
    for nombre, x, n in (("el grupo 1", x1, n1), ("el grupo 2", x2, n2)) if dos else (("la muestra", x1, n1),):
        if n < 1:
            sys.exit(f"Error: {nombre} no tiene datos (n = {n}).")
        if x > n:
            sys.exit(f"Error: {nombre} tiene más eventos ({x}) que datos ({n}).")
    permitidos = METODOS_PROP[2 if dos else 1]
    if a.metodo is not None and a.metodo not in permitidos:
        sys.exit(f"Error: --metodo {a.metodo} no aplica a {'2 proporciones' if dos else '1 proporción'}. "
                 f"Usa {' o '.join(permitidos)}.")
    if not dos:
        if not (math.isfinite(a.p0) and 0 < a.p0 < 1):
            sys.exit("Error: --p0 debe ser una proporción entre 0 y 1 (sin incluirlos), por ejemplo 0.05.")
        return prueba_1_proporcion(x1, n1, a.p0, a.alfa, a.alternativa, a.metodo)
    return prueba_2_proporciones(x1, n1, x2, n2, a.alfa, a.alternativa, a.metodo, nombres)


# ------------------------------------------------- pruebas de un parámetro
# References:
# * One sample Z, sigma known: z = (mean - mu0) / (sigma / sqrt(n)) (Montgomery and Runger, Applied
#   Statistics and Probability for Engineers, sec. 9-2).
# * One variance: chi2 = (n - 1) s^2 / sigma0^2 with n - 1 degrees of freedom and the chi-square interval
#   (same book, sec. 9-4 and 8-3). Two sided p = 2 * min(lower tail, upper tail). Both assume normal data.
#   Minitab also reports Bonett's method, which the script does not have.
# * Sign test: exact binomial with p = 0.5 on the values that differ from the target (same book, sec. 9-9).

def _exigir_finito(v, nombre: str, positivo: bool = False) -> None:
    if v is not None and (not math.isfinite(v) or (positivo and v <= 0)):
        sys.exit(f"Error: {nombre} debe ser un número{' mayor que 0' if positivo else ''}.")


def _validar_un_parametro(a, resumidos: tuple[str, ...]) -> None:
    """A test of one parameter takes a file with --col or the summarized data, never a mix of both."""
    if not 0 < a.alfa < 1:
        sys.exit("Error: --alfa debe estar entre 0 y 1 (por ejemplo 0.05).")
    dados = [o for o in resumidos if getattr(a, o) is not None]
    opciones = ", ".join(f"--{o}" for o in resumidos)
    if a.archivo is not None:
        if not a.col:
            sys.exit("Error: con un archivo usa --col (la columna de mediciones).")
        if dados:
            sys.exit(f"Error: {opciones} son para datos resumidos; con un archivo no aplican.")
    elif a.col:
        sys.exit("Error: --col es para un archivo; falta el archivo.")
    elif not dados:
        sys.exit(f"Error: da un archivo con --col, o los datos resumidos ({opciones}).")


def _exigir_calculo(*valores: float) -> None:
    """Values so large that the arithmetic overflows: the test did not run and there is no verdict."""
    if not all(math.isfinite(v) for v in valores):
        sys.exit("Error: no se pudo calcular la prueba: revisa que los datos no tengan valores fuera de escala.")


def _n_resumido(a, minimo: int) -> int:
    n = _entero_no_negativo(a.n, "--n")
    if not minimo <= n <= N_MAXIMO:
        sys.exit(f"Error: esta prueba necesita --n entre {minimo} y {N_MAXIMO}.")
    return n


def cmd_prueba_z(a):
    _validar_un_parametro(a, ("n", "media"))
    _exigir_finito(a.objetivo, "--objetivo")
    _exigir_finito(a.sigma, "--sigma", positivo=True)
    _exigir_finito(a.media, "--media")
    avisos = []
    x = None
    if a.archivo is not None:
        x = columna(leer(a.archivo), a.col, minimo=1)
        n, media = int(len(x)), float(x.mean())
        if n > 1 and sin_variacion(x, x):
            avisos.append(f"Todos los valores de '{a.col}' son iguales: revisa que sea la columna de mediciones "
                          "y la resolución del instrumento.")
    else:
        if a.media is None:
            sys.exit("Error: con datos resumidos da --n y --media.")
        n, media = _n_resumido(a, 1), a.media
    ee = a.sigma / math.sqrt(n)
    z = (media - a.objetivo) / ee
    _exigir_calculo(media, ee, z)
    p = _p_normal(z, a.alternativa)
    bajo, alto = _ic_normal_prop(media, ee, a.alfa, a.alternativa)
    afirmacion = ("la media difiere del objetivo" if a.alternativa == "distinto"
                  else f"la media es {a.alternativa} que el objetivo")
    res = {"tipo": "Z de 1 muestra (sigma conocida)", "H0": f"media = {a.objetivo}",
           "alternativa": _texto_alt(a.alternativa, "media", f"{a.objetivo}"),
           "n": n, "media": r_sig(media, 10), "sigma_conocida": a.sigma, "error_estandar": r_sig(ee),
           "intervalo_confianza_media": {"nivel_confianza": r_sig(1 - a.alfa, 10), "inferior": r_sig(bajo, 10),
                                         "superior": r_sig(alto, 10)},
           "estadistico_z": r(z), "p": r_p(p, a.alfa), "decision": decision(p, a.alfa),
           "supuestos": "Sigma del proceso conocida (histórica, no la de esta muestra) y datos normales o una "
                        "muestra grande. Si sigma sale de estos datos, usa prueba-t --objetivo.",
           "interpretacion": _lectura_p(p, a.alfa, afirmacion)}
    if x is not None:
        if n > 1:
            res["desv_muestral"] = r_sig(float(x.std()))
        res["normalidad"] = normalidad_supuesto(x)
    if avisos:
        res["advertencias"] = avisos
    return res


def cmd_prueba_varianza(a):
    _validar_un_parametro(a, ("n", "desv", "varianza"))
    _exigir_finito(a.objetivo, "--objetivo", positivo=True)
    _exigir_finito(a.desv, "--desv", positivo=True)
    _exigir_finito(a.varianza, "--varianza", positivo=True)
    x = None
    if a.archivo is not None:
        x = columna(leer(a.archivo), a.col)
        if sin_variacion(x, x):
            sys.exit(f"Error: todos los valores de '{a.col}' son iguales: no hay variación y la prueba de una "
                     "varianza no se puede calcular. Revisa la columna y la resolución del instrumento.")
        n, s2 = int(len(x)), float(x.var())
    else:
        if a.desv is None and a.varianza is None:
            sys.exit("Error: con datos resumidos da --n y además --desv o --varianza de la muestra.")
        n, s2 = _n_resumido(a, 2), a.varianza if a.varianza is not None else a.desv * a.desv
    var0 = a.objetivo * a.objetivo if a.escala == "desv" else a.objetivo
    if var0 == 0 or s2 == 0:  # a tiny deviation squared underflows
        _exigir_calculo(math.nan)
    gl = n - 1
    chi2 = gl * s2 / var0
    _exigir_calculo(s2, var0, chi2)
    abajo, arriba = float(stats.chi2.cdf(chi2, gl)), float(stats.chi2.sf(chi2, gl))
    p = {"menor": abajo, "mayor": arriba, "distinto": min(1.0, 2 * min(abajo, arriba))}[a.alternativa]
    cola = a.alfa / 2 if a.alternativa == "distinto" else a.alfa
    q_alto, q_bajo = float(stats.chi2.isf(cola, gl)), float(stats.chi2.ppf(cola, gl))
    if a.alternativa != "mayor" and q_bajo == 0:  # an alpha so small that the quantile underflows
        sys.exit("Error: --alfa es demasiado pequeño para calcular el intervalo. Usa un valor como 0.05 o 0.01.")
    bajo = None if a.alternativa == "menor" else gl * s2 / q_alto
    alto = None if a.alternativa == "mayor" else gl * s2 / q_bajo
    if alto is not None and not math.isfinite(alto):
        sys.exit("Error: --alfa es demasiado pequeño para calcular el intervalo. Usa un valor como 0.05 o 0.01.")
    nombre = "desviación estándar" if a.escala == "desv" else "varianza"
    afirmacion = (f"la {nombre} difiere del objetivo" if a.alternativa == "distinto"
                  else f"la {nombre} es {a.alternativa} que el objetivo")
    raiz = lambda v: None if v is None else r_sig(math.sqrt(v))
    res = {"tipo": "prueba de 1 varianza (chi-cuadrada)", "H0": f"{nombre} = {a.objetivo}",
           "alternativa": _texto_alt(a.alternativa, nombre, f"{a.objetivo}"), "n": n,
           "desv_muestral": r_sig(math.sqrt(s2), 10), "varianza_muestral": r_sig(s2, 10), "gl": gl,
           "estadistico_chi2": r(chi2), "p": r_p(p, a.alfa), "decision": decision(p, a.alfa),
           "intervalo_confianza_desv": {"nivel_confianza": r_sig(1 - a.alfa, 10), "inferior": raiz(bajo),
                                        "superior": raiz(alto)},
           "intervalo_confianza_varianza": {"nivel_confianza": r_sig(1 - a.alfa, 10), "inferior": r_sig(bajo),
                                            "superior": r_sig(alto)},
           "supuestos": "Datos normales. La prueba y el intervalo chi-cuadrada son muy sensibles a que no lo sean, "
                        "también con muestras grandes.",
           "interpretacion": _lectura_p(p, a.alfa, afirmacion)}
    if x is None:
        res["advertencias"] = ["Con datos resumidos no se puede revisar la normalidad: confírmala con los datos."]
    else:
        res["normalidad"] = normalidad_supuesto(x)
        if res["normalidad"].get("veredicto") != "normal":
            res["advertencias"] = ["La normalidad no está verificada en estos datos: el valor p y el intervalo "
                                   "no son confiables como definitivos."]
    return res


def cmd_prueba_signo(a):
    if not 0 < a.alfa < 1:
        sys.exit("Error: --alfa debe estar entre 0 y 1 (por ejemplo 0.05).")
    _exigir_finito(a.objetivo, "--objetivo")
    x = columna(leer(a.archivo), a.col, minimo=1)
    abajo, arriba = int((x < a.objetivo).sum()), int((x > a.objetivo).sum())
    n = abajo + arriba
    if n == 0:
        sys.exit(f"Error: todos los valores de '{a.col}' son iguales a {a.objetivo}: no queda ninguno para la "
                 "prueba del signo.")
    p = float(stats.binomtest(arriba, n, 0.5, alternative=ALTERNATIVAS_PROP[a.alternativa]).pvalue)
    p_min = min(1.0, (2 if a.alternativa == "distinto" else 1) * 0.5 ** n)
    afirmacion = ("la mediana difiere del objetivo" if a.alternativa == "distinto"
                  else f"la mediana es {a.alternativa} que el objetivo")
    concluyente = p_min < a.alfa
    res = {"tipo": "prueba del signo de 1 muestra", "metodo": "binomial exacta con p = 0.5",
           "H0": f"mediana = {a.objetivo}", "alternativa": _texto_alt(a.alternativa, "mediana", f"{a.objetivo}"),
           "n": int(len(x)), "mediana": r_sig(float(x.median()), 10),
           "conteos": {"debajo": abajo, "iguales": int(len(x)) - n, "arriba": arriba}, "n_efectivo": n,
           "p": r_p(p, a.alfa),
           "decision": decision(p, a.alfa) if concluyente else decision_no_concluyente(p, p_min, a.alfa),
           "interpretacion": (_lectura_p(p, a.alfa, afirmacion) if concluyente else
                              f"No se puede concluir: con {n} valor(es) distinto(s) del objetivo el menor valor p "
                              f"posible es {p_min:.4g}, no menor que {a.alfa}."),
           "supuestos": "Observaciones independientes. No supone normalidad ni simetría, y tiene menos potencia "
                        "que la prueba t o que Wilcoxon cuando sus supuestos se cumplen."}
    return res


def cmd_regresion(a):
    """Least squares regression. The fit is made with x and y centered at their means and then brought back
    to the original scale. With large x that vary little (x = 100000001 to 100000012) the raw design matrix
    is singular for the solver and the result is false (slope 0, R2 0, p nan); the centered one is not. The
    slopes, R2, F and residuals are the same in both, and the intercept and its standard error are
    recovered exactly: b0 = mean(y) + b0_c - sum(b_j mean(x_j)), with variance c'Cov c, c = (1, -mean(x))."""
    import statsmodels.api as sm
    df = leer(a.archivo)
    exigir_columnas(df, a.y, *a.x)
    df = df[[a.y, *a.x]].apply(numerico).dropna()
    n, k = len(df), len(a.x)
    if n <= k + 1:
        sys.exit(f"Error: hay {n} datos completos y el modelo tiene {k + 1} coeficientes: se necesitan más datos "
                 "que coeficientes para ajustar la regresión y probarla.")
    medias_x, media_y = df[a.x].mean(), float(df[a.y].mean())
    xc = df[a.x] - medias_x
    # max == min and not "centered values are 0": the mean of seven 23.45 is not exactly 23.45 in floating
    # point, so the centered column holds noise and the solver fails.
    sin_variacion = [c for c in a.x if float(df[c].max()) == float(df[c].min())]
    if sin_variacion or float(df[a.y].max()) == float(df[a.y].min()):
        quien = ", ".join(f"'{c}'" for c in sin_variacion) if sin_variacion else f"'{a.y}'"
        sys.exit(f"Error: {quien} tiene todos los valores iguales: sin variación no se puede ajustar la regresión.")
    # Collinear X: the singular values of the scaled matrix [1, xc / std]. A column that is a combination of the
    # others leaves a singular value at the rounding noise of the data, which grows with abs(x) / std (Celsius
    # near 1000 and its Fahrenheit column leave noise of 1e-13, far above machine precision).
    escalada = np.column_stack([np.ones(n), (xc / xc.std()).to_numpy(dtype=float)])
    sv = np.linalg.svd(escalada, compute_uv=False)
    ruido = float((df[a.x].abs().max() / df[a.x].std()).max()) * np.finfo(float).eps
    if sv[-1] / sv[0] <= max(1e-10, 100 * ruido):
        sys.exit("Error: las columnas X son colineales (una es combinación de las otras) y el modelo no se puede "
                 "ajustar. Quita una de las X repetidas o que dependen de otras.")
    centrado = sm.OLS(df[a.y] - media_y, sm.add_constant(xc, has_constant="add")).fit()
    pendientes = centrado.params[a.x]
    b0 = media_y + float(centrado.params["const"]) - float((medias_x * pendientes).sum())
    c = np.concatenate([[1.0], -medias_x.to_numpy(dtype=float)])
    # Standard error of b0 from the pseudo inverse of the design (var = scale |c' P|^2), which keeps its
    # precision with nearly collinear X better than c' Cov c.
    v = c @ np.asarray(centrado.model.pinv_wexog)
    ee0 = math.sqrt(max(float(centrado.scale) * float(v @ v), 0.0))
    # Residuals that are only rounding. With a large base and small steps (y = 1000 + 0.001 a) the rounding of
    # y itself is far above a share of its spread, so there is also a floor of 64 steps of the largest y. It is
    # the criterion of normalidad_residuos, so both outputs agree on what a perfect fit is.
    piso = 64 * float(np.spacing(float(df[a.y].abs().max())))
    perfecto = float(centrado.resid.abs().max()) <= max(1e-9 * float((df[a.y] - media_y).abs().max()), piso)
    if perfecto:
        # A perfect fit has no error to build a t from, and the intercept of the centered fit is rounding noise.
        # The intercept is different from 0 only when it is clearly away from 0 (x = 1, 2, 3 and y = 2, 4, 6 give 0).
        p0 = 0.0 if abs(b0) > 1e-9 * max(float(df[a.y].abs().max()), 1e-300) else 1.0
    else:
        p0 = float(2 * stats.t.sf(abs(b0 / ee0), centrado.df_resid)) if ee0 > 0 else 0.0
    if perfecto:
        # Same for the slopes: their t is noise over noise (a zero slope came out significant, or nan). An X
        # counts when its part of y, slope times spread of x, is clearly away from 0.
        p_x = {c_: 0.0 if abs(float(pendientes[c_])) * float(df[c_].std()) > max(1e-9 * float(df[a.y].std()), piso) else 1.0
               for c_ in a.x}
    else:
        p_x = {c_: float(centrado.pvalues[c_]) for c_ in a.x}
    terminos = [("const", b0, p0), *[(c_, float(pendientes[c_]), p_x[c_]) for c_ in a.x]]
    valores = [v for _, cf, pv in terminos for v in (cf, pv)] + [centrado.rsquared, centrado.rsquared_adj,
                                                                   centrado.f_pvalue]
    if not all(math.isfinite(v) for v in valores):
        sys.exit("Error: la regresión no se pudo ajustar con estos datos (el resultado no es un número). "
                 "Revisa que las X varíen y no sean colineales, y que no haya valores fuera de escala.")
    coef = [{"termino": t, "coef": r(cf), "p": r_p(pv), "significativo": bool(pv < ALFA)} for t, cf, pv in terminos]
    res = {"tipo": "regresión lineal (mínimos cuadrados)", "n": int(centrado.nobs),
           "ecuacion": f"{a.y} = " + " + ".join(f"{r(cf)}·{t}" if t != "const" else f"{r(cf)}" for t, cf, _ in terminos),
           "R2": r(centrado.rsquared), "R2_ajustado": r(centrado.rsquared_adj), "p_modelo": r_p(centrado.f_pvalue),
           "coeficientes": coef, "normalidad_residuos": normalidad_residuos(centrado.resid.values, df[a.y].values)["conclusion"]}
    if len(a.x) == 1:
        rr, pr = stats.pearsonr(df[a.x[0]], df[a.y])
        res["correlacion_pearson"] = {"r": r(rr), "p": r_p(pr)}
    return res


# ---------------------------------------------------- Binary logistic regression
# References:
# * Maximum likelihood logit, Wald tests and likelihood ratio test: Hosmer, Lemeshow and Sturdivant,
#   Applied Logistic Regression, 3rd ed., chapters 1 to 3. Fitted with statsmodels.
# * Separation (no finite estimates exist): Albert and Anderson, Biometrika 71(1), 1984, pp. 1-10; found
#   here with the linear program of Konis (2007).
# * Fewer than 10 events of the rarer result per variable: Peduzzi et al., J. Clin. Epidemiol. 49(12), 1996.
EVENTOS_POR_VARIABLE = 10
VIF_ALTO = 5


def _hay_separacion(diseno: np.ndarray, es_exito: np.ndarray) -> bool:
    """True when some line through the X leaves every success on one side and every failure on the other,
    ties on the line allowed (complete or quasi complete separation)."""
    from scipy import optimize
    con_signo = diseno * np.where(es_exito, 1.0, -1.0)[:, None]
    mejor = optimize.linprog(-con_signo.sum(axis=0), A_ub=-con_signo, b_ub=np.zeros(len(con_signo)),
                             bounds=[(-1, 1)] * diseno.shape[1], method="highs")
    return bool(mejor.success and -mejor.fun > 1e-6)


def _momios(x: float) -> float | None:
    """exp(x) with 4 significant figures, or more so that a ratio different from 1 never reads as 1.
    None when it is too large or too small to be a number worth showing (never 0)."""
    if abs(x) >= 700:
        return None
    valor, cifras = math.exp(x), 4
    while cifras < 15 and x != 0 and float(f"{valor:.{cifras}g}") == 1:
        cifras += 1
    return float(f"{valor:.{cifras}g}")


def _lectura_momios(x: str, exito: str, b: float, bajo: float, alto: float, desv: float, p_rv: float) -> str:
    """The likelihood ratio p decides whether there is evidence. The Wald interval fails when the effect is very
    strong (Hauck and Donner, JASA 72, 1977), so a disagreement is said and not hidden."""
    hay_rv, hay_wald = p_rv < ALFA, not bajo <= 0 <= alto
    if not hay_rv and not hay_wald:
        return (f"'{x}': sin evidencia de que cambie las posibilidades de '{exito}' (p de razón de verosimilitud "
                f"{r_p(p_rv)} y el intervalo de la razón de momios incluye 1)")
    if hay_rv != hay_wald:
        quien = "sí" if hay_rv else "no"
        return (f"'{x}': las dos pruebas no coinciden: la de razón de verosimilitud (p {r_p(p_rv)}) {quien} da "
                "evidencia y el intervalo de Wald dice lo contrario. Manda la de razón de verosimilitud; no "
                "confíes en el tamaño de la razón de momios ni en su intervalo. Pasa con efectos muy fuertes o "
                "pocos datos: junta más")
    efecto = "suben" if b > 0 else "bajan"
    inicio = f"'{x}': las posibilidades (momios) de '{exito}' {efecto} cuando sube, con las otras X fijas"
    por_unidad = _momios(b)
    if por_unidad is not None and 0.001 <= por_unidad <= 1000 and abs(b) >= 0.01:
        detalle = f"por cada unidad más se multiplican por {por_unidad}"
    else:
        por_desv = _momios(b * desv)
        cuanto = por_desv if por_desv is not None else "un número fuera de escala"
        detalle = (f"la unidad de la X no da un número legible; por cada desviación estándar más ({r_sig(desv, 3)}) "
                   f"se multiplican por {cuanto}. Conviene cambiar la unidad de la X")
    return f"{inicio}: {detalle}. Momios no es lo mismo que probabilidad"


def cmd_regresion_logistica(a):
    import warnings

    import statsmodels.api as sm
    if len(set(a.x)) < len(a.x) or a.y in a.x:
        sys.exit("Error: --x repite una columna o incluye la de --y.")
    df = leer(a.archivo)
    exigir_columnas(df, a.y, *a.x)
    registrar_vacias(df, [a.y])
    datos = df[a.x].apply(numerico)
    datos[a.y] = df[a.y].map(etiqueta, na_action="ignore")
    sin_numeros = [c for c in a.x if datos[c].notna().sum() == 0]
    if sin_numeros:
        sys.exit(f"Error: {', '.join(repr(c) for c in sin_numeros)} no tiene números. Las X deben ser numéricas; "
                 f"para una X con categorías usa chi2 o prueba-proporciones.{detalle_ignoradas()}")
    datos = datos.dropna()
    n, k = len(datos), len(a.x)
    niveles = sorted(datos[a.y].unique())
    if len(niveles) != 2:
        sys.exit(f"Error: '{a.y}' debe tener exactamente 2 resultados distintos y tiene {len(niveles)} "
                 f"({niveles[:10]}). Revisa mayúsculas y espacios.{detalle_ignoradas()}")
    if a.exito is None and niveles != ["0", "1"]:
        sys.exit(f"Error: indica con --exito cuál resultado se modela, por ejemplo el defecto. Valores: {niveles}.")
    exito = "1" if a.exito is None else etiqueta(a.exito)
    if exito not in niveles:
        sys.exit(f"Error: --exito '{exito}' no aparece en '{a.y}'. Valores encontrados: {niveles}.")
    es_exito = (datos[a.y] == exito).to_numpy()
    if n <= k + 1:
        sys.exit(f"Error: hay {n} datos completos y el modelo tiene {k + 1} coeficientes: se necesitan más datos.")
    x = datos[a.x].astype(float)
    constantes = [c for c in a.x if float(x[c].max()) == float(x[c].min())]
    if constantes:
        sys.exit(f"Error: {', '.join(repr(c) for c in constantes)} tiene todos los valores iguales: sin "
                 "variación no se puede ajustar el modelo.")
    # Fitted on standardized X and brought back: large values that vary little do not break the solver
    medias, desv = x.mean().to_numpy(), x.std().to_numpy()
    z = (x.to_numpy() - medias) / desv
    diseno = np.column_stack([np.ones(n), z])
    sv = np.linalg.svd(diseno, compute_uv=False)
    ruido = float(np.max(x.abs().max().to_numpy() / desv)) * np.finfo(float).eps
    if sv[-1] / sv[0] <= max(1e-10, 100 * ruido):
        sys.exit("Error: las columnas X son colineales (una es combinación de las otras) y el modelo no se puede "
                 "ajustar. Quita una.")
    if _hay_separacion(diseno, es_exito):
        sys.exit("Error: hay separación: las X separan los dos resultados sin error (o casi, con empates solo en "
                 "la frontera). La regresión logística no tiene coeficientes finitos en ese caso. Mira los datos: "
                 "puede ser una causa muy fuerte, una X que se midió después del resultado o pocos datos. Junta "
                 "más datos cerca de la frontera.")
    no_converge = "Error: el modelo no convergió con estos datos. Revisa valores atípicos y junta más datos."

    def ajustar(matriz):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = sm.Logit(es_exito.astype(float), matriz).fit(method="newton", maxiter=100, disp=0)
                if not m.mle_retvals["converged"] or not np.isfinite(m.cov_params()).all():
                    sys.exit(no_converge)
        except np.linalg.LinAlgError:
            sys.exit(no_converge)
        return m

    modelo = ajustar(diseno)
    # Likelihood ratio test of each X: the model against the same model without it
    p_rv = [float(stats.chi2.sf(max(2 * (modelo.llf - ajustar(np.delete(diseno, j, axis=1)).llf), 0), 1))
            for j in range(1, k + 1)]
    # Back to the original scale: b_j = bz_j / s_j and b0 = bz0 - sum(bz_j m_j / s_j)
    cambio = np.diag(np.concatenate([[1.0], 1 / desv]))
    cambio[0, 1:] = -medias / desv
    coefs = cambio @ modelo.params
    errores = np.sqrt(np.diag(cambio @ modelo.cov_params() @ cambio.T))
    critico = float(stats.norm.ppf(1 - ALFA / 2))
    coeficientes, momios, lecturas, dudosas = [], [], [], []
    for j, (nombre, b, ee) in enumerate(zip(["const", *a.x], coefs, errores)):
        valor_p = float(2 * stats.norm.sf(abs(b / ee)))
        fila = {"termino": nombre, "coef": r_sig(float(b), 10), "error_estandar": r_sig(float(ee)),
                "z": r(b / ee), "p": r_p(valor_p)}
        if nombre == "const":
            fila["significativo"] = bool(valor_p < ALFA)
        else:
            rv, s = p_rv[j - 1], float(desv[j - 1])
            fila["p_razon_de_verosimilitud"] = r_p(rv)
            fila["significativo"] = bool(rv < ALFA)
            bajo, alto = float(b - critico * ee), float(b + critico * ee)
            momios.append({"variable": nombre, "razon_de_momios": _momios(float(b)), "ic95_bajo": _momios(bajo),
                           "ic95_alto": _momios(alto), "desviacion_estandar_de_x": r_sig(s, 4),
                           "razon_de_momios_por_desviacion_estandar": _momios(float(b) * s)})
            lecturas.append(_lectura_momios(nombre, exito, float(b), bajo, alto, s, rv))
            if (rv < ALFA) != (not bajo <= 0 <= alto):
                dudosas.append(f"'{nombre}'")
        coeficientes.append(fila)

    predicho = modelo.predict(diseno) >= 0.5
    vp, fn = int((es_exito & predicho).sum()), int((es_exito & ~predicho).sum())
    fp, vn = int((~es_exito & predicho).sum()), int((~es_exito & ~predicho).sum())
    eventos = int(es_exito.sum())

    avisos = []
    if dudosas:
        avisos.append(f"La prueba de Wald y la de razón de verosimilitud no coinciden en {', '.join(dudosas)}: usa "
                      "la de razón de verosimilitud y no confíes en el intervalo.")
    menos_frecuente = min(eventos, n - eventos)
    if menos_frecuente < EVENTOS_POR_VARIABLE * k:
        avisos.append(f"Pocos eventos por variable: el resultado menos frecuente aparece {menos_frecuente} veces y "
                      f"hay {k} X. Con menos de {EVENTOS_POR_VARIABLE} por variable los coeficientes y los "
                      "intervalos no son confiables.")
    if k > 1:
        vif = np.diag(np.linalg.inv(np.corrcoef(z, rowvar=False)))
        altas = [f"'{c}' (VIF {v:.3g})" for c, v in zip(a.x, vif) if v > VIF_ALTO]
        if altas:
            avisos.append(f"Variables colineales: {', '.join(altas)}. Sus coeficientes son inestables y no se "
                          "pueden leer por separado.")

    ecuacion = f"{r_sig(float(coefs[0]), 10)}" + "".join(f" + {r_sig(float(b), 10)}·{c}" for c, b in zip(a.x, coefs[1:]))
    res = {"tipo": "regresión logística binaria", "n": n, "evento_modelado": f"{a.y} = {exito}", "eventos": eventos,
           "ecuacion": f"ln(p / (1 - p)) = {ecuacion}",
           "p_modelo": r_p(float(modelo.llr_pvalue)), "chi2_razon_de_verosimilitud": r(modelo.llr),
           "pseudo_R2_McFadden": r(modelo.prsquared), "log_verosimilitud": r(modelo.llf),
           "coeficientes": coeficientes, "razones_de_momios": momios, "lectura": lecturas,
           "tabla_de_clasificacion": {
               "corte": 0.5, "evento_predicho_evento": vp, "evento_predicho_no_evento": fn,
               "no_evento_predicho_evento": fp, "no_evento_predicho_no_evento": vn,
               "aciertos_pct": r(100 * (vp + vn) / n, 1), "sensibilidad_pct": r(100 * vp / eventos, 1),
               "especificidad_pct": r(100 * vn / (n - eventos), 1),
               "aciertos_sin_modelo_pct": r(100 * max(eventos, n - eventos) / n, 1)}}
    if avisos:
        res["advertencias"] = avisos
    return res


# --------------------------------------------- Correlation (Pearson and Spearman)
# References:
# * Pearson: t test of r = 0 and Fisher z interval, as scipy.stats.pearsonr.
# * Spearman: exact permutation p up to 9 rows, as the t approximation of scipy is far off there
#   (rho = 1 with 4 rows gives p = 0 instead of 2/4! = 0.083). Fisher z interval with the standard error sqrt((1 + rho^2 / 2) / (n - 3))
#   (Bonett and Wright, Psychometrika 65(1), 2000, pp. 23-28).
SPEARMAN_EXACTO_HASTA = 9  # 9! = 362 880 orderings; from 10 rows on the t approximation of scipy is used


@lru_cache(maxsize=None)
def _permutaciones(n: int) -> np.ndarray:
    return np.array(list(itertools.permutations(range(n))), dtype=np.int8)


def _spearman_p_exacto(x: pd.Series, y: pd.Series) -> float:
    """Two sided permutation p of Spearman's rho: share of the orderings of the ranks of y whose |rho|
    is at least the observed one. With ties the ranks are the average ones."""
    cx = stats.rankdata(x) - (len(x) + 1) / 2
    cy = stats.rankdata(y) - (len(y) + 1) / 2
    sumas = cy[_permutaciones(len(x))] @ cx
    return float(np.mean(np.abs(sumas) >= abs(float(cx @ cy)) - 1e-9))


def _intervalo_fisher(coef: float, n: int, varianza: float) -> list[float] | None:
    """Confidence interval of a correlation through Fisher's z. None with 3 pairs or fewer."""
    if n <= 3:
        return None
    if abs(coef) >= 1:
        return [r(coef), r(coef)]
    z = math.atanh(coef)
    margen = float(stats.norm.ppf(1 - ALFA / 2)) * math.sqrt(varianza / (n - 3))
    return [r(math.tanh(z - margen)), r(math.tanh(z + margen))]


def _correlacion_par(x: pd.Series, y: pd.Series) -> dict:
    n = len(x)
    # Rounding can leave a perfect correlation a hair outside [-1, 1]
    rp, pp = (float(v) for v in stats.pearsonr(x, y))
    rs, ps = (float(v) for v in stats.spearmanr(x, y))
    rp, rs = max(-1.0, min(1.0, rp)), max(-1.0, min(1.0, rs))
    exacto = n <= SPEARMAN_EXACTO_HASTA
    if exacto:
        ps = _spearman_p_exacto(x, y)
    si_p, si_s = pp < ALFA, ps < ALFA
    # Smallest two sided p a rank test can give with n rows without ties: 2 / n!
    if 2 / math.factorial(min(n, 20)) >= ALFA:
        lectura = f"No se puede concluir con {n} filas: Spearman no puede bajar de p = {ALFA}. Junta más datos"
    elif si_p and si_s and rp * rs > 0:
        sentido = "cuando una sube, la otra tiende a " + ("subir" if rp > 0 else "bajar")
        lectura = (f"Hay correlación: {sentido}. Mira la gráfica antes de concluir, porque una curva o un dato "
                   "atípico también pueden dar este resultado. Significativo no es lo mismo que importante: "
                   "revisa r2")
    elif (si_p or si_s) and exacto:
        lectura = (f"No se puede concluir: con {n} filas solo una de las dos pruebas baja de p = {ALFA}. "
                   "Junta más datos y mira la gráfica")
    elif si_p or si_s:
        lectura = ("Pearson y Spearman no coinciden: revisa la gráfica en busca de datos atípicos o de una "
                   "relación curva antes de concluir")
    else:
        lectura = ("Sin evidencia de correlación lineal ni monótona. Eso no descarta una relación de otra forma, "
                   "por ejemplo una curva con máximo: revisa la gráfica")
    # The interval of Spearman covers much less than 95 % with few rows, and is empty of meaning at |rho| = 1
    ic_s = None if exacto or abs(rs) >= 1 else _intervalo_fisher(rs, n, 1 + rs ** 2 / 2)
    return {"pearson_r": r(rp), "r2": r(rp ** 2), "pearson_ic95": _intervalo_fisher(rp, n, 1.0),
            "pearson_p": r_p(pp), "spearman_rho": r(rs), "spearman_ic95": ic_s, "spearman_p": r_p(ps),
            "spearman_p_metodo": "exacto por permutaciones" if exacto else "aproximación t",
            "lectura": lectura}


def _grafica_correlacion(df: pd.DataFrame, ruta: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cols = list(df.columns)
    # A column name with $ signs is text, not a formula
    with plt.rc_context({"text.parse_math": False}):
        if len(cols) == 2:
            fig, ax = plt.subplots(figsize=(6, 5))
            ax.scatter(df[cols[0]], df[cols[1]], s=20)
            ax.set_xlabel(cols[0]); ax.set_ylabel(cols[1])
            ax.set_title(f"Dispersión: {cols[1]} contra {cols[0]}")
        else:
            k = len(cols)
            fig, ejes = plt.subplots(k, k, figsize=(2.4 * k, 2.4 * k), squeeze=False)
            for i, fila in enumerate(cols):
                for j, columna in enumerate(cols):
                    ax = ejes[i][j]
                    if i == j:
                        ax.hist(df[columna])
                    else:
                        ax.scatter(df[columna], df[fila], s=8)
                    if i == k - 1:
                        ax.set_xlabel(columna)
                    if j == 0:
                        ax.set_ylabel(fila)
        try:
            fig.tight_layout(); fig.savefig(ruta, dpi=120)
        finally:
            plt.close(fig)


def _centrar(s: pd.Series) -> pd.Series:
    """Subtracts a middle value of the column. A correlation does not change, and the variation of columns
    with a huge offset (timestamps) or with one huge value is not lost to rounding."""
    s = s.astype(int) if s.dtype == bool else s  # TRUE/FALSE columns cannot be subtracted
    return s - s.sort_values().iloc[len(s) // 2]


def cmd_correlacion(a):
    cols = list(a.col)
    if len(cols) < 2:
        sys.exit("Error: da al menos 2 columnas en --col")
    if len(set(cols)) < len(cols):
        sys.exit("Error: --col repite una columna")
    if a.grafica and len(cols) > 8:
        sys.exit("Error: la gráfica admite hasta 8 columnas")
    df = leer(a.archivo)
    exigir_columnas(df, *cols)
    # Rows with a gap in any of the columns are left out, so every pair uses the same rows
    df = df[cols].apply(numerico).dropna()
    n = len(df)
    if n < 3:
        sys.exit(f"Error: se necesitan al menos 3 filas completas y hay {n}.{detalle_ignoradas()}")
    for c in cols:
        if df[c].max() == df[c].min():
            sys.exit(f"Error: la columna '{c}' no varía y no se puede correlacionar.{detalle_ignoradas()}")
    calculo = df.apply(_centrar)
    pares = [{"x": x, "y": y, **_correlacion_par(calculo[x], calculo[y])} for x, y in itertools.combinations(cols, 2)]
    res = {"tipo": "correlación de Pearson y Spearman", "n": n, "pares": pares}
    if len(cols) > 2:
        for nombre, metodo in (("matriz_pearson", "pearson"), ("matriz_spearman", "spearman")):
            m = calculo.corr(method=metodo)
            res[nombre] = {f: {c: r(m.loc[f, c]) for c in cols} for f in cols}
    avisos = []
    if n < 10:
        avisos.append("Con menos de 10 filas el resultado es muy incierto: no se da el intervalo de Spearman"
                      + (" ni el de Pearson" if n <= 3 else ""))
    if len(pares) > 1:
        avisos.append(f"Se probaron {len(pares)} pares sin corregir el valor p: alguno puede salir significativo "
                      "por azar. Una fila con un hueco en cualquier columna se quita de todos los pares")
    if n >= 10 and any(abs(p["spearman_rho"]) == 1 for p in pares):
        avisos.append("Con |rho| = 1 no se da el intervalo de Spearman, y su valor p aparece como 0 por la "
                      "aproximación")
    if avisos:
        res["avisos"] = avisos
    res["nota"] = ("Correlación no es causa: para afirmar que una X cambia la Y hace falta un experimento o "
                   "evidencia del proceso. El valor p y el intervalo de Pearson suponen datos normales")
    if a.grafica:
        ruta = a.grafica if Path(a.grafica).suffix else f"{a.grafica}.png"
        try:
            _grafica_correlacion(df, ruta)
            res["grafica"] = ruta
        except (OSError, ValueError) as e:
            res["grafica_error"] = f"No se pudo guardar la gráfica en '{ruta}': revisa la carpeta y la extensión ({e})"
    return res


# --------------------------------------------- DOE factorial completo 2^k
# Two level full factorial designs: generation of the run sheet and analysis of the results.
# References:
# * Effects, coefficients and sums of squares of a 2^k design: effect = contrast / (n 2^(k-1)),
#   coefficient = effect / 2, SS = contrast^2 / (n 2^k) = N_f * coefficient^2 (Montgomery, Design
#   and Analysis of Experiments, 8th ed., sec. 6.2 to 6.4, eq. 6.22 and 6.23).
# * Center points: the model keeps the intercept at the mean of the factorial runs and adds a
#   center point indicator; SS_curvature = n_F n_C (ybar_F - ybar_C)^2 / (n_F + n_C) with 1 df
#   (Montgomery, sec. 6.8; Minitab, Analyze Factorial Design, "Curvature" row).
# * Pure error and lack of fit: SS_PE pools the variation inside each repeated design point
#   (Montgomery, sec. 11.4.1; NIST/SEMATECH e-Handbook 4.4.4.3).
# * Unreplicated designs without error df: Lenth's pseudo standard error, s0 = 1.5 median|c|,
#   PSE = 1.5 median{|c| : |c| < 2.5 s0}, ME = t(0.975, m/3) PSE and
#   SME = t((1 + 0.95^(1/m)) / 2, m/3) PSE (Lenth, Technometrics 31(4), 1989, pp. 469-473;
#   Montgomery, sec. 6.5). Minitab uses the same PSE in its Pareto chart of effects.
# * Worked examples used in the tests: NIST/SEMATECH e-Handbook of Statistical Methods,
#   sec. 5.4.7.1 (ceramic strength 2^5) and sec. 5.5.9 (defective springs 2^3, Box and Bisgaard
#   1987), https://www.itl.nist.gov/div898/handbook/pri/section4/pri471.htm and
#   https://www.itl.nist.gov/div898/handbook/pri/section5/pri59.htm; Montgomery, Example 6.1
#   (plasma etch 2^3 with 2 replicates).
DOE_K_MAX = 7  # 128 runs per replicate; beyond this a fractional design is the usual choice
DOE_TOL = 1e-9


def _doe_terminos(factores: list[str], orden: int) -> list[tuple[int, ...]]:
    """Main effects and interactions up to `orden`, in the usual order (A, B, AB, ...)."""
    from itertools import combinations
    return [c for o in range(1, orden + 1) for c in combinations(range(len(factores)), o)]


def _doe_nombre(factores: list[str], termino: tuple[int, ...]) -> str:
    return "*".join(factores[i] for i in termino)


DOE_RESERVADOS = ("Constante", "PtCentral", "OrdenEstandar", "OrdenCorrida", "Bloque")


def _doe_sig(x, cifras: int = 4) -> float | None:
    """Rounds to 4 decimals, or to 4 significant figures when the value is below 1: a 3e-7 effect
    stays 3e-7 instead of rounding to 0.0, and 94402.5625 keeps its decimals."""
    if x is None or not math.isfinite(x):
        return None
    x = float(x)
    if x == 0:
        return 0.0
    decimales = max(cifras, cifras - 1 - math.floor(math.log10(abs(x))))
    return round(x, decimales) + 0.0  # "+ 0.0" turns -0.0 into 0.0


def _doe_validar_nombres(factores: list[str], y: str) -> None:
    if len(set(factores)) != len(factores):
        sys.exit("Error: hay factores repetidos en --factores; cada factor debe aparecer una sola vez.")
    if y in factores:
        sys.exit(f"Error: la respuesta '{y}' no puede ser también un factor.")
    for nombre in (*factores, y):
        if nombre in DOE_RESERVADOS or "*" in nombre:
            sys.exit(f"Error: el nombre '{nombre}' no se puede usar. Los nombres reservados son "
                     f"{', '.join(DOE_RESERVADOS)} y no puede llevar '*'. Elige otro nombre.")


def _doe_validar_k(k: int) -> None:
    if k < 2:
        sys.exit("Error: un DOE factorial necesita al menos 2 factores. Con 1 factor usa 'prueba-t' o 'anova'.")
    if k > DOE_K_MAX:
        sys.exit(f"Error: {k} factores dan {2 ** k} corridas por réplica. El máximo es {DOE_K_MAX} factores; "
                 "con más factores usa un diseño fraccionado o un tamizado previo.")


def cmd_doe_diseno(a):
    bloques = getattr(a, "bloques", 1)
    factores = a.factores
    _doe_validar_k(len(factores))
    _doe_validar_nombres(factores, a.y)
    if a.replicas < 1 or a.centros < 0:
        sys.exit("Error: --replicas debe ser ≥ 1 y --centros ≥ 0.")
    if bloques < 1:
        sys.exit("Error: --bloques debe ser ≥ 1.")
    if bloques > 1 and (a.replicas % bloques or a.centros % bloques):
        sys.exit(f"Error: con --bloques {bloques} cada bloque lleva réplicas completas del diseño: --replicas "
                 f"({a.replicas}) y --centros ({a.centros}) deben ser múltiplos de --bloques. Con 1 réplica por "
                 "bloque faltante el bloque quedaría confundido con una interacción y no se podría separar.")
    salida_csv = Path(a.salida)
    if salida_csv.suffix.lower() not in (".csv", ".xlsx"):
        sys.exit(f"Error: --salida debe terminar en .csv o .xlsx, no en '{salida_csv.suffix}'.")
    if salida_csv.exists():
        sys.exit(f"Error: '{salida_csv}' ya existe. Elige otro nombre para no borrar datos capturados.")
    k = len(factores)
    # Standard (Yates) order: the first factor alternates fastest.
    base = [[1 if (i >> j) & 1 else -1 for j in range(k)] for i in range(2 ** k)]
    # With blocks, each block holds whole replicates (and its share of the center points): the block is then
    # orthogonal to every effect. Blocks run one after the other and the order is random inside each block.
    por_bloque = [fila for _ in range(a.replicas // bloques) for fila in base] + [[0] * k] * (a.centros // bloques)
    filas = por_bloque * bloques if bloques > 1 else [fila for _ in range(a.replicas) for fila in base] + [[0] * k] * a.centros
    df = pd.DataFrame(filas, columns=factores)
    df.insert(0, "OrdenEstandar", np.arange(1, len(df) + 1))
    # Without --semilla a seed is drawn and reported, so the random order can be reproduced.
    semilla = a.semilla if a.semilla is not None else int(np.random.SeedSequence().entropy % 2 ** 32)
    rng = np.random.default_rng(semilla)
    if bloques > 1:
        m = len(por_bloque)
        df.insert(1, "OrdenCorrida", np.concatenate([rng.permutation(m) + 1 + i * m for i in range(bloques)]))
        df.insert(2, "Bloque", np.repeat(np.arange(1, bloques + 1), m))
    else:
        df.insert(1, "OrdenCorrida", rng.permutation(len(df)) + 1)
    df[a.y] = np.nan
    df = df.sort_values("OrdenCorrida")
    salida_csv.parent.mkdir(parents=True, exist_ok=True)
    if salida_csv.suffix.lower() == ".xlsx":
        df.to_excel(salida_csv, index=False)  # openpyxl; leer() reads it back
    else:
        df.to_csv(salida_csv, index=False)
    res = {"tipo": f"diseño factorial completo 2^{k}", "factores": factores, "replicas": a.replicas,
           "puntos_centrales": a.centros, "corridas": int(len(df)), "semilla": semilla, "archivo": str(salida_csv),
           "instrucciones": f"Corre el experimento en el orden de 'OrdenCorrida' y anota la respuesta en '{a.y}'. "
                            "-1 es el nivel bajo, +1 el alto y 0 el punto central de cada factor."}
    if bloques > 1:
        res["bloques"] = bloques
        res["instrucciones"] += (f" La columna 'Bloque' marca los {bloques} bloques: se corren uno tras otro, cada uno "
                                 f"con {a.replicas // bloques} réplica(s) completa(s), y el orden es aleatorio dentro de "
                                 "cada bloque. Al analizar usa --bloque Bloque.")
    return res


def _doe_codificar(df: pd.DataFrame, factores: list[str]) -> tuple[pd.DataFrame, dict]:
    """Codes each factor to -1, 0, +1 with (x - middle) / half range. Already coded columns stay the same."""
    codigos, conversion = pd.DataFrame(index=df.index), {}
    for f in factores:
        x = numerico(df[f], avisar=False)
        if x.isna().any():
            sys.exit(f"Error: el factor '{f}' tiene celdas vacías o no numéricas. Usa -1 y +1 (y 0 para puntos "
                     "centrales) o los valores numéricos de los niveles.")
        bajo, alto = float(x.min()), float(x.max())
        if alto - bajo <= DOE_TOL:
            sys.exit(f"Error: el factor '{f}' tiene un solo nivel; un factor del DOE necesita dos.")
        c = (x - (bajo + alto) / 2) / ((alto - bajo) / 2)
        redondo = c.round()
        if not (np.abs(c - redondo) < 1e-6).all():
            sys.exit(f"Error: el factor '{f}' tiene niveles que no son bajo, alto o el punto medio exacto "
                     f"({sorted(x.unique().tolist())}). Un DOE de 2 niveles solo admite esos tres valores.")
        codigos[f] = redondo.astype(int)
        if not (math.isclose(bajo, -1) and math.isclose(alto, 1)):
            conversion[f] = {"-1": bajo, "+1": alto}
    return codigos, conversion


def _doe_lenth(efectos: np.ndarray, alfa: float) -> dict:
    m = len(efectos)
    c = np.abs(efectos)
    s0 = 1.5 * np.median(c)
    pse = 1.5 * np.median(c[c < 2.5 * s0]) if (c < 2.5 * s0).any() else 0.0
    if pse <= 0:
        return {"PSE": 0.0, "ME": None, "SME": None}
    d = m / 3
    me = stats.t.ppf(1 - alfa / 2, d) * pse
    sme = stats.t.ppf((1 + (1 - alfa) ** (1 / m)) / 2, d) * pse
    return {"PSE": pse, "ME": me, "SME": sme, "gl": d}


def _doe_bloque(df: pd.DataFrame, nombre: str) -> tuple[pd.Series, pd.DataFrame]:
    """Block labels of each run and their sum-to-zero columns (the last level gets -1 in every column). The
    columns are orthogonal to the effects when every block holds whole replicates of the design."""
    b = df[nombre]
    if pd.api.types.is_float_dtype(b) and (b.dropna() % 1 == 0).all():
        b = b.astype("Int64")  # a blank turns integer codes into decimals (1 becomes 1.0)
    b = b.astype("string").str.strip().replace("", pd.NA)
    if b.isna().any():
        filas = [int(i) + 2 for i in df.index[b.isna()]][:5]
        sys.exit(f"Error: el bloque '{nombre}' tiene celdas vacías (filas {filas} del archivo). Cada corrida debe "
                 "tener su bloque.")
    niveles = sorted(b.unique(), key=lambda v: (0, float(v)) if v.replace(".", "", 1).lstrip("-").isdigit() else (1, v))
    if len(niveles) < 2:
        sys.exit(f"Error: el bloque '{nombre}' tiene un solo nivel ({niveles[0]}); un bloque necesita 2 o más.")
    ultimo = niveles[-1]
    cols = {f"{nombre}[{n}]": ((b == n).astype(float) - (b == ultimo).astype(float)) for n in niveles[:-1]}
    return b, pd.DataFrame(cols, index=df.index)


def _doe_confundidos(X: pd.DataFrame, nombres: list[str], Xb: pd.DataFrame) -> list[str]:
    """Effect terms that lie in the span of the constant and the block columns: they cannot be told apart."""
    Z = np.column_stack([np.ones(len(X)), Xb.to_numpy()])
    fuera = []
    for nm in nombres:
        v = X[nm].to_numpy()
        resto = v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0]
        if np.linalg.norm(resto) <= 1e-8 * max(1.0, np.linalg.norm(v)):
            fuera.append(nm)
    return fuera


def cmd_doe(a):
    bloque = getattr(a, "bloque", None)
    import statsmodels.api as sm
    factores = a.factores
    k = len(factores)
    _doe_validar_k(k)
    _doe_validar_nombres(factores, a.y)
    df = leer(a.archivo)
    for c in [*factores, a.y, *([bloque] if bloque else [])]:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    if bloque and (bloque in factores or bloque == a.y):
        sys.exit(f"Error: el bloque '{bloque}' no puede ser también un factor o la respuesta.")
    if not bloque and "Bloque" in df.columns:
        print("Aviso: el archivo tiene una columna 'Bloque' y no se usó --bloque: se analiza sin bloques, y la "
              "variación entre bloques queda en el error.", file=sys.stderr)
    y = numerico(df[a.y], avisar=False)  # "inf" is dropped like a blank, with the warning below
    faltantes = int(y.isna().sum())
    if faltantes:
        print(f"Aviso: {faltantes} {'corrida' if faltantes == 1 else 'corridas'} con respuesta vacía, no numérica o infinita en '{a.y}' {'se ignoró' if faltantes == 1 else 'se ignoraron'}.",
              file=sys.stderr)
    df = df.loc[y.notna()]
    y = y.loc[y.notna()].astype(float)
    if len(df) == 0:
        sys.exit(f"Error: la columna '{a.y}' no tiene respuestas numéricas.")
    x, conversion = _doe_codificar(df, factores)

    centro = (x == 0).all(axis=1)
    factorial = (x != 0).all(axis=1)
    if not (centro | factorial).all():
        sys.exit("Error: hay corridas con unos factores en 0 y otros en ±1. Solo se admiten puntos factoriales "
                 "(todos en ±1) y puntos centrales (todos en 0).")
    xf = x.loc[factorial]
    celdas = xf.groupby(factores).size()
    if len(celdas) < 2 ** k:
        sys.exit(f"Error: faltan combinaciones del diseño: hay {len(celdas)} de {2 ** k}. Revisa las corridas "
                 "perdidas o sin respuesta; un factorial completo necesita todas." + detalle_ignoradas())
    if celdas.nunique() != 1:
        tipica = int(celdas.value_counts().idxmax())  # the most common count; ties go to the first seen
        raras = [(comb, int(n)) for comb, n in celdas.items() if n != tipica]
        detalle = "; ".join(f"{dict(zip(factores, comb))} tiene {n}" for comb, n in raras[:3])
        if len(raras) > 3:
            detalle += f"; y {len(raras) - 3} más"
        sys.exit(f"Error: el diseño no está balanceado: la mayoría de las combinaciones tiene {tipica} corridas con "
                 f"respuesta y {detalle}. Quita la corrida de más, o repite las que faltan o las que quedaron sin respuesta."
                 + detalle_ignoradas())
    replicas = int(celdas.iloc[0])
    n_f, n_c = int(factorial.sum()), int(centro.sum())

    orden = a.orden if a.orden is not None else k
    if not 1 <= orden <= k:
        sys.exit(f"Error: --orden debe estar entre 1 y {k}.")
    terminos = _doe_terminos(factores, orden)
    nombres = [_doe_nombre(factores, t) for t in terminos]
    X = pd.DataFrame({nm: x[[factores[i] for i in t]].prod(axis=1).astype(float) for nm, t in zip(nombres, terminos)},
                     index=x.index)
    if n_c:
        X["PtCentral"] = centro.astype(float)
    bl = Xb = None
    if bloque:
        bl, Xb = _doe_bloque(df, bloque)
        conf = _doe_confundidos(X, nombres, Xb)
        if conf:
            sys.exit(f"Error: el bloque '{bloque}' está confundido con {', '.join(conf)}: sus efectos no se pueden "
                     "separar y no se da un resultado. Si el diseño lo permite, quita esos términos con --orden; si no, "
                     "repite el experimento con bloques de réplicas completas (doe-diseno --bloques).")
        X = pd.concat([X, Xb], axis=1)
    X.insert(0, "Constante", 1.0)
    n, p = len(y), X.shape[1]
    gl_e = n - p
    if bloque and gl_e <= 0:
        sys.exit(f"Error: con el bloque como término quedan {gl_e} grados de libertad de error ({n} corridas y {p} "
                 "parámetros): sin réplicas no hay forma de estimar el error y no se da un veredicto. Agrega réplicas "
                 "(doe-diseno --replicas) o usa --orden menor.")
    if bloque and np.linalg.matrix_rank(X.to_numpy()) < p:
        if not n_c:
            sys.exit("Error: el efecto del bloque no se puede separar de los términos del modelo: las corridas no "
                     "alcanzan para estimarlos a la vez. Usa --orden menor o repite con bloques de réplicas "
                     "completas (doe-diseno --bloques).")
        sys.exit("Error: el efecto del bloque no se puede separar de la curvatura de los puntos centrales (por "
                 "ejemplo, un bloque que solo tiene puntos centrales y ninguna corrida factorial). Reparte los puntos centrales entre "
                 "los bloques y agrega corridas factoriales a cada uno.")
    ss_t = float(((y - y.mean()) ** 2).sum())
    # The response does not vary when its range is within a few units of the float resolution at its
    # magnitude. Comparing to the sum of y^2 would reject 1000.067 to 1000.090 mm (large mean, small spread).
    if float(y.max() - y.min()) <= 64 * float(np.spacing(float(np.abs(y).max()))):
        sys.exit(f"Error: la respuesta '{a.y}' no varía entre corridas; no hay efectos que estimar.")

    modelo = sm.OLS(y, X).fit()
    coef = modelo.params
    efectos = {nm: 2 * float(coef[nm]) for nm in nombres}
    ss = {nm: n_f * float(coef[nm]) ** 2 for nm in nombres}  # orthogonal columns, Montgomery eq. 6.23
    if bloque:  # same value when the design is balanced; it also holds when a block column is not orthogonal
        inv = np.linalg.inv(X.to_numpy().T @ X.to_numpy())
        fv = {nm: float(inv[list(X.columns).index(nm), list(X.columns).index(nm)]) for nm in nombres}
        ss = {nm: float(coef[nm]) ** 2 / fv[nm] for nm in nombres}
    ss_curv = None
    if n_c:
        yf, yc = y.loc[factorial].mean(), y.loc[centro].mean()
        if bloque:  # the centers are not spread in proportion to the runs of each block, so adjust for the block
            i_pc = list(X.columns).index("PtCentral")
            ss_curv = float(coef["PtCentral"]) ** 2 / float(inv[i_pc, i_pc])
        else:
            ss_curv = n_f * n_c * (yf - yc) ** 2 / (n_f + n_c)
    ss_e = float((modelo.resid ** 2).sum())
    ms_e = ss_e / gl_e if gl_e > 0 else None

    res = {"tipo": f"DOE factorial completo 2^{k}", "respuesta": a.y,
           "diseno": {"factores": factores, "replicas": replicas, "corridas_factoriales": n_f,
                      "puntos_centrales": n_c, "orden_maximo_del_modelo": orden}}
    if bloque:
        res["diseno"]["bloque"] = {"columna": bloque, "corridas_por_bloque": {k_: int(v) for k_, v in bl.value_counts().sort_index().items()}}
    if conversion:
        res["codificacion"] = conversion
    tabla = []
    for nm in nombres:
        fila = {"termino": nm, "efecto": _doe_sig(efectos[nm]), "coef": _doe_sig(coef[nm]), "SS": _doe_sig(ss[nm])}
        tabla.append(fila)

    if ms_e is not None and ms_e > DOE_TOL * ss_t:
        def se(nm):  # standard error of a coefficient
            return math.sqrt(ms_e * fv[nm]) if bloque else math.sqrt(ms_e / n_f)
        for fila, nm in zip(tabla, nombres):
            f_val = ss[nm] / ms_e
            pv = float(stats.f.sf(f_val, 1, gl_e))
            fila.update({"t": _doe_sig(coef[nm] / se(nm)), "F": _doe_sig(f_val), "p": r_p(pv), "significativo": bool(pv < ALFA)})
        anova = {"error": {"gl": gl_e, "SS": _doe_sig(ss_e), "MS": _doe_sig(ms_e)},
                 "total": {"gl": n - 1, "SS": _doe_sig(ss_t)}}
        if bloque:
            ss_b = float((sm.OLS(y, X.drop(columns=list(Xb.columns))).fit().resid ** 2).sum()) - ss_e
            gl_b = Xb.shape[1]
            anova["bloques"] = {"gl": gl_b, "SS": _doe_sig(ss_b), "F": _doe_sig(ss_b / gl_b / ms_e),
                                "p": r_p(float(stats.f.sf(ss_b / gl_b / ms_e, gl_b, gl_e))),
                                "medias": {k_: _doe_sig(v) for k_, v in y.groupby(bl).mean().items()}}
        if ss_curv is not None:
            p_curv = float(stats.f.sf(ss_curv / ms_e, 1, gl_e))
            anova["curvatura"] = {"gl": 1, "SS": _doe_sig(ss_curv), "F": _doe_sig(ss_curv / ms_e), "p": r_p(p_curv),
                                  "conclusion": "Hay curvatura: el modelo lineal no basta en el centro; considera "
                                                "una superficie de respuesta" if p_curv < ALFA
                                  else "Sin evidencia de curvatura en el centro del diseño"}
        # Pure error: replicated design points (factorial cells and the center group).
        grupos = y.groupby([x[f] for f in factores] + ([bl] if bloque else []))
        ss_pe = float(sum(((g - g.mean()) ** 2).sum() for _, g in grupos))
        gl_pe = int(sum(len(g) - 1 for _, g in grupos))
        gl_lof = gl_e - gl_pe
        if gl_pe > 0 and gl_lof > 0 and ss_pe > 0:
            ss_lof = ss_e - ss_pe
            p_lof = float(stats.f.sf((ss_lof / gl_lof) / (ss_pe / gl_pe), gl_lof, gl_pe))
            anova["falta_de_ajuste"] = {"gl": gl_lof, "SS": _doe_sig(ss_lof), "p": r_p(p_lof)}
            anova["error_puro"] = {"gl": gl_pe, "SS": _doe_sig(ss_pe)}
        res["metodo_significancia"] = f"ANOVA con {gl_e} gl de error, F = MS término / MS error"
        res["anova"] = anova
        res["S"] = _doe_sig(math.sqrt(ms_e))
        res["R2"] = r(1 - ss_e / ss_t)
        res["R2_ajustado"] = r(1 - ms_e / (ss_t / (n - 1)))
        res["normalidad_residuos"] = (prueba_normalidad(modelo.resid.values)["conclusion"] if gl_e >= 3
                                      else "Pocos grados de libertad de error para evaluar normalidad")
        umbral, etiqueta = stats.t.ppf(1 - ALFA / 2, gl_e), "t crítico"
        estandarizados = {nm: coef[nm] / se(nm) for nm in nombres}
    else:
        if ms_e is not None:
            print("Aviso: el modelo ajusta los datos sin error (residuos en cero); se usa el método de Lenth.",
                  file=sys.stderr)
        lenth = _doe_lenth(np.array([efectos[nm] for nm in nombres]), ALFA)
        if lenth["ME"] is None:
            sys.exit("Error: el pseudo error estándar de Lenth es 0 (la mayoría de los efectos valen 0). "
                     "Revisa los datos; no se puede juzgar la significancia.")
        for fila, nm in zip(tabla, nombres):
            fila.update({"t_Lenth": _doe_sig(efectos[nm] / lenth["PSE"]),
                         "significativo": bool(abs(efectos[nm]) > lenth["ME"])})
        res["metodo_significancia"] = ("Sin réplicas ni gl de error: método de Lenth (PSE). Un efecto es "
                                       "significativo si |efecto| > ME; si además supera SME, la evidencia es fuerte.")
        res["lenth"] = {"PSE": _doe_sig(lenth["PSE"]), "gl": r(lenth["gl"], 2), "ME": _doe_sig(lenth["ME"]),
                        "SME": _doe_sig(lenth["SME"])}
        if n_c:
            causa = ("hay un solo punto central" if n_c == 1 else
                     f"los {n_c} puntos centrales no dan un error estimable con el modelo completo")
            res["curvatura"] = (f"No se puede probar la curvatura: {causa}. Agrega puntos centrales con respuestas "
                                "propias o usa --orden menor.")
        umbral, etiqueta = lenth["ME"] / lenth["PSE"], "ME de Lenth / PSE"
        estandarizados = {nm: efectos[nm] / lenth["PSE"] for nm in nombres}

    res["pareto_efectos"] = {"referencia": f"{etiqueta} = {umbral:.4g}", "umbral": _doe_sig(umbral),
                             "terminos": [{"termino": nm, "efecto_estandarizado": _doe_sig(abs(estandarizados[nm]))}
                                          for nm in sorted(nombres, key=lambda t: -abs(estandarizados[t]))]}
    res["efectos"] = tabla
    significativos = [f["termino"] for f in tabla if f["significativo"]]
    res["terminos_significativos"] = significativos or "ninguno"
    res["ecuacion_codificada"] = f"{a.y} = {_doe_sig(coef['Constante'])}" + "".join(
        f" {'+' if coef[nm] >= 0 else '-'} {_doe_sig(abs(coef[nm]))}·{nm}" for nm in nombres)
    res["nota"] = ("Interpreta primero las interacciones significativas con su gráfica: si A*B es significativa, "
                   "el efecto de A depende del nivel de B. Quita los términos de orden alto que no aporten "
                   "(por ejemplo --orden 2) y vuelve a correr para tener más gl de error.")
    if a.graficas:
        res["graficas"] = _doe_graficas(Path(a.graficas), factores, x.loc[factorial], y.loc[factorial],
                                        y.loc[centro] if n_c else None, nombres, efectos, estandarizados,
                                        umbral, etiqueta, a.y, conversion)
    return res


def _doe_graficas(carpeta: Path, factores, xf, yf, yc, nombres, efectos, estandarizados, umbral, etiqueta, ny,
                  conversion=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = {}
    k = len(factores)
    media = yf.mean()
    lo, hi = float(yf.min()), float(yf.max())
    conversion = conversion or {}

    def nivel(f, v):  # real level of a factor when the file had them, else -1 / +1
        return f"{conversion[f]['-1' if v < 0 else '+1']:g}" if f in conversion else f"{v:+d}"

    # Main effects: mean response at each level of each factor.
    fig, ejes = plt.subplots(1, k, figsize=(2.6 * k + 1, 3.4), sharey=True)
    for ax, f in zip(ejes, factores):
        m = yf.groupby(xf[f]).mean()
        ax.plot([-1, 1], [m[-1], m[1]], "o-")
        ax.axhline(media, ls="--", c="gray", lw=0.8)
        if yc is not None:
            ax.plot([0], [yc.mean()], "s", c="r", ms=5)
        ax.set_xticks([-1, 1]); ax.set_xticklabels([nivel(f, -1), nivel(f, 1)])
        ax.set_title(f); ax.set_xlim(-1.4, 1.4)
    ejes[0].set_ylabel(f"Media de {ny}")
    fig.suptitle("Gráfica de efectos principales"); fig.tight_layout()
    rutas["efectos_principales"] = str(carpeta / "doe_efectos_principales.png")
    fig.savefig(rutas["efectos_principales"], dpi=120); plt.close(fig)

    # Interactions: one panel per pair, lines for each level of the second factor.
    pares = [(i, j) for i in range(k) for j in range(i + 1, k)]
    cols = min(3, len(pares)); filas = math.ceil(len(pares) / cols)
    fig, ejes = plt.subplots(filas, cols, figsize=(3.6 * cols, 3.2 * filas), squeeze=False)
    for ax, (i, j) in zip(ejes.flat, pares):
        m = yf.groupby([xf[factores[i]], xf[factores[j]]]).mean()
        for nv, estilo in ((-1, "o-"), (1, "s--")):
            ax.plot([-1, 1], [m[(-1, nv)], m[(1, nv)]], estilo, label=f"{factores[j]} = {nivel(factores[j], nv)}")
        ax.set_xticks([-1, 1]); ax.set_xticklabels([nivel(factores[i], -1), nivel(factores[i], 1)])
        ax.set_xlabel(factores[i]); ax.set_title(f"{factores[i]}*{factores[j]}")
        ax.set_ylim(lo - 0.05 * (hi - lo), hi + 0.05 * (hi - lo)); ax.legend(fontsize=7)
    for ax in list(ejes.flat)[len(pares):]:
        ax.axis("off")
    fig.suptitle(f"Gráfica de interacciones (media de {ny})"); fig.tight_layout()
    rutas["interacciones"] = str(carpeta / "doe_interacciones.png")
    fig.savefig(rutas["interacciones"], dpi=120); plt.close(fig)

    # Pareto of standardized effects with the reference line.
    orden = sorted(nombres, key=lambda nm: abs(estandarizados[nm]))
    fig, ax = plt.subplots(figsize=(7, 0.35 * len(nombres) + 1.5))
    ax.barh(orden, [abs(estandarizados[nm]) for nm in orden],
            color=["tab:red" if abs(estandarizados[nm]) > umbral else "tab:blue" for nm in orden])
    ax.axvline(umbral, ls="--", c="k", label=f"{etiqueta} = {umbral:.3g}")
    ax.set_xlabel("|efecto estandarizado|"); ax.set_title(f"Pareto de efectos estandarizados (α = {ALFA})")
    ax.legend(); fig.tight_layout()
    rutas["pareto"] = str(carpeta / "doe_pareto_efectos.png")
    fig.savefig(rutas["pareto"], dpi=120); plt.close(fig)

    # Normal probability plot of the effects (Daniel's plot).
    e = np.array([efectos[nm] for nm in nombres])
    idx = np.argsort(e)
    m = len(e)
    z = stats.norm.ppf((np.arange(1, m + 1) - 0.5) / m)
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.plot(e[idx], z, "o")
    for pos, i in enumerate(idx):
        if abs(estandarizados[nombres[i]]) > umbral:
            ax.annotate(nombres[i], (e[i], z[pos]), xytext=(4, 2), textcoords="offset points", fontsize=8, c="tab:red")
    ax.axvline(0, c="gray", lw=0.8)
    ax.set_xlabel("Efecto"); ax.set_ylabel("Cuantil normal"); ax.set_title("Gráfica normal de efectos")
    fig.tight_layout()
    rutas["normal_efectos"] = str(carpeta / "doe_normal_efectos.png")
    fig.savefig(rutas["normal_efectos"], dpi=120); plt.close(fig)
    return rutas


def cmd_pareto(a):
    df = leer(a.archivo)
    for nombre in filter(None, (a.categoria, a.cantidad)):
        if nombre not in df.columns:
            sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    categoria = df[a.categoria]
    # Un vacío convierte los códigos enteros en decimales (101 pasa a 101.0): se restauran.
    if pd.api.types.is_float_dtype(categoria) and (categoria.dropna() % 1 == 0).all():
        categoria = categoria.astype("Int64")
    categoria = categoria.astype("string").str.strip().replace("", pd.NA)
    registrar_vacias(pd.DataFrame({a.categoria: categoria}), [a.categoria])
    cantidad = numerico(df[a.cantidad], avisar=False) if a.cantidad else pd.Series(1, index=df.index)
    validas = categoria.notna() & cantidad.notna()
    ignoradas = int((~validas).sum())
    if ignoradas:
        print(f"Aviso: {ignoradas} filas sin categoría o sin cantidad numérica se ignoraron.", file=sys.stderr)
    if (cantidad[validas] < 0).any():
        sys.exit("Error: la cantidad no puede ser negativa")
    # Orden de mayor a menor; los empates quedan en orden alfabético.
    totales = cantidad[validas].groupby(categoria[validas]).sum().sort_index().sort_values(
        ascending=False, kind="stable")
    total = totales.sum()
    if not total > 0:
        sys.exit("Error: no hay datos para el Pareto (el total es 0)")
    pct = 100 * totales / total
    acumulado = 100 * totales.cumsum() / total
    # Incluye la categoría con la que se alcanza el 80 %.
    hasta_80 = int((acumulado < 80 - 1e-9).sum()) + 1
    numero = lambda v: int(v) if float(v).is_integer() else r(v)
    res = {"total": numero(total),
           "tabla": [{"categoria": str(k), "conteo": numero(v), "pct": r(pct[k], 2),
                      "pct_acumulado": r(acumulado[k], 2)} for k, v in totales.items()],
           "categorias_hasta_80pct": [str(k) for k in totales.index[:hasta_80]]}
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 6))
        posiciones = np.arange(len(totales))
        ax.bar(posiciones, totales.values)
        ax.set_xticks(posiciones, [str(k) for k in totales.index], rotation=45, ha="right")
        ax.set_ylim(0, total)  # misma escala que el eje de porcentaje
        ax.set_ylabel(a.cantidad or "Conteo")
        ax.set_title(f"Pareto: {a.categoria}")
        derecho = ax.twinx()
        derecho.plot(posiciones, acumulado.values, "o-", c="r")
        derecho.axhline(80, ls="--", c="gray")
        derecho.set_ylim(0, 100)
        derecho.set_ylabel("% acumulado")
        fig.tight_layout(); fig.savefig(a.grafica, dpi=120); plt.close(fig)
        res["grafica"] = a.grafica
    return res


# --------------------------------------------------- cartas p y u (atributos)
# One row per sample, in time order. Each point gets its own limits from its own size:
#   p chart: pbar = sum(d_i) / sum(n_i), limits pbar +- 3 sqrt(pbar (1 - pbar) / n_i)
#   u chart: ubar = sum(c_i) / sum(n_i), limits ubar +- 3 sqrt(ubar / n_i)
# A negative lower limit is set to 0, and on the p chart an upper limit above 1 is set to 1,
# since a proportion can never be outside [0, 1]: the qcc R package (limits.p uses pmax(0, .) and
# pmin(1, .)) and Minitab do the same. The cap never changes a signal, because no point can pass 1.
# Sources: Montgomery, Introduction to Statistical Quality
# Control, 7th ed. (2013), sections 7.2.1, 7.2.2 (variable sample size) and 7.3.1;
# NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.3.3.1 and 6.3.3.2;
# Minitab, P chart and U chart, methods and formulas.
def datos_atributos(df: pd.DataFrame, conteo: str, tamano: str, tamano_entero: bool) -> pd.DataFrame:
    """Counts and sizes per sample, with the data row number (1 based) kept as the sample label."""
    for c in (conteo, tamano):
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    # "inf" or "-inf" is not a count or a size: it is dropped like a blank, with the warning below.
    datos = pd.DataFrame({"c": numerico(df[conteo], avisar=False), "n": numerico(df[tamano], avisar=False)})
    datos.index = datos.index + 1
    faltantes = int(datos.isna().any(axis=1).sum())
    if faltantes:
        print(f"Aviso: {faltantes} filas con un valor vacío, no numérico o infinito en '{conteo}' o '{tamano}' "
              "se ignoraron.", file=sys.stderr)
    datos = datos.dropna()
    if len(datos) < 2:
        sys.exit("Error: se necesitan al menos 2 muestras para calcular límites de control.")
    malas = list(datos.index[datos["n"] <= 0])
    if malas:
        sys.exit(f"Error: '{tamano}' debe ser mayor que 0. Revisa las filas de datos {malas}.")
    malas = list(datos.index[(datos["c"] < 0) | (datos["c"] != datos["c"].round())])
    if malas:
        sys.exit(f"Error: '{conteo}' debe ser un conteo entero de 0 o más. Revisa las filas de datos {malas}.")
    if tamano_entero:
        malas = list(datos.index[datos["n"] != datos["n"].round()])
        if malas:
            sys.exit(f"Error: '{tamano}' debe ser un número entero de piezas. Revisa las filas de datos {malas}.")
    return datos


def calculo_atributos(df: pd.DataFrame, a, tipo: str, fechas=None) -> tuple[dict, dict]:
    """p chart (tipo "p") or u chart (tipo "u") with per point limits and rules 1 and 2, of the rows of
    `df`. Returns the result and the data that the stage summary and the chart need. Samples are labelled
    with their data row number, so a stage keeps the numbers it has in the file."""
    if tipo == "p":
        conteo, tamano = a.defectuosos, a.tamano
    else:
        conteo, tamano = a.defectos, a.unidades
    datos = datos_atributos(df, conteo, tamano, tamano_entero=(tipo == "p"))
    c, n = datos["c"].to_numpy(dtype=float), datos["n"].to_numpy(dtype=float)
    if tipo == "p":
        malas = list(datos.index[c > n])
        if malas:
            sys.exit(f"Error: hay más defectuosos que piezas inspeccionadas en las filas de datos {malas}.")
    if not (np.isfinite(c.sum()) and np.isfinite(n.sum())):
        # Finite values so large that their sum overflows: no valid chart can come out of them.
        sys.exit(f"Error: los valores de '{conteo}' o '{tamano}' son demasiado grandes para sumarlos. "
                 "Revisa que los datos no tengan valores fuera de escala.")
    lc = float(c.sum() / n.sum())
    if lc == 0:
        sys.exit(f"Error: no hay ningún {'defectuoso' if tipo == 'p' else 'defecto'} en los datos, así que "
                 "la línea central es 0 y no se pueden calcular límites. Junta más muestras o muestras más grandes.")
    if tipo == "p" and lc == 1:
        sys.exit("Error: todas las piezas son defectuosas, así que p promedio es 1 y no se pueden calcular "
                 "límites. Revisa los datos o la definición de defectuoso.")
    sigma = np.sqrt(lc * (1 - lc) / n) if tipo == "p" else np.sqrt(lc / n)
    tope = 1.0 if tipo == "p" else math.inf  # a proportion cannot pass 1, see the sources above
    lcs, lci = np.minimum(tope, lc + 3 * sigma), np.maximum(0.0, lc - 3 * sigma)
    valores = c / n
    muestras = [int(m) for m in datos.index]

    def tam(x):
        return int(x) if float(x).is_integer() else r(x, 6)

    fuera_pos = [i for i in range(len(valores)) if valores[i] > lcs[i] or valores[i] < lci[i]]
    fuera = [{"muestra": muestras[i], "n": tam(n[i]), tipo: r(valores[i], 6),
              "LCI": r(lci[i], 6), "LCS": r(lcs[i], 6)} for i in fuera_pos]
    corridas_pos = corridas_mismo_lado(valores, lc)
    corridas = [muestras[i] for i in corridas_pos]
    tamanos = sorted(set(n.tolist()))
    if len(tamanos) == 1:
        carta = {"LC": r(lc, 6), "LCS": r(lcs[0], 6), "LCI": r(lci[0], 6)}
        tamano_txt = tam(tamanos[0])
    else:
        carta = {"LC": r(lc, 6), "limites_por_tamano": [
            {"n": tam(t), "LCS": r(min(tope, lc + 3 * s), 6), "LCI": r(max(0.0, lc - 3 * s), 6)}
            for t in tamanos
            for s in [math.sqrt(lc * (1 - lc) / t) if tipo == "p" else math.sqrt(lc / t)]]}
        tamano_txt = f"variable ({tam(tamanos[0])} a {tam(tamanos[-1])})"
    avisos = []
    if len(valores) < 20:
        avisos.append(f"Solo hay {len(valores)} muestras; se recomiendan 20 a 25 o más para fijar límites confiables.")
    estable = not fuera and not corridas
    res = {"tipo": tipo, "muestras": len(valores),
           ("tamano_muestra" if tipo == "p" else "unidades_por_muestra"): tamano_txt,
           ("total_inspeccionado" if tipo == "p" else "total_unidades"): tam(n.sum()),
           ("total_defectuosos" if tipo == "p" else "total_defectos"): int(c.sum()),
           f"carta_{tipo}": carta,
           "regla1_puntos_fuera_de_limites": fuera or "ninguno",
           "regla2_9_seguidos_mismo_lado_termina_en_muestra": corridas or "ninguno"}
    if avisos:
        res["avisos"] = avisos
    res["conclusion"] = ("Proceso estable (sin señales de causas especiales)" if estable
                         else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad")
    senal = np.zeros(len(valores), dtype=bool)
    senal[fuera_pos + corridas_pos] = True
    panel = {"titulo": f"Carta {tipo}: {conteo} / {tamano}", "x": np.array(muestras), "valores": valores,
             "lc": lc, "lcs": lcs, "lci": lci, "fuera": fuera_pos, "corridas": corridas_pos}
    filas = [m + 1 for m in muestras]  # data row m is file row m + 1
    return res, {"paneles": [panel], "etiquetas": muestras, "senal": senal, "filas": filas,
                 "fechas": None if fechas is None else list(fechas.loc[[m - 1 for m in muestras]])}


def carta_atributos(a, tipo: str) -> dict:
    """p chart (tipo "p") or u chart (tipo "u") with per point limits and rules 1 and 2."""
    conteo, tamano = (a.defectuosos, a.tamano) if tipo == "p" else (a.defectos, a.unidades)
    etiquetas = "Muestra (fila de datos, en orden del archivo)"
    if getattr(a, "etapa", None) or getattr(a, "fecha", None):
        return carta_por_etapas(a, lambda df, desde, fechas: calculo_atributos(df, a, tipo, fechas),
                                f"{tipo} por etapas", xlabel=etiquetas, enteros=True)
    res, info = calculo_atributos(leer(a.archivo), a, tipo)
    if a.grafica:
        guardar_cartas(info["paneles"], a.grafica, etiquetas, enteros=True)
        res["grafica"] = a.grafica
    return res


def cmd_carta_p(a):
    exigir_sin_grupo_con_etapa(a)
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_carta_p, "carta-p", _fila_carta("carta_p", "muestras"), a.defectuosos)
    return carta_atributos(a, "p")


def cmd_carta_u(a):
    exigir_sin_grupo_con_etapa(a)
    if getattr(a, "grupo", None):
        return estratificar(a, cmd_carta_u, "carta-u", _fila_carta("carta_u", "muestras"), a.defectos)
    return carta_atributos(a, "u")


# ----------------------------------------------------------------------- CLI
# ------------------------------------------- igualdad de varianzas y Tukey (issue #67)
def grupos_de(df: pd.DataFrame, col: str, grupo: str) -> dict[str, pd.Series]:
    """Numeric values of col per level of grupo, as floats (scipy fails on integer lists). The blank cells
    of the group column and the ignored values are reported by the usual reading helpers."""
    for c in (col, grupo):
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    registrar_vacias(df, [grupo])
    return {str(k): numerico(v).dropna().astype(float) for k, v in df.groupby(grupo)[col]}


def error_grupos_chicos(grupos: dict[str, pd.Series], para: str) -> None:
    """Exits when a group has fewer than 2 values. If a group ended with no numeric data, the cells that were
    ignored are listed here, because a failed command does not print filas_ignoradas."""
    chicos = [k for k, v in grupos.items() if len(v) < 2]
    if not chicos:
        return
    msg = (f"Error: cada grupo necesita al menos 2 datos para {para}; con menos: "
           + ", ".join(f"{k} (n={len(grupos[k])})" for k in chicos))
    if any(len(grupos[k]) == 0 for k in chicos) and _IGNORADAS:
        msg += (". Un grupo quedó sin datos numéricos: revisa filas_ignoradas (texto o celdas en blanco en la "
                "columna de datos)." + detalle_ignoradas())
    sys.exit(msg)


def pruebas_varianzas(grupos: dict[str, pd.Series]) -> dict:
    """Levene with the median (Brown-Forsythe) and Bartlett for equal variances.

    * Levene, median version: one way ANOVA on |x_ij - median_i| (Brown and Forsythe 1974; Montgomery,
      Design and Analysis of Experiments, 8th ed., sec. 3.4.3; scipy.stats.levene with center="median").
    * Bartlett: chi2 = (N - k) ln(Sp2) - sum((n_i - 1) ln(s_i2)), divided by
      1 + (sum(1 / (n_i - 1)) - 1 / (N - k)) / (3 (k - 1)), with k - 1 degrees of freedom
      (Montgomery, same section; scipy.stats.bartlett). It assumes normal data and is sensitive to it.
    No comparison with Minitab was done."""
    if len(grupos) < 2:
        sys.exit(f"Error: se necesitan al menos 2 grupos para comparar varianzas; hay {len(grupos)}.")
    error_grupos_chicos(grupos, "tener varianza")
    constantes = [k for k, v in grupos.items() if v.var() == 0]
    if len(constantes) == len(grupos):
        sys.exit("Error: todos los datos de cada grupo son iguales (varianza 0); no hay nada que comparar.")
    datos = list(grupos.values())
    lev = stats.levene(*datos, center="median")
    res = {"levene": {"estadistico_F": r(lev.statistic), "p": r_p(lev.pvalue), "decision": decision(lev.pvalue),
                      "nota": "versión con la mediana; poco sensible a la falta de normalidad"},
           "_p_levene": float(lev.pvalue), "_p_bartlett": None}
    if constantes:
        res["bartlett"] = {"estadistico_chi2": None, "p": None,
                           "nota": "no se calcula porque usa el logaritmo de la varianza y estos grupos tienen "
                                   "varianza 0: " + ", ".join(constantes)}
    else:
        b = stats.bartlett(*datos)
        res["bartlett"] = {"estadistico_chi2": r(b.statistic), "p": r_p(b.pvalue), "decision": decision(b.pvalue),
                           "nota": "supone datos normales y es sensible a que no lo sean"}
        res["_p_bartlett"] = float(b.pvalue)
    return res


def lectura_varianzas(p_levene: float, p_bartlett: float | None, alfa: float = ALFA,
                      constantes: list[str] | None = None, grupos: int = 2) -> str:
    if p_levene < alfa and grupos > 2:
        texto = (f"Las varianzas NO son iguales (Levene p={r_p(p_levene)} < {alfa}). No uses el ANOVA clásico "
                 "como definitivo. La t de Welch solo compara 2 grupos y el script no tiene ANOVA de Welch: "
                 "compara los grupos de 2 en 2 con `prueba-t` (Welch) sabiendo que varias pruebas aumentan el "
                 "riesgo de un falso positivo, confirma con `kruskal` y busca por qué un grupo varía más")
    elif p_levene < alfa:
        texto = (f"Las varianzas NO son iguales (Levene p={r_p(p_levene)} < {alfa}). No uses el ANOVA clásico "
                 "como definitivo ni una t con varianzas iguales: usa la t de Welch (la que ya hace "
                 "`prueba-t`) y busca por qué un grupo varía más")
    else:
        texto = (f"Sin evidencia de varianzas distintas (Levene p={r_p(p_levene)} ≥ {alfa}). No es una prueba "
                 "de que sean iguales; con pocos datos por grupo tiene poca potencia")
        if constantes:
            texto += (". Un grupo tiene varianza 0 (" + ", ".join(constantes) + "): con n pequeño la potencia es "
                      "baja, así que no lo tomes como prueba de varianzas iguales")
    if p_bartlett is not None and (p_bartlett < alfa) != (p_levene < alfa):
        texto += (". Levene y Bartlett no coinciden: Bartlett se altera con datos no normales, así que revisa la "
                  "normalidad y guíate por Levene")
    return texto


def cmd_varianzas(a):
    df = leer(a.archivo)
    grupos = grupos_de(df, a.col, a.grupo)
    res = pruebas_varianzas(grupos)
    p_l, p_b = res.pop("_p_levene"), res.pop("_p_bartlett")
    constantes = [k for k, v in grupos.items() if v.var() == 0]
    return {"tipo": "Igualdad de varianzas", "H0": "todas las varianzas son iguales",
            "grupos": {k: {"n": len(v), "desv": r(v.std()), "varianza": r(v.var())} for k, v in grupos.items()},
            **res, "lectura": lectura_varianzas(p_l, p_b, constantes=constantes, grupos=len(grupos)),
            "alternativa": ("prueba-t usa Welch por defecto y no asume varianzas iguales" if len(grupos) <= 2 else
                            "prueba-t (Welch) compara 2 grupos a la vez; el script no tiene ANOVA de Welch"),
            "normalidad_por_grupo": {k: normalidad_supuesto(v) for k, v in grupos.items()}}


def tukey_pares(grupos: dict[str, pd.Series], alfa: float = ALFA) -> dict:
    """Tukey pairwise comparisons after one way ANOVA, with simultaneous confidence intervals.

    * Interval: (mean_i - mean_j) +/- q(1 - alfa; k, N - k) / sqrt(2) * sqrt(MSE (1/n_i + 1/n_j)), the
      Tukey-Kramer form for unequal n (Montgomery, DOE, 8th ed., sec. 3.5.7; Kramer 1956).
    * Adjusted p value from the studentized range distribution (scipy.stats.tukey_hsd).
    * Published check: the plasma etching example (Montgomery, Table 3.1), MSE = 333.70, T = 33.05.
    The difference is the mean of the first group minus the mean of the second. No comparison with
    Minitab was done."""
    if len(grupos) < 2:
        sys.exit(f"Error: Tukey necesita al menos 2 grupos; hay {len(grupos)}.")
    # scipy.stats.tukey_hsd raises ValueError with a group of 1 value, even if another group has more
    error_grupos_chicos(grupos, "estimar el error de Tukey")
    if all(v.var() == 0 for v in grupos.values()):
        sys.exit("Error: dentro de cada grupo todos los datos son iguales (error 0); Tukey no se puede calcular.")
    nombres = list(grupos)
    nivel = round((1 - alfa) * 100)
    t = stats.tukey_hsd(*[v.to_numpy(dtype=float) for v in grupos.values()])
    ic = t.confidence_interval(confidence_level=1 - alfa)
    pares = []
    for i in range(len(nombres)):
        for j in range(i + 1, len(nombres)):
            p = float(t.pvalue[i, j])
            pares.append({"grupo_1": nombres[i], "grupo_2": nombres[j], "diferencia": r(t.statistic[i, j]),
                          f"ic{nivel}_inferior": r(ic.low[i, j]), f"ic{nivel}_superior": r(ic.high[i, j]),
                          "p_ajustado": r_p(p, alfa), "difieren": "sí" if p < alfa else "no"})
    return {"metodo": f"Tukey-Kramer, comparaciones por pares con confianza simultánea de {nivel} %",
            "diferencia": "media del grupo_1 menos media del grupo_2",
            "pares": pares,
            "nota": f"Un intervalo que no contiene el 0 equivale a p ajustado < {alfa}. "
                    "Interpreta los pares solo si el ANOVA es significativo."}


# ------------------------------------------------------------ tiempo hábil (issue #175)
# Working time between two timestamps. Definition of this tool (there is no standard formula, so it is
# stated in the output): only the seconds inside the workday [hora_inicio, hora_fin] of a working weekday
# that is not a holiday are counted. working days = working hours / hours of one workday (fractional).
# A pause is a number of working hours that is subtracted from the record.
DIAS_SEMANA = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]  # numpy weekmask order: Monday first
FORMATOS_FECHA = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d",
                  "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
                  # fractions of a second, as databases export them (%f takes 1 to 6 digits); they are kept
                  "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f", "%d/%m/%Y %H:%M:%S.%f")  # the slash form is day first
NOMBRES_DIA = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}


def _dia_de_semana(texto: str) -> int:
    # Only the 3 letter short form or the full name: a prefix like "marzo" must not be read as "mar"
    t = "".join(c for c in unicodedata.normalize("NFD", texto.strip().lower()) if not unicodedata.combining(c))
    if t in DIAS_SEMANA:
        return DIAS_SEMANA.index(t)
    if t in NOMBRES_DIA:
        return NOMBRES_DIA[t]
    sys.exit(f"Error: '{texto}' no es un día de la semana. Usa lun, mar, mie, jue, vie, sab o dom "
             "(o el nombre completo) o un rango como lun-vie.")


def _dias_laborales(valores) -> list[int]:
    dias: set[int] = set()
    for v in valores:
        if "-" in v:
            partes = v.split("-")
            if len(partes) != 2:
                sys.exit(f"Error: '{v}' no es un rango válido. Un rango lleva solo dos días, como lun-vie; para "
                         "más días sepáralos con espacios, por ejemplo: --dias lun-mar mie.")
            ini, fin = (_dia_de_semana(p) for p in partes)
            dias.update((ini + k) % 7 for k in range((fin - ini) % 7 + 1))
        else:
            dias.add(_dia_de_semana(v))
    return sorted(dias)


def _segundos_del_dia(texto: str, opcion: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", texto.strip())
    if not m or int(m[1]) > 24 or int(m[2]) > 59 or (int(m[1]) == 24 and int(m[2]) != 0):
        sys.exit(f"Error: {opcion} '{texto}' no es una hora válida. Usa el formato HH:MM, por ejemplo 08:30.")
    return int(m[1]) * 3600 + int(m[2]) * 60


def _leer_fecha_celda(v) -> tuple[datetime.datetime | None, str | None]:
    """(datetime, None), or (None, 'vacia') or (None, 'ilegible'). Text is read as ISO (2026-01-05 09:30) or
    day first (05/01/2026 09:30); anything else, a number or a time zone is unreadable and never guessed."""
    if isinstance(v, str):
        v = v.strip()
        if not v:
            return None, "vacia"
        for formato in FORMATOS_FECHA:
            try:
                return datetime.datetime.strptime(v, formato), None
            except ValueError:
                continue
        return None, "ilegible"
    if v is None or v is pd.NaT or (isinstance(v, float) and math.isnan(v)):
        return None, "vacia"
    if isinstance(v, datetime.datetime):  # includes pd.Timestamp
        if v.tzinfo is not None:
            return None, "ilegible"
        return (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v), None
    if isinstance(v, datetime.date):
        return datetime.datetime.combine(v, datetime.time()), None
    return None, "ilegible"


def _horas_habiles(a: datetime.datetime, b: datetime.datetime, j: dict) -> float:
    """Working hours between a and b (a <= b). Partial first and last day, plus whole working days between
    them counted with numpy.busday_count (weekmask and holidays), so a typo of centuries costs nothing."""
    def segundos(d):
        return d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6

    def laborable(d):
        return bool(np.is_busday(np.datetime64(d, "D"), weekmask=j["mascara"], holidays=j["festivos"]))

    s0, s1 = j["s0"], j["s1"]
    da, db = a.date(), b.date()
    if da == db:
        total = max(0.0, min(segundos(b), s1) - max(segundos(a), s0)) if laborable(da) else 0.0
    else:
        primero = max(0.0, s1 - max(segundos(a), s0)) if laborable(da) else 0.0
        ultimo = max(0.0, min(segundos(b), s1) - s0) if laborable(db) else 0.0
        enteros = int(np.busday_count(np.datetime64(da, "D") + np.timedelta64(1, "D"), np.datetime64(db, "D"), weekmask=j["mascara"],
                                      holidays=j["festivos"]))
        total = primero + ultimo + enteros * (s1 - s0)
    return total / 3600


def _resumen_tiempo(x: np.ndarray) -> dict | None:
    if len(x) == 0:
        return None
    q1, mediana, q3, p90 = np.percentile(x, [25, 50, 75, 90])
    return {"n": int(len(x)), "media": r(x.mean()), "desv_est": r(x.std(ddof=1)) if len(x) > 1 else None,
            "minimo": r(x.min()), "Q1": r(q1), "mediana": r(mediana), "Q3": r(q3), "P90": r(p90),
            "maximo": r(x.max())}


def _categoria_tiempo(lista: list) -> dict:
    res = {"cantidad": len(lista), "detalle": lista[:MAX_DETALLE_IGNORADAS]}
    if len(lista) > MAX_DETALLE_IGNORADAS:
        res["detalle_truncado"] = f"se muestran los primeros {MAX_DETALLE_IGNORADAS}; el archivo de --salida los trae todos"
    return res


def cmd_tiempo_habil(a):
    """Working hours and working days between two date columns, with an audit of the records.
    Doubtful records (empty or unreadable date, end before start, invalid pause) are listed and left out of
    the summary. A record over the threshold has a valid time: it stays in the summary, which is also given
    without them (resumen_sin_sobre_umbral) so the report can show both."""
    df = leer(a.archivo)
    pausas = a.pausas or []
    exigir_columnas(df, a.inicio, a.fin, *pausas)
    if a.inicio == a.fin:
        sys.exit("Error: --inicio y --fin son la misma columna. Indica la columna de la fecha de inicio y la del fin.")
    if a.umbral_horas is not None and not (math.isfinite(a.umbral_horas) and a.umbral_horas > 0):
        sys.exit("Error: --umbral-horas debe ser un número mayor que 0.")
    dias = _dias_laborales(a.dias or ["lun-vie"])
    s0 = _segundos_del_dia(a.hora_inicio or "09:00", "--hora-inicio")
    s1 = _segundos_del_dia(a.hora_fin or "17:00", "--hora-fin")
    if s1 <= s0:
        sys.exit("Error: --hora-fin debe ser posterior a --hora-inicio. Un turno que cruza la medianoche no está soportado.")
    festivos = []
    for texto in a.festivos or []:
        # Only the documented format YYYY-MM-DD: no hour, no day first form, so a holiday is never misread
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto.strip()):
                raise ValueError(texto)
            festivos.append(datetime.datetime.strptime(texto.strip(), "%Y-%m-%d").date())
        except ValueError:
            sys.exit(f"Error: el festivo '{texto}' no se puede leer. Usa el formato AAAA-MM-DD, por ejemplo 2026-01-01.")
    j = {"mascara": "".join("1" if i in dias else "0" for i in range(7)), "s0": s0, "s1": s1,
         "festivos": np.array(sorted(set(festivos)), dtype="datetime64[D]")}
    horas_dia = (s1 - s0) / 3600
    for c in (a.inicio, a.fin):
        _COLUMNAS_USADAS.add(c)
    ps = {c: numerico(df[c], avisar=False) for c in pausas}

    registros, vacias, ilegibles, antes, pausas_malas, sobre, sin_hora_reg = [], [], [], [], [], [], []
    pausas_en_blanco = {c: 0 for c in pausas}
    sin_hora = {a.inicio: True, a.fin: True}
    hubo_fecha = {a.inicio: False, a.fin: False}
    for idx in df.index:
        fila = int(idx) + 2 if isinstance(idx, (int, np.integer)) else idx  # row 1 of the file is the header
        fechas, motivos = {}, []
        for c in (a.inicio, a.fin):
            crudo = df.at[idx, c]
            d, motivo = _leer_fecha_celda(crudo)
            if motivo:
                valor = None if motivo == "vacia" else _recortar(str(crudo))
                _IGNORADAS.setdefault((c, fila), {"columna": c, "fila": fila, "valor": valor})
                (vacias if motivo == "vacia" else ilegibles).append({"fila": fila, "columna": c, "valor": valor})
                motivos.append(f"fecha_{motivo}")
            else:
                fechas[c] = d
                hubo_fecha[c] = True
                sin_hora[c] = sin_hora[c] and d.time() == datetime.time()
                # A date at exactly 00:00 with no hour typed (text with ":" did type it) is a doubtful time
                if d.time() == datetime.time() and not (isinstance(crudo, str) and ":" in crudo):
                    sin_hora_reg.append({"fila": fila, "columna": c, "valor": _recortar(str(crudo))})
        pausa, motivo_pausa = 0.0, None
        for c in pausas:
            v = ps[c][idx]
            if pd.isna(v):
                if pd.isna(df.at[idx, c]):
                    pausas_en_blanco[c] += 1  # a blank pause is read as 0 and said so in the report
                else:
                    motivo_pausa = f"pausa_ilegible en '{c}'"
            elif v < 0:
                motivo_pausa = f"pausa_negativa en '{c}'"
            else:
                pausa += float(v)
        if motivo_pausa:
            pausas_malas.append({"fila": fila, "motivo": motivo_pausa})
            motivos.append(motivo_pausa)
        reg = {"fila": fila, "inicio": None, "fin": None, "horas_habiles": None, "dias_habiles": None,
               "horas_calendario": None}
        if len(fechas) == 2:
            ini, fin = fechas[a.inicio], fechas[a.fin]
            reg["inicio"], reg["fin"] = ini.isoformat(" "), fin.isoformat(" ")
            if fin < ini:
                antes.append({"fila": fila, "inicio": reg["inicio"], "fin": reg["fin"]})
                motivos.append("fin_antes_inicio")
            else:
                reg["horas_calendario"] = r((fin - ini).total_seconds() / 3600)
                horas = _horas_habiles(ini, fin, j)
                if pausa > horas + 1e-9 and not motivo_pausa:
                    pausas_malas.append({"fila": fila, "motivo": f"pausa de {r(pausa)} h mayor que las {r(horas)} h hábiles"})
                    motivos.append("pausa_mayor_que_el_tiempo")
                elif not motivos:
                    horas = max(0.0, horas - pausa)
                    reg["horas_habiles"], reg["dias_habiles"] = horas, horas / horas_dia
                    if a.umbral_horas is not None and horas > a.umbral_horas:
                        sobre.append({"fila": fila, "horas_habiles": r(horas)})
                        motivos.append("sobre_umbral")
        reg["estado"] = ";".join(motivos) if motivos else "ok"
        registros.append(reg)

    buenos = [x for x in registros if x["horas_habiles"] is not None]
    horas_ok = np.array([x["horas_habiles"] for x in buenos], dtype=float)
    dudosos = sum(1 for x in registros if x["horas_habiles"] is None)
    if not len(buenos):
        sys.exit(f"Error: ningún registro tiene un tiempo que se pueda calcular: {len(vacias)} fechas vacías, "
                 f"{len(ilegibles)} ilegibles, {len(antes)} con fin antes del inicio, {len(pausas_malas)} con pausa "
                 f"inválida, de {len(registros)} registros. Revisa las columnas '{a.inicio}' y '{a.fin}' y el "
                 f"formato de las fechas (AAAA-MM-DD HH:MM o DD/MM/AAAA HH:MM)"
                 + (f" y las columnas de pausa ({', '.join(repr(c) for c in pausas)}): deben ser números de horas "
                    "hábiles." if pausas_malas else ".") + detalle_ignoradas())
    avisos = []
    for opcion, valor, usado in (("--dias", a.dias, "lunes a viernes"), ("--hora-inicio", a.hora_inicio, "09:00"),
                                 ("--hora-fin", a.hora_fin, "17:00")):
        if valor is None:
            avisos.append(f"No se indicó {opcion}: se usó {usado} por defecto. Confirma la jornada real del proceso.")
    if not festivos:
        avisos.append("No se indicaron festivos con --festivos: si el proceso no trabaja en festivos, el tiempo hábil "
                      "sale inflado.")
    for c in (a.inicio, a.fin):
        propios = [x for x in sin_hora_reg if x["columna"] == c]
        if hubo_fecha[c] and propios and not sin_hora[c]:
            filas = ", ".join(str(x["fila"]) for x in propios[:MAX_DETALLE_IGNORADAS])
            avisos.append(f"{len(propios)} fechas de '{c}' no traen hora (a las 00:00 exactas), filas {filas}"
                          + (" y más" if len(propios) > MAX_DETALLE_IGNORADAS else "") + ". Un inicio a las 00:00 "
                          f"cuenta desde las {a.hora_inicio or '09:00'} de ese día y un fin a las 00:00 no cuenta "
                          "ese día: esos registros SÍ están en el resumen pero su tiempo es dudoso. Pide la hora "
                          "o confirma que son las 00:00 reales.")
        if hubo_fecha[c] and sin_hora[c]:
            avisos.append(f"Las fechas de '{c}' no traen hora (todas a las 00:00). Un inicio a las 00:00 cuenta desde "
                          f"las {a.hora_inicio or '09:00'} de ese día y un fin a las 00:00 no cuenta ese día: "
                          "las horas hábiles no son confiables sin la hora. Pide la hora o usa solo días completos.")
    for c, n in pausas_en_blanco.items():
        if n:
            avisos.append(f"{n} celdas de la pausa '{c}' están vacías y se tomaron como 0 horas de pausa. "
                          "Confirma que no es un dato faltante.")
    if len(buenos) < len(registros):
        avisos.append(f"{dudosos} de {len(registros)} registros no tienen un tiempo calculable y NO están en el resumen: "
                      "revisa la auditoría antes de usar los números.")
    if sobre:
        avisos.append(f"{len(sobre)} registros pasan de {a.umbral_horas} horas hábiles y SÍ están en el resumen: "
                      "mira también resumen_sin_sobre_umbral y pregunta si son casos reales o errores de captura.")
    res = {"jornada": {"dias": [DIAS_SEMANA[i] for i in dias], "hora_inicio": f"{s0 // 3600:02d}:{s0 % 3600 // 60:02d}",
                       "hora_fin": f"{s1 // 3600:02d}:{s1 % 3600 // 60:02d}", "horas_por_dia": r(horas_dia),
                       "festivos": [str(d) for d in sorted(set(festivos))], "pausas_en_horas_habiles": pausas,
                       "definicion": "Solo cuentan las horas dentro de la jornada, en días laborales que no son "
                                     "festivos. días hábiles = horas hábiles / horas por día (fracción). Cada pausa "
                                     "es un número de horas hábiles que se resta del registro."},
           "auditoria": {"registros_leidos": len(registros), "registros_en_el_resumen": len(buenos),
                         "registros_fuera_del_resumen": dudosos,
                         "fin_antes_inicio": _categoria_tiempo(antes),
                         "fechas_vacias": _categoria_tiempo(vacias),
                         "fechas_ilegibles": _categoria_tiempo(ilegibles),
                         "fechas_sin_hora": _categoria_tiempo(sin_hora_reg),
                         "pausas_invalidas": _categoria_tiempo(pausas_malas),
                         "sobre_umbral": {"umbral_horas_habiles": a.umbral_horas, **_categoria_tiempo(sobre)},
                         "nota": "Un registro puede estar en más de una lista. fila es la fila del archivo (la fila 1 es "
                                 "el encabezado). Los registros de fin_antes_inicio, fechas_vacias, fechas_ilegibles y "
                                 "pausas_invalidas no tienen tiempo y quedan fuera del resumen. Los sobre_umbral y "
                                 "las fechas_sin_hora (00:00 exactas sin hora capturada) sí están en el resumen."
                                 + ("" if a.umbral_horas is not None else " No se indicó --umbral-horas: no se revisaron tiempos largos.")},
           "resumen_horas_habiles": _resumen_tiempo(horas_ok),
           "resumen_dias_habiles": _resumen_tiempo(horas_ok / horas_dia)}
    if sobre:
        quedan = np.array([x["horas_habiles"] for x in buenos if "sobre_umbral" not in x["estado"]], dtype=float)
        res["resumen_sin_sobre_umbral"] = _resumen_tiempo(quedan)
    registros = [{k: (r(v) if isinstance(v, float) else v) for k, v in x.items()} for x in registros]
    res["registros"] = registros[:MAX_DETALLE_IGNORADAS]
    if len(registros) > MAX_DETALLE_IGNORADAS:
        res["registros_truncado"] = f"se muestran los primeros {MAX_DETALLE_IGNORADAS}; usa --salida para todos"
    res["avisos"] = avisos
    if a.salida:
        destino = Path(a.salida)
        if destino.suffix.lower() != ".csv":
            sys.exit(f"Error: --salida debe terminar en .csv, no en '{destino.suffix}'.")
        if destino.exists():
            sys.exit(f"Error: '{destino}' ya existe. Elige otro nombre para no borrar datos.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(registros).to_csv(destino, index=False, encoding="utf-8-sig")
        res["archivo_salida"] = str(destino)
    return res


def usar_utf8_en_la_salida() -> None:
    """Make stdout and stderr write UTF-8, whatever the console code page is.

    On Windows without PYTHONUTF8, a pipe or a redirect uses the ANSI code page (cp1252) and printing
    "≥" or "λ" raises UnicodeEncodeError (issue #94). Streams that cannot be reconfigured (replaced by
    a test, a notebook or a wrapper that is not a TextIOWrapper) are left as they are.

    Each stream keeps its own error handler. reconfigure(encoding=...) without errors resets it to
    "strict" on every platform, and stderr starts with "backslashreplace": under "strict" a message
    with a character that cannot be encoded (for example a file name with bytes that are not UTF-8)
    would raise while the script reports an error and the user would see no message. The streams are
    reconfigured on Linux and macOS too, where the encoding was already UTF-8: only the encoding
    matters there, the handlers stay the same.
    """
    for flujo in (sys.stdout, sys.stderr):
        reconfigurar = getattr(flujo, "reconfigure", None)
        if reconfigurar is None:
            continue
        try:
            reconfigurar(encoding="utf-8", errors=getattr(flujo, "errors", None))
        except (ValueError, OSError, TypeError):
            pass


def agregar_etapa(s) -> None:
    """The options of the control charts by stage."""
    s.add_argument("--etapa", help="Columna con la etapa de cada fila (por ejemplo Antes y Después): límites propios "
                                   "por etapa, con línea de cambio en la gráfica")
    s.add_argument("--fecha", help="Columna con la fecha de cada fila (AAAA-MM-DD o fecha de Excel): periodo de "
                                   "cada etapa y meses consecutivos en control de la última")


def main():
    usar_utf8_en_la_salida()
    ap = argparse.ArgumentParser(description="Estadística Six Sigma")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def nuevo(nombre, fn, ayuda, archivo=True):
        s = sub.add_parser(nombre, help=ayuda)
        if archivo:
            s.add_argument("archivo", help="CSV o Excel")
        s.add_argument("--json", action="store_true")
        s.set_defaults(fn=fn)
        return s

    s = nuevo("resumen", cmd_resumen, "Estadística descriptiva"); s.add_argument("--col", required=True)
    s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")
    s = nuevo("normalidad", cmd_normalidad, "Prueba de normalidad"); s.add_argument("--col", required=True)
    s = nuevo("capacidad", cmd_capacidad, "Cp, Cpk, Pp, Ppk")
    s.add_argument("--col", required=True); s.add_argument("--lie", type=float); s.add_argument("--lse", type=float)
    s.add_argument("--subgrupo", help="Columna de subgrupo (si no, se usa rango móvil)")
    s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")
    s.add_argument("--limites", help="Con --grupo: CSV con las columnas del grupo, LIE y LSE de cada grupo")
    g = s.add_mutually_exclusive_group()  # datos no normales
    g.add_argument("--transformacion", choices=["box-cox"], help="Transforma datos y límites con Box-Cox")
    g.add_argument("--percentiles", nargs="?", const="auto", choices=["auto", *DISTRIBUCIONES],
                   help="Método de percentiles ISO 22514-2 con la distribución indicada (auto: menor Anderson-Darling)")
    s.add_argument("--grafica", help="Con --percentiles: ruta PNG de la gráfica de probabilidad")
    s.add_argument("--lambda", dest="lambda_", type=float, help="λ fijo para Box-Cox (si no, se estima)")
    s.add_argument("--lambda-metodo", dest="lambda_metodo", choices=[METODO_LAMBDA_ML, METODO_LAMBDA_MINITAB],
                   help="Cómo elegir λ en Box-Cox: max-verosimilitud (por defecto) o minitab (mínima sigma dentro de "
                        "subgrupos, redondeado a un valor común si cae en el intervalo de 95 %%)")
    s = nuevo("sigma", cmd_sigma, "DPMO y nivel sigma", archivo=False)
    s.add_argument("archivo", nargs="?", help="CSV o Excel (solo con --grupo)")
    s.add_argument("--defectos", type=_entero_o_columna, required=True,
                   help="Número de defectos (con archivo y --grupo, la columna con los defectos)")
    s.add_argument("--unidades", type=_entero_o_columna, required=True,
                   help="Número de unidades (con archivo y --grupo, la columna con las unidades)")
    s.add_argument("--grupo", help="Columna que estratifica: un nivel sigma por grupo y un comparativo")
    s.add_argument("--oportunidades", type=int, default=1)
    s = nuevo("carta-imr", cmd_carta_imr, "Carta de control I-MR")
    s.add_argument("--col", required=True); s.add_argument("--grafica", help="Ruta PNG de salida")
    agregar_etapa(s)
    s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")
    for nombre, fn, ayuda in (("carta-xbar-r", cmd_carta_xbar_r, "Carta de control Xbar-R (subgrupos de 2 a 9)"),
                              ("carta-xbar-s", cmd_carta_xbar_s, "Carta de control Xbar-S (subgrupos de 10 o más)")):
        s = nuevo(nombre, fn, ayuda)
        s.add_argument("--col", required=True)
        s.add_argument("--subgrupo", required=True, help="Columna que identifica el subgrupo, en orden de tiempo")
        s.add_argument("--grafica", help="Ruta PNG de salida")
        agregar_etapa(s)
        s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")
    s = nuevo("gage-rr", cmd_gage_rr, "Gage R&R cruzado (ANOVA)")
    s.add_argument("--parte", required=True); s.add_argument("--operador", required=True)
    s.add_argument("--medicion", required=True); s.add_argument("--tolerancia", type=float)
    s = nuevo("gage-sesgo", cmd_gage_sesgo, "Sesgo del instrumento contra un patrón")
    s.add_argument("--col", required=True); s.add_argument("--referencia", type=float, required=True,
                                                          help="Valor de referencia del patrón")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--variacion-proceso", type=float, help="6 sigma del proceso"); g.add_argument("--tolerancia", type=float)
    s = nuevo("gage-linealidad", cmd_gage_linealidad, "Linealidad y sesgo en el rango del instrumento")
    s.add_argument("--col", required=True); s.add_argument("--referencia", required=True,
                                                          help="Columna con el valor de referencia de cada patrón")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--variacion-proceso", type=float, help="6 sigma del proceso"); g.add_argument("--tolerancia", type=float)
    s.add_argument("--grafica", help="Ruta PNG de salida")
    s = nuevo("gage-estabilidad", cmd_gage_estabilidad, "Estabilidad: carta de un patrón medido en el tiempo")
    s.add_argument("--col", required=True)
    s.add_argument("--subgrupo", help="Columna de subgrupo (si no, carta I-MR)")
    s.add_argument("--referencia", type=float, help="Valor de referencia del patrón")
    s.add_argument("--grafica", help="Ruta PNG de salida")
    s = nuevo("kappa", cmd_kappa, "Concordancia por atributos (Kappa de Fleiss y Cohen)")
    s.add_argument("--parte", required=True); s.add_argument("--evaluador", required=True)
    s.add_argument("--resultado", required=True); s.add_argument("--estandar", help="Columna del valor de referencia")
    s.add_argument("--ensayo", help="Columna con el número de ensayo de cada calificación (opcional)")
    s = nuevo("prueba-t", cmd_prueba_t, "Prueba t de 1 o 2 muestras")
    s.add_argument("--col", required=True); s.add_argument("--grupo"); s.add_argument("--objetivo", type=float)
    s = nuevo("pareada", cmd_pareada, "Prueba t pareada (antes/después)")
    s.add_argument("--antes", required=True); s.add_argument("--despues", required=True)
    s = nuevo("anova", cmd_anova, "ANOVA de 1 factor")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s.add_argument("--tukey", action="store_true", help="Agrega las comparaciones por pares de Tukey")
    s = nuevo("varianzas", cmd_varianzas, "Igualdad de varianzas: Levene (mediana) y Bartlett")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("mann-whitney", cmd_mann_whitney, "Mann-Whitney (2 grupos independientes, no paramétrica)")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("kruskal", cmd_kruskal, "Kruskal-Wallis (3 o más grupos independientes, no paramétrica)")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("mood", cmd_mood, "Mediana de Mood (2 o más grupos independientes, no paramétrica)")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("wilcoxon", cmd_wilcoxon, "Wilcoxon de rangos con signo (pareada, no paramétrica)")
    s.add_argument("--antes", required=True); s.add_argument("--despues", required=True)
    s = nuevo("tamano-muestra", cmd_tamano_muestra, "Tamaño de muestra y potencia", archivo=False)
    s.add_argument("--prueba", required=True, choices=list(PRUEBAS_MUESTRA),
                   help="t1, pareada, t2, prop1, prop2, anova o margen")
    s.add_argument("--diferencia", type=float, help="Diferencia mínima que importa detectar (en unidades de la Y)")
    s.add_argument("--sigma", type=float, help="Desviación estándar estimada (piloto o histórico)")
    s.add_argument("--p0", type=float, help="Proporción de referencia (prop1)")
    s.add_argument("--p1", type=float, help="Proporción a detectar (prop1) o del grupo 1 (prop2)")
    s.add_argument("--p2", type=float, help="Proporción del grupo 2 (prop2)")
    s.add_argument("--grupos", type=int, help="Número de grupos (anova)")
    s.add_argument("--margen", type=float, help="Margen de error deseado para la media (margen)")
    s.add_argument("--alfa", type=float, default=ALFA)
    s.add_argument("--potencia", type=float, help="Potencia objetivo, 0.80 si no se da (no aplica a margen)")
    s.add_argument("--n", type=int, help="Tamaño de muestra existente (por grupo): calcula la potencia lograda")
    s.add_argument("--unilateral", action="store_true", help="Prueba de una cola en la dirección de la diferencia")
    s = nuevo("chi2", cmd_chi2, "Chi-cuadrada de independencia")
    s.add_argument("--fila", required=True); s.add_argument("--columna", required=True)
    s = nuevo("prueba-proporciones", cmd_prueba_proporciones, "Prueba de 1 o 2 proporciones (exacta, Fisher o normal)",
              archivo=False)
    s.add_argument("archivo", nargs="?", help="CSV o Excel (o usa --eventos y --n sin archivo)")
    s.add_argument("--col", help="Columna de resultados (dos valores, por ejemplo 1 y 0)")
    s.add_argument("--exito", help="Valor de --col que cuenta como evento (el defecto, la falla o el éxito)")
    s.add_argument("--grupo", help="Columna con 2 grupos para comparar 2 proporciones")
    s.add_argument("--eventos", type=float, help="Conteo de eventos del grupo 1 (sin archivo)")
    s.add_argument("--n", type=float, help="Tamaño del grupo 1 (sin archivo)")
    s.add_argument("--eventos2", type=float, help="Conteo de eventos del grupo 2 (sin archivo)")
    s.add_argument("--n2", type=float, help="Tamaño del grupo 2 (sin archivo)")
    s.add_argument("--p0", type=float, help="Proporción objetivo (1 proporción)")
    s.add_argument("--alfa", type=float, default=ALFA)
    s.add_argument("--alternativa", choices=list(ALTERNATIVAS_PROP), default="distinto",
                   help="distinto (dos colas), menor o mayor; con 2 grupos compara el primero contra el segundo")
    s.add_argument("--metodo", choices=["exacto", "fisher", "normal"],
                   help="Si no se da: normal cuando se cumplen las condiciones, y si no exacto (1) o Fisher (2)")
    def un_parametro(s, resumidos: bool = True):
        """Options shared by the tests of one parameter."""
        if resumidos:  # the file is optional: the summarized data can replace it
            s.add_argument("archivo", nargs="?", help="CSV o Excel (o usa los datos resumidos sin archivo)")
            s.add_argument("--n", type=float, help="Tamaño de muestra (datos resumidos)")
        s.add_argument("--col", required=not resumidos, help="Columna de mediciones")
        s.add_argument("--alfa", type=float, default=ALFA)
        s.add_argument("--alternativa", choices=list(ALTERNATIVAS_PROP), default="distinto",
                       help="distinto (dos colas), menor o mayor")

    s = nuevo("prueba-z", cmd_prueba_z, "Prueba Z de 1 muestra (sigma conocida)", archivo=False)
    un_parametro(s)
    s.add_argument("--objetivo", type=float, required=True, help="Media contra la que se compara")
    s.add_argument("--sigma", type=float, required=True, help="Desviación estándar conocida del proceso")
    s.add_argument("--media", type=float, help="Media de la muestra (datos resumidos)")
    s = nuevo("prueba-varianza", cmd_prueba_varianza, "Prueba de 1 varianza o desviación estándar (chi-cuadrada)",
              archivo=False)
    un_parametro(s)
    s.add_argument("--objetivo", type=float, required=True, help="Valor contra el que se compara, ver --escala")
    s.add_argument("--escala", choices=["desv", "varianza"], required=True,
                   help="Qué es --objetivo: una desviación estándar (desv) o una varianza")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--desv", type=float, help="Desviación estándar de la muestra (datos resumidos)")
    g.add_argument("--varianza", type=float, help="Varianza de la muestra (datos resumidos)")
    s = nuevo("prueba-signo", cmd_prueba_signo, "Prueba del signo de 1 muestra para la mediana")
    un_parametro(s, resumidos=False)
    s.add_argument("--objetivo", type=float, required=True, help="Mediana contra la que se compara")
    s = nuevo("correlacion", cmd_correlacion, "Correlación de Pearson y Spearman entre 2 o más columnas")
    s.add_argument("--col", nargs="+", required=True, help="2 o más columnas numéricas")
    s.add_argument("--grafica", help="Ruta PNG de salida con la dispersión")
    s = nuevo("regresion", cmd_regresion, "Regresión lineal")
    s.add_argument("--y", required=True); s.add_argument("--x", nargs="+", required=True)
    s = nuevo("regresion-logistica", cmd_regresion_logistica, "Regresión logística binaria (Y de 2 resultados)")
    s.add_argument("--y", required=True); s.add_argument("--x", nargs="+", required=True)
    s.add_argument("--exito", help="Resultado que se modela; no hace falta si la Y es 1 y 0")
    s = nuevo("carta-p", cmd_carta_p, "Carta de control p (proporción de defectuosos, tamaño variable)")
    s.add_argument("--defectuosos", required=True, help="Columna con el número de piezas defectuosas por muestra")
    s.add_argument("--tamano", required=True, help="Columna con el número de piezas inspeccionadas por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")
    agregar_etapa(s)
    s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")
    s = nuevo("carta-u", cmd_carta_u, "Carta de control u (defectos por unidad, tamaño variable)")
    s.add_argument("--defectos", required=True, help="Columna con el número de defectos por muestra")
    s.add_argument("--unidades", required=True, help="Columna con las unidades de inspección por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")
    agregar_etapa(s)
    s.add_argument("--grupo", help="Columna que estratifica: un resultado por grupo y un comparativo")

    # DOE 2^k
    s = nuevo("doe-diseno", cmd_doe_diseno, "Genera la hoja de corridas de un factorial 2^k", archivo=False)
    s.add_argument("--factores", nargs="+", required=True); s.add_argument("--salida", required=True)
    s.add_argument("--replicas", type=int, default=1); s.add_argument("--centros", type=int, default=0)
    s.add_argument("--bloques", type=int, default=1,
                   help="Número de bloques: cada uno lleva réplicas completas; agrega la columna Bloque")
    s.add_argument("--semilla", type=int); s.add_argument("--y", default="Y")
    s = nuevo("doe", cmd_doe, "Analiza un factorial 2^k: efectos, ANOVA, Lenth y gráficas")
    s.add_argument("--y", required=True); s.add_argument("--factores", nargs="+", required=True)
    s.add_argument("--orden", type=int, help="Orden máximo de interacción en el modelo (por defecto, todas)")
    s.add_argument("--bloque", help="Columna del bloque: entra al modelo como término")
    s.add_argument("--graficas", help="Carpeta donde guardar las gráficas PNG")

    s = nuevo("tiempo-habil", cmd_tiempo_habil, "Horas y días hábiles entre dos fechas, con auditoría de los registros")
    s.add_argument("--inicio", required=True, help="Columna con la fecha y hora de inicio")
    s.add_argument("--fin", required=True, help="Columna con la fecha y hora de fin")
    s.add_argument("--dias", nargs="+", help="Días laborales: lun mar mie jue vie sab dom o un rango lun-vie (por defecto lun-vie)")
    s.add_argument("--hora-inicio", help="Inicio de la jornada, HH:MM (por defecto 09:00)")
    s.add_argument("--hora-fin", help="Fin de la jornada, HH:MM (por defecto 17:00)")
    s.add_argument("--festivos", nargs="+", help="Fechas que no se trabajan, AAAA-MM-DD")
    s.add_argument("--pausas", nargs="+", help="Columnas con horas hábiles de pausa que se restan a cada registro")
    s.add_argument("--umbral-horas", type=float, help="Horas hábiles a partir de las cuales un registro se lista como largo")
    s.add_argument("--salida", help="CSV donde guardar todos los registros con su estado (no sobrescribe)")

    s = nuevo("pareto", cmd_pareto, "Análisis de Pareto")
    s.add_argument("--categoria", required=True)
    s.add_argument("--cantidad", help="Columna con la cantidad (si no, se cuentan filas)")
    s.add_argument("--grafica", help="Ruta PNG de salida")

    a = ap.parse_args()
    _IGNORADAS.clear()
    _AVISOS_LECTURA.clear()
    _COLUMNAS_USADAS.clear()
    res = a.fn(a)
    if getattr(a, "archivo", None) and isinstance(res, dict):
        informe_lectura(res)
        for aviso in res.get("avisos_lectura", []):
            print(f"Aviso: {aviso}", file=sys.stderr)
    salida(res, a.json)


if __name__ == "__main__":
    main()
