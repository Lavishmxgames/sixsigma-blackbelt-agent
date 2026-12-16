"""Tests for `herramientas/revisar_datos.py`, the read only list of rows with problems (issue #205).

All data is invented. Row numbers are file rows: row 1 is the header. In tests/datos/verificacion/tickets.csv
(checked by hand): row 6 repeats row 5 (T04), row 7 is empty, row 8 has the date 31/02/2026, row 9 ends one day
before it starts and row 10 has no start.
"""
import csv
import datetime
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "revisar_datos.py"
sys.path.insert(0, str(SCRIPT.parent))
import revisar_datos  # noqa: E402
TICKETS = RAIZ / "tests" / "datos" / "verificacion" / "tickets.csv"
COLUMNAS = ["--id", "folio", "--inicio", "recibido", "--fin", "cerrado"]


def correr(ruta, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), str(ruta), *args], capture_output=True, encoding="utf-8")


def revisar(ruta, *args) -> dict:
    p = correr(ruta, *args, "--json")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def a_excel(origen: Path, destino: Path) -> None:
    """The same rows in a workbook, with real date cells where the text is a valid date."""
    libro = openpyxl.Workbook()
    with open(origen, encoding="utf-8", newline="") as f:
        for i, fila in enumerate(csv.reader(f), start=1):
            for j, texto in enumerate(fila, start=1):
                if not texto:
                    continue
                try:
                    libro.active.cell(i, j, datetime.datetime.strptime(texto, "%Y-%m-%d %H:%M"))
                except ValueError:
                    libro.active.cell(i, j, texto)
    libro.create_sheet("Notas").append(["otra hoja"])
    libro.save(destino)


def error(prueba: unittest.TestCase, ruta, **opciones) -> str:
    """The message the script stops with. In process: a new Python for each bad file costs seconds."""
    with prueba.assertRaises(SystemExit) as salida:
        revisar_datos.revisar(ruta, **opciones)
    mensaje = str(salida.exception.code)
    prueba.assertTrue(mensaje.startswith("Error:"), mensaje)
    return mensaje


class Temporal(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)

    def archivo(self, contenido, nombre="datos.csv") -> Path:
        ruta = self.dir / nombre
        ruta.write_bytes(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))
        return ruta


class CasoInventado(Temporal):
    def comprobar(self, res):
        self.assertEqual(res["filas_de_datos"], 9)
        self.assertEqual(res["filas_vacias"], [7])
        self.assertEqual(res["duplicados_exactos"], [{"fila": 6, "repite": 5}])
        self.assertEqual(res["ids_repetidos"]["grupos"], [[5, 6]])
        self.assertEqual(res["celdas_vacias"], {"recibido": [10]})
        self.assertEqual(res["fechas_ilegibles"], {"recibido": [8]})
        self.assertEqual(res["fin_antes_inicio"], [9])
        self.assertEqual(res["fechas_sin_hora"], {})

    def test_csv(self):
        antes = TICKETS.read_bytes()
        self.comprobar(revisar(TICKETS, *COLUMNAS))
        self.assertEqual(TICKETS.read_bytes(), antes)

    def test_excel(self):
        ruta = self.dir / "tickets.xlsx"
        a_excel(TICKETS, ruta)
        antes = ruta.read_bytes()
        res = revisar(ruta, *COLUMNAS)
        self.comprobar(res)
        self.assertIn("solo se revisó la primera hoja (el libro tiene 2)", " ".join(res["notas"]))
        self.assertEqual(ruta.read_bytes(), antes)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["tickets.xlsx"])

    def test_no_cell_value_is_printed(self):
        for extra in ((), ("--json",)):
            p = correr(TICKETS, *COLUMNAS, *extra)
            self.assertEqual(p.returncode, 0, p.stderr)
            for valor in ("T01", "T04", "T05", "31/02", "2026", "09:00"):
                with self.subTest(valor=valor, extra=extra):
                    self.assertNotIn(valor, p.stdout + p.stderr)

    def test_text_output(self):
        t = correr(TICKETS, *COLUMNAS).stdout
        for linea in ("Filas vacías (1): 7", "La fila 6 repite la fila 5", "'recibido' (1): filas 8",
                      "Fin antes del inicio (1): 9", "No se revisó: celdas no numéricas (--numero)."):
            with self.subTest(linea=linea):
                self.assertIn(linea, t)


