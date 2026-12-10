"""Tests for clear messages on messy CSV files (issue #112).

Before, an empty file, a header only file, a file saved as ANSI, a column that does not exist and a
header with a comma inside quotes ended in a traceback or in a misleading result, and a repeated header
was renamed by pandas (x, x.1) without a word. Now leer() exits with a Spanish message for each case.
Three layers: leer() in process, the separator choice alone, and runs of the script as a subprocess for
the exit code and the absence of a traceback. All data is invented.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ruta = Path(self.dir.name) / "datos.csv"

    def escribir(self, datos: bytes) -> None:
        self.ruta.write_bytes(datos)

    def mensaje(self, datos: bytes) -> str:
        self.escribir(datos)
        with self.assertRaises(SystemExit) as cm:
            ss.leer(str(self.ruta))
        return str(cm.exception.code)

    def correr(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True,
                              encoding="utf-8")


class ArchivosMalos(Base):
    def test_empty_file(self):
        m = self.mensaje(b"")
        self.assertIn("'datos.csv' está vacío", m)

    def test_only_blank_space(self):
        self.assertIn("está vacío", self.mensaje(b"  \r\n\r\n"))

    def test_header_only(self):
        m = self.mensaje(b"x,y\n")
        self.assertIn("solo tiene el encabezado", m)

    def test_header_only_without_final_newline(self):
        self.assertIn("solo tiene el encabezado", self.mensaje(b"x,y"))

    def test_ansi_file_with_accents(self):
        m = self.mensaje("Peso,Peña\n1,2\n".encode("cp1252"))
        self.assertIn("no está guardado como UTF-8", m)
        self.assertIn("CSV UTF-8", m)

    def test_duplicate_header_is_reported_not_renamed(self):
        m = self.mensaje(b"x,y,x\n1,2,3\n")
        self.assertIn("repite nombres en el encabezado", m)
        self.assertIn("'x' en las columnas 1, 3", m)

    def test_duplicate_header_with_semicolon(self):
        self.assertIn("'lote' en las columnas 1, 2", self.mensaje(b"lote;lote\n1;2\n"))

    def test_quoted_names_that_differ_are_not_duplicates(self):
        self.escribir(b'"a, b",a\n1,2\n')
        self.assertEqual(list(ss.leer(str(self.ruta)).columns), ["a, b", "a"])


class ArchivosValidos(Base):
    def test_valid_comma_file_is_unchanged(self):
        self.escribir(b"x,y\n1,2\n3,4\n")
        df = ss.leer(str(self.ruta))
        self.assertEqual(list(df.columns), ["x", "y"])
        self.assertEqual(df["x"].tolist(), [1, 3])

    def test_one_column_file(self):
        self.escribir(b"x\n1\n2\n")
        self.assertEqual(ss.leer(str(self.ruta))["x"].tolist(), [1, 2])

    def test_utf8_with_accents_and_bom(self):
        self.escribir("﻿Peso,Peña\n1,2\n".encode("utf-8"))
        self.assertEqual(list(ss.leer(str(self.ruta)).columns), ["Peso", "Peña"])

    def test_semicolon_with_decimal_comma(self):
        self.escribir(b"x;y\n1,5;2\n2,5;3\n")
        self.assertEqual(ss.leer(str(self.ruta))["x"].tolist(), [1.5, 2.5])


class Separador(Base):
    def test_comma_inside_quotes_does_not_count(self):
        self.assertEqual(ss._elegir_separador('"Peso, g";lote'), ";")

    def test_semicolon_inside_quotes_does_not_count(self):
        self.assertEqual(ss._elegir_separador('"a;b",c'), ",")

    def test_tie_goes_to_the_comma(self):
        self.assertEqual(ss._elegir_separador("a,b;c"), ",")

    def test_tab(self):
        self.assertEqual(ss._elegir_separador("a\tb\tc"), "\t")

    def test_no_separator_is_comma(self):
        self.assertEqual(ss._elegir_separador("x"), ",")

    def test_header_with_quoted_comma_and_semicolon_file_is_read(self):
        self.escribir('"Peso, g";lote\n1,5;a\n2,5;b\n'.encode("utf-8"))
        df = ss.leer(str(self.ruta))
        self.assertEqual(list(df.columns), ["Peso, g", "lote"])
        self.assertEqual(df["Peso, g"].tolist(), [1.5, 2.5])


class Script(Base):
    def assert_limpio(self, r, texto):
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn(texto, r.stderr)

    def test_empty_file_has_no_traceback(self):
        self.escribir(b"")
        self.assert_limpio(self.correr("resumen", str(self.ruta), "--col", "x"), "está vacío")

    def test_header_only_has_no_traceback(self):
        self.escribir(b"x,y\n")
        self.assert_limpio(self.correr("resumen", str(self.ruta), "--col", "x"), "solo tiene el encabezado")

    def test_ansi_has_no_traceback(self):
        self.escribir("x,Peña\n1,2\n".encode("cp1252"))
        self.assert_limpio(self.correr("resumen", str(self.ruta), "--col", "x"), "no está guardado como UTF-8")

    def test_duplicate_header_has_no_traceback(self):
        self.escribir(b"x,x\n1,2\n3,4\n")
        self.assert_limpio(self.correr("resumen", str(self.ruta), "--col", "x"), "repite nombres")

    def test_missing_column_in_t_test(self):
        self.escribir(b"x,y\n1,a\n2,a\n3,b\n4,b\n")
        self.assert_limpio(self.correr("prueba-t", str(self.ruta), "--col", "z", "--grupo", "y"),
                           "no existe la columna 'z'")

    def test_missing_group_column_in_t_test(self):
        self.escribir(b"x,y\n1,a\n2,a\n3,b\n4,b\n")
        self.assert_limpio(self.correr("prueba-t", str(self.ruta), "--col", "x", "--grupo", "w"),
                           "no existe la columna 'w'")

    def test_missing_column_in_anova(self):
        self.escribir(b"x,y\n1,a\n2,a\n3,b\n4,b\n")
        self.assert_limpio(self.correr("anova", str(self.ruta), "--col", "z", "--grupo", "y"),
                           "no existe la columna 'z'")

    def test_missing_column_in_gage_rr(self):
        self.escribir(b"parte,op,med\n1,a,1\n")
        self.assert_limpio(self.correr("gage-rr", str(self.ruta), "--parte", "parte", "--operador", "op",
                                       "--medicion", "nada"), "no existe la columna 'nada'")

    def test_valid_file_still_works(self):
        self.escribir(b"x,y\n1,2\n3,4\n5,6\n")
        r = self.correr("resumen", str(self.ruta), "--col", "x")
        self.assertEqual(r.returncode, 0, r.stderr)


class RevisionDeLaPrimeraRonda(Base):
    """Cases from the review of PR #121: valid files must keep working, and each fix has its own test."""

    def test_empty_column_names_left_by_excel_are_not_repeats(self):
        # x,y,, : two empty names. On main it works (pandas names them Unnamed: 2 and 3).
        self.escribir(b"x,y,,\n1,2,,\n3,4,,\n")
        df = ss.leer(str(self.ruta))
        self.assertEqual(df["x"].tolist(), [1, 3])

    def test_a_repeated_name_next_to_empty_ones_is_still_reported(self):
        self.assertIn("'x' en las columnas 1, 3", self.mensaje(b"x,y,x,,\n1,2,3,,\n"))

    def test_unicode_line_separators_inside_the_header_do_not_cut_it(self):
        # U+2028, U+0085 and a form feed are cut by str.splitlines(), which would hide the semicolons.
        for raro in ("\u2028", "\u0085", "\x0c"):
            with self.subTest(caracter=repr(raro)):
                self.escribir(f"a{raro}b;c;d\n1;2;3\n".encode("utf-8"))
                self.assertEqual(list(ss.leer(str(self.ruta)).columns), [f"a{raro}b", "c", "d"])

    def test_crlf_and_cr_line_ends_still_end_the_header(self):
        for fin in ("\r\n", "\r"):
            with self.subTest(fin=repr(fin)):
                self.escribir(f"x;y{fin}1,5;2{fin}".encode("utf-8"))
                self.assertEqual(ss.leer(str(self.ruta))["x"].tolist(), [1.5])

    def test_quoted_header_with_both_separators_inside_keeps_the_semicolon(self):
        # Read well on main: the semicolon inside the quotes must not count.
        self.assertEqual(ss._elegir_separador('Largo;"Peso, g; neto"'), ";")
        self.escribir('Largo;"Peso, g; neto"\n1,5;2\n'.encode("utf-8"))
        self.assertEqual(list(ss.leer(str(self.ruta)).columns), ["Largo", "Peso, g; neto"])

    def test_quoted_cell_after_the_separator(self):
        # lote;"Peso, g": the comma in the second cell used to win.
        self.assertEqual(ss._elegir_separador('lote;"Peso, g"'), ";")
        self.escribir('lote;"Peso, g"\na;1,5\n'.encode("utf-8"))
        self.assertEqual(list(ss.leer(str(self.ruta)).columns), ["lote", "Peso, g"])

    def test_quoted_cells_with_escaped_quotes(self):
        self.assertEqual(ss._elegir_separador('a;"x "",y"" z"'), ";")

    def test_unquoted_commas_and_ties_keep_the_old_choice(self):
        self.assertEqual(ss._elegir_separador("a,b,c"), ",")
        self.assertEqual(ss._elegir_separador("a,b;c"), ",")
        self.assertEqual(ss._elegir_separador("a;b;c,d"), ";")
        self.assertEqual(ss._elegir_separador("a\tb\tc"), "\t")
        self.assertEqual(ss._elegir_separador("x"), ",")

    def test_long_repeated_names_are_cut_in_the_message(self):
        largo = "n" * 120
        m = self.mensaje(f"{largo},{largo}\n1,2\n".encode("utf-8"))
        self.assertNotIn(largo, m)
        self.assertIn("...", m)

    def test_header_only_excel_file(self):
        import openpyxl
        ruta = Path(self.dir.name) / "datos.xlsx"
        wb = openpyxl.Workbook()
        wb.active.append(["x", "y"])
        wb.save(ruta)
        with self.assertRaises(SystemExit) as cm:
            ss.leer(str(ruta))
        self.assertIn("no tiene filas de datos", str(cm.exception.code))


class ColumnasQueNoExisten(Base):
    def assert_columna(self, *args):
        self.escribir(b"x,y,g\n1,2,a\n2,4,a\n3,7,b\n4,9,b\n5,12,b\n")
        p = self.correr(*args[:1], str(self.ruta), *args[1:])
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIn("no existe la columna", p.stderr)

    def test_pareada(self):
        self.assert_columna("pareada", "--antes", "x", "--despues", "nada")

    def test_chi2(self):
        self.assert_columna("chi2", "--fila", "g", "--columna", "nada")

    def test_regresion(self):
        self.assert_columna("regresion", "--y", "y", "--x", "nada")

    def test_capacidad_with_a_missing_subgroup_column(self):
        self.assert_columna("capacidad", "--col", "x", "--lie", "0", "--lse", "9", "--subgrupo", "nada")

    def test_capacidad_box_cox_with_a_missing_subgroup_column(self):
        self.assert_columna("capacidad", "--col", "y", "--lie", "1", "--lse", "20", "--subgrupo", "nada",
                            "--transformacion", "box-cox")


if __name__ == "__main__":
    unittest.main()
