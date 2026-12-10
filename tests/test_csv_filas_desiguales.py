"""Tests for a CSV whose rows have a different number of columns (issue #103).

pandas raised a ParserError with a traceback. Now leer() exits with a Spanish message that names the file row
(row 1 is the header, the same numbering as filas_ignoradas) and the number of columns expected.
All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class CsvFilasDesiguales(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto: str, cmd: str = "capacidad"):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        args = {"capacidad": ["--col", "x", "--lie", "0", "--lse", "5", "--json"],
                "resumen": ["--col", "x", "--json"]}[cmd]
        return subprocess.run([sys.executable, str(SCRIPT), cmd, str(ruta), *args], capture_output=True, text=True)

    def assert_error_claro(self, p, *fragmentos):
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("Traceback", p.stderr)
        self.assertTrue(p.stderr.startswith("Error:"), p.stderr)
        for f in fragmentos:
            self.assertIn(f, p.stderr)

    def test_extra_column_names_row_and_expected_columns(self):
        # Header is row 1, so "2,b,extra" is row 3. The header has 2 columns and that row has 3.
        p = self.correr("x,g\n1,a\n2,b,extra\n3,a\n")
        self.assert_error_claro(p, "fila 3", "3 columnas", "encabezado tiene 2")

    def test_extra_column_in_a_later_row(self):
        p = self.correr("x,g\n1,a\n2,b\n3,a\n4,b\n5,a,z,w\n")
        self.assert_error_claro(p, "fila 6", "4 columnas", "encabezado tiene 2")

    def test_semicolon_file_with_decimal_commas(self):
        p = self.correr("x;g\n1,5;a\n2,5;b;z\n")
        self.assert_error_claro(p, "fila 3", "3 columnas", "encabezado tiene 2")

    def test_tab_separated_file(self):
        p = self.correr("x\tg\n1\ta\n2\tb\tc\n")
        self.assert_error_claro(p, "fila 3", "encabezado tiene 2")

    def test_trailing_separator_row(self):
        p = self.correr("x,g\n1,a\n,\n3,a,\n")
        self.assert_error_claro(p, "fila 4", "3 columnas")

    def test_unbalanced_quote(self):
        p = self.correr('x,g\n1,"a\n2,b\n3,a\n')
        self.assert_error_claro(p, "comillas")

    def test_extra_column_in_the_first_data_row(self):
        # pandas used to take the first column as the index and shift the data: "1,5,a" gave n=1, mean 5.0.
        # The header has 2 columns and row 2 has 3.
        p = self.correr("x,g\n1,5,a\n2,b\n3,a\n", cmd="resumen")
        self.assert_error_claro(p, "fila 2", "3 columnas", "encabezado tiene 2")

    def test_two_extra_columns_in_the_first_data_row(self):
        p = self.correr("x,g\n1,5,0,a\n2,b\n", cmd="resumen")
        self.assert_error_claro(p, "fila 2", "4 columnas", "encabezado tiene 2")

    def test_first_data_row_extra_column_with_semicolon(self):
        p = self.correr("x;g\n1;5;a\n2;b\n3;a\n")
        self.assert_error_claro(p, "fila 2", "3 columnas", "encabezado tiene 2")

    def test_first_data_row_extra_column_does_not_exit_with_zero(self):
        # kappa used to finish with code 0 on shifted data.
        ruta = Path(self.dir.name) / "k.csv"
        ruta.write_text("parte,eval,res\n1,5,A,ok\n1,B,ok\n2,A,mal\n2,B,mal\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "kappa", str(ruta), "--parte", "parte",
                            "--evaluador", "eval", "--resultado", "res", "--json"], capture_output=True, text=True)
        self.assert_error_claro(p, "fila 2", "4 columnas", "encabezado tiene 3")

    def test_same_message_in_every_command(self):
        p = self.correr("x,g\n1,a\n2,b,extra\n", cmd="resumen")
        self.assert_error_claro(p, "fila 3")

    # Cases that worked before and must keep working.
    def test_fewer_columns_in_a_row_still_reads(self):
        # Mean of 1, 2, 3 is 2. The short row "2" has an empty g, and x is still read.
        p = self.correr("x,g\n1,a\n2\n3,a\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res["n"], 3)
        self.assertAlmostEqual(res["media"], 2.0, places=6)

    def test_trailing_blank_lines_still_read(self):
        p = self.correr("x,g\n1,a\n2,b\n3,a\n\n\n")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["n"], 3)

    def test_valid_file_with_quoted_comma_still_reads(self):
        # A comma inside quotes is one cell, so every row has 2 columns.
        p = self.correr('x,g\n1,"a,b"\n2,c\n3,c\n')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertAlmostEqual(json.loads(p.stdout)["media"], 2.0, places=6)


if __name__ == "__main__":
    unittest.main()