class Reglas(Temporal):
    def test_what_was_not_asked_is_said_and_not_reported_as_clean(self):
        t = correr(TICKETS).stdout
        self.assertNotIn("Fechas ilegibles", t)
        self.assertNotIn("Fin antes del inicio (", t)
        self.assertEqual(len(revisar(TICKETS)["no_revisado"]), 4)

    def test_dates_without_time(self):
        res = revisar(self.archivo("f\n2026-01-05\n2026-01-05 00:00\n2026-01-05 08:00\n"), "--fecha", "f")
        self.assertEqual(res["fechas_sin_hora"], {"f": [2]})

    def test_numbers_with_comma_separator(self):
        res = revisar(self.archivo('x,y\n1.5,a\nn/d,b\n"1,200",c\ninf,d\n,e\n'), "--numero", "x")
        self.assertEqual(res["no_numericos"], {"x": [3, 4, 5]})
        self.assertEqual(res["celdas_vacias"], {"x": [6]})

    def test_decimal_comma_with_semicolon(self):
        res = revisar(self.archivo("x;y\n1,5;a\nn/d;b\n"), "--numero", "x")
        self.assertEqual(res["no_numericos"], {"x": [3]})

    def test_composite_identifier(self):
        res = revisar(self.archivo("a,b,c\n1,1,x\n1,2,y\n1,1,z\n"), "--id", "a", "b")
        self.assertEqual(res["ids_repetidos"]["grupos"], [[2, 4]])

    def test_blank_line_and_short_row_keep_the_file_row_numbers(self):
        res = revisar(self.archivo("a,b\n\n1\n1,\n"))
        self.assertEqual(res["filas_vacias"], [2])
        self.assertEqual(res["duplicados_exactos"], [{"fila": 4, "repite": 3}])
        self.assertEqual(res["celdas_vacias"], {"b": [3, 4]})

    def test_long_lists_are_complete(self):
        res = revisar(self.archivo("a,b\n" + "1,\n" * 500))
        self.assertEqual(res["celdas_vacias"]["b"], list(range(2, 502)))
        self.assertEqual(len(res["duplicados_exactos"]), 499)
        self.assertIn("filas 2 a 501", correr(self.dir / "datos.csv").stdout)


    def test_missing_values_of_excel_are_empty_as_in_the_analyses(self):
        libro = openpyxl.Workbook()
        libro.active.append(["x", "y"])
        for v in ("NA", "null", "#N/A", "n/a", "n/d", 5):
            libro.active.append([v, "a"])
        ruta = self.dir / "na.xlsx"
        libro.save(ruta)
        self.assertEqual(pd.read_excel(ruta)["x"].isna().tolist(), [True, True, True, True, False, False])
        res = revisar(ruta, "--numero", "x")
        self.assertEqual(res["celdas_vacias"], {"x": [2, 3, 4, 5]})
        self.assertEqual(res["no_numericos"], {"x": [6]})

    def test_na_text_in_a_csv_is_not_empty(self):
        res = revisar(self.archivo("x,y\nNA,a\n"), "--numero", "x")
        self.assertEqual((res["celdas_vacias"], res["no_numericos"]), ({}, {"x": [2]}))

    def test_dot_as_thousands_separator_is_warned_with_semicolon(self):
        res = revisar(self.archivo("x;y\n1.200;a\n3,5;b\n7;c\n"))
        self.assertEqual(res["posibles_miles_con_punto"], {"x": [2]})
        self.assertIn("separador de miles", " ".join(res["notas"]))
        self.assertEqual(revisar(self.archivo("x,y\n1.200,a\n"))["posibles_miles_con_punto"], {})


class SinEncabezado(Temporal):
    """The first row is printed as column names, so a row of data or a title must never get that far."""

    def detiene(self, ruta, *secretos):
        for opciones in ({}, {"fechas": ["x"]}):  # a missing column would list the names too
            mensaje = error(self, ruta, **opciones)
            self.assertIn("no se muestra", mensaje)
            for secreto in secretos:
                self.assertNotIn(secreto, mensaje)

    def excel(self, *filas) -> Path:
        libro = openpyxl.Workbook()
        for fila in filas:
            libro.active.append(list(fila))
        libro.save(self.dir / "d.xlsx")
        return self.dir / "d.xlsx"

    def test_data_in_the_first_row(self):
        for texto in ("Ana,2026-01-05\nLuis,2026-01-06\n", "Ana,31/02/2026 10:00\nb,c\n", "Ana,1,5\nb,c,d\n",
                      "Ana;3,7\nb;c\n", "Ana,45%\nb,c\n", "Ana,7,Ana,7\na,b,c,d\n"):
            with self.subTest(texto=texto):
                self.detiene(self.archivo(texto), "Ana")
        self.detiene(self.excel(["Ana", datetime.datetime(2026, 1, 5)], ["Luis", 2]), "Ana", "2026")
        self.detiene(self.excel(["Ana", 12.5], ["Luis", 2]), "Ana", "12.5")

    def test_title_above_the_header(self):
        filas = (["Tickets de Acme"], ["folio", "recibido"], ["T01", "x"])
        self.detiene(self.excel(*filas), "Acme")
        self.detiene(self.archivo("Tickets de Acme,,\nfolio,a,b\n1,2,3\n"), "Acme")
        self.detiene(self.archivo("Tickets de Acme\nfolio;a\n1;2\n"), "Acme")


class EntradaNoConfiable(Temporal):
    def falla(self, ruta, texto, **opciones):
        self.assertIn(texto, error(self, ruta, **opciones))

    def test_the_command_ends_with_the_message_and_no_traceback(self):
        p = correr(self.archivo("no es un zip", "roto.xlsx"))
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("libro de Excel", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_bad_files(self):
        casos = [("", "vacio.csv", "está vacío"), ("a,b\n", "solo.csv", "solo tiene el encabezado"),
                 ("\n1,2\n", "linea.csv", "línea vacía"), (b"a\n\xf1\n", "ansi.csv", "UTF-8"),
                 ('a,b\n"1,2\n3,4\n', "comillas.csv", "sin cerrar"), ("a,a\n1,2\n", "rep.csv", "repite nombres"),
                 ("a,b\n1,2\n1,2,3\n", "ancho.csv", "la fila 3"), ("a\n" + "x" * 200_000, "celda.csv", "celda demasiado larga"),
                 ("no es un zip", "roto.xlsx", "libro de Excel"), ("x", "viejo.xls", ".xls antiguo")]
        for contenido, nombre, mensaje in casos:
            with self.subTest(nombre=nombre):
                self.falla(self.archivo(contenido, nombre), mensaje)

    def test_bad_arguments(self):
        self.falla(self.dir / "no-existe.csv", "no existe el archivo")
        self.falla(TICKETS, "no existe la columna 'x'", fechas=["x"])
        self.falla(TICKETS, "van juntos", inicio="recibido")
        self.falla(TICKETS, "misma columna", inicio="recibido", fin="recibido")

    def test_too_many_rows(self):
        self.falla(self.archivo("a\n" + "1\n" * 200_001), "pasa de 200000 filas")

    def test_byte_limit(self):
        self.falla(self.archivo(b"a\n" + b"1" * 20_000_000), "pasa de 20 MB")

    def test_uncompressed_byte_limit(self):
        ruta = self.dir / "bomba.xlsx"
        with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("relleno.xml", b"0" * 100_000_001)
        self.falla(ruta, "al descomprimirlo")

    def test_cell_limit(self):
        ancho = ",".join(f"c{i}" for i in range(1000)) + "\n"
        self.falla(self.archivo(ancho + ("," * 999 + "\n") * 2000), "2000000 celdas")
        self.falla(self.archivo(ancho + "1\n" * 2001), "2000000 celdas")  # short rows are padded to the header

    def test_column_limit(self):
        nombres = [f"c{i}" for i in range(16_385)]
        self.falla(self.archivo(",".join(nombres) + "\n1\n"), "más de 16384 columnas")
        res = revisar_datos.revisar(self.archivo(",".join(nombres[:-1]) + "\n" + ",".join("v" * 16_384) + "\n"))
        self.assertEqual(len(res["columnas"]), 16_384)

    def test_a_cell_far_down_a_sheet_does_not_run_without_bound(self):
        libro = openpyxl.Workbook()
        libro.active.append(["a"])
        libro.active.cell(1_000_000, 1, 1)
        libro.save(self.dir / "lejos.xlsx")
        self.falla(self.dir / "lejos.xlsx", "pasa de 200000 filas")


if __name__ == "__main__":
    unittest.main()
