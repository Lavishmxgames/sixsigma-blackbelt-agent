"""Tests for a CSV whose rows have a different number of columns (issue #103).

pandas raised a ParserError with a traceback, or, when the first data row had an extra column, read the
data shifted without any error. Now leer() exits with a Spanish message that names the file row
(row 1 is the header, the same numbering as filas_ignoradas) and the number of columns expected.
Three layers: _mensaje_csv_malo with fixed pandas texts, leer() in process on real files, and a few
runs of the script as a subprocess for the exit code and the absence of a traceback. All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class MensajeCsvMalo(unittest.TestCase):
    """Fixed pandas texts (pandas 3.x), so a change in the wording is caught without reading any file."""

    def test_extra_fields_text(self):
        m = ss._mensaje_csv_malo("Error tokenizing data. C error: Expected 2 fields in line 3, saw 3\n", "datos.csv")
        self.assertEqual(m, "Error: la fila 3 de 'datos.csv' tiene 3 columnas y el encabezado tiene 2. "
                            "Revisa esa fila: una coma o separador de más, o una celda con comas sin comillas.")

    def test_extra_fields_text_with_two_digit_numbers(self):
        m = ss._mensaje_csv_malo("Error tokenizing data. C error: Expected 12 fields in line 104, saw 13\n", "a.csv")
        self.assertIn("la fila 104 de 'a.csv' tiene 13 columnas y el encabezado tiene 12", m)

    def test_unclosed_quote_text(self):
        m = ss._mensaje_csv_malo("Error tokenizing data. C error: EOF inside string starting at row 1", "datos.csv")
        self.assertTrue(m.startswith("Error: 'datos.csv' tiene unas comillas"), m)
        self.assertNotIn("fila", m)

    def test_unknown_text_falls_back_to_a_generic_message(self):
        m = ss._mensaje_csv_malo("something new from pandas", "datos.csv")
        self.assertEqual(m, "Error: no se pudo leer 'datos.csv' como CSV (something new from pandas). "
                            "Revisa que todas las filas tengan las mismas columnas.")


class LeerEnProceso(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ruta = Path(self.dir.name) / "datos.csv"

    def mensaje(self, texto: str) -> str:
        self.ruta.write_bytes(texto.encode("utf-8"))
        with self.assertRaises(SystemExit) as cm:
            ss.leer(str(self.ruta))
        return str(cm.exception.code)

    def assert_error(self, texto, fila, halladas, esperadas):
        self.assertEqual(
            self.mensaje(texto),
            f"Error: la fila {fila} de 'datos.csv' tiene {halladas} columnas y el encabezado tiene {esperadas}. "
            "Revisa esa fila: una coma o separador de más, o una celda con comas sin comillas.")

    def leer_valido(self, texto: str):
        self.ruta.write_bytes(texto.encode("utf-8"))
        return ss.leer(str(self.ruta))

    def test_extra_column_in_a_later_row(self):
        self.assert_error("x,g\n1,a\n2,b\n3,a\n4,b\n5,a,z,w\n", 6, 4, 2)

    def test_semicolon_file_with_decimal_commas(self):
        self.assert_error("x;g\n1,5;a\n2,5;b;z\n", 3, 3, 2)

    def test_tab_separated_file(self):
        self.assert_error("x\tg\n1\ta\n2\tb\tc\n", 3, 3, 2)

    def test_trailing_separator_row(self):
        self.assert_error("x,g\n1,a\n,\n3,a,\n", 4, 3, 2)

    def test_extra_column_in_the_first_data_row_with_comma(self):
        # A decimal comma "1,5" in a comma CSV. pandas used to take the first column as the index.
        self.assert_error("x,g\n1,5,a\n2,b\n3,a\n", 2, 3, 2)

    def test_extra_column_in_the_first_data_row_when_the_index_looks_default(self):
        # The first column is 0, 1, 2: pandas builds a RangeIndex(0, 3), the same as a valid file.
        self.assert_error("x,g\n0,5,a\n1,b\n2,a\n", 2, 3, 2)

    def test_two_extra_columns_in_the_first_data_row(self):
        self.assert_error("x,g\n1,5,0,a\n2,b\n", 2, 4, 2)

    def test_first_data_row_extra_column_with_semicolon(self):
        self.assert_error("x;g\n1;5;a\n2;b\n3;a\n", 2, 3, 2)

    def test_first_data_row_with_a_bom_and_crlf(self):
        self.assert_error("\ufeffx,g\r\n1,5,a\r\n2,b\r\n", 2, 3, 2)

    def test_bom_before_a_quoted_header_is_removed(self):
        # With the BOM kept, the quote is not seen as a quote and the header "x,1" would count as 2 fields.
        self.assert_error('\ufeff"x,1",g\n1,5,a\n2,b\n', 2, 3, 2)

    def test_multiline_quoted_cell_counts_records_not_lines(self):
        # The quoted cell takes file lines 3 and 4, so "3,a,EXTRA" is on file line 5 but it is record 4
        # (row 4 for Excel and for filas_ignoradas, where row 1 is the header).
        self.assert_error('x,g\n1,a\n2,"b\nc"\n3,a,EXTRA\n', 4, 3, 2)

    def test_multiline_quoted_cell_in_the_first_row_is_valid(self):
        self.assertEqual(list(self.leer_valido('x,g\n1,"a\nb"\n2,c\n')["x"]), [1, 2])

    def test_field_over_the_csv_module_limit_is_left_to_pandas(self):
        # The csv module refuses a field above 131072 characters (csv.Error). The check must not break:
        # pandas reads the file and the long cell is just text. 200000 characters, row 2.
        largo = "a" * 200000
        df = self.leer_valido(f"x,g\n1,{largo}\n2,b\n")
        self.assertEqual(list(df["x"]), [1, 2])
        self.assertEqual(len(df["g"][0]), 200000)

    def test_quoted_cell_with_crlf_inside_is_one_cell(self):
        # CRLF inside quotes belongs to the cell. Here the first data row is valid (2 fields) and the
        # error is in the next record, which is row 3. The file is opened with newline="" for the csv module.
        self.assert_error('x,g\r\n1,"a\r\nb"\r\n2,c,EXTRA\r\n', 3, 3, 2)

    def test_blank_first_line_has_its_own_message(self):
        self.assertEqual(
            self.mensaje("\nx,g\n1,a\n"),
            "Error: 'datos.csv' empieza con una línea vacía y el encabezado debe estar en la primera línea. "
            "Borra esa línea y guarda el archivo de nuevo.")

    def test_blank_first_line_with_crlf_and_bom(self):
        self.assertIn("empieza con una línea vacía", self.mensaje("\ufeff\r\nx,g\r\n1,a\r\n"))

    def test_blank_line_as_first_data_row_is_not_an_error(self):
        self.assertEqual(list(self.leer_valido("x,g\n\n1,a\n2,b\n")["x"]), [1, 2])

    def test_header_with_trailing_separator_and_matching_rows_is_valid(self):
        self.assertEqual(list(self.leer_valido("x,g,\n1,a,\n2,b,\n")["x"]), [1, 2])


class EnSubproceso(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto: str, cmd: str = "capacidad"):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        args = {"capacidad": ["--col", "x", "--lie", "0", "--lse", "5", "--json"],
                "resumen": ["--col", "x", "--json"]}[cmd]
        return subprocess.run([sys.executable, str(SCRIPT), cmd, str(ruta), *args], capture_output=True, encoding="utf-8")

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

    def test_unbalanced_quote(self):
        p = self.correr('x,g\n1,"a\n2,b\n3,a\n')
        self.assert_error_claro(p, "comillas")

    def test_same_message_in_another_command(self):
        p = self.correr("x,g\n1,a\n2,b,extra\n", cmd="resumen")
        self.assert_error_claro(p, "fila 3")

    def test_extra_column_in_the_first_data_row_in_resumen(self):
        # pandas used to read this as n=1 and mean 5.0, with no error.
        p = self.correr("x,g\n1,5,a\n2,b\n3,a\n", cmd="resumen")
        self.assert_error_claro(p, "fila 2", "3 columnas", "encabezado tiene 2")

    def test_extra_column_in_the_first_data_row_does_not_exit_with_zero(self):
        # kappa used to finish with code 0 on shifted data.
        ruta = Path(self.dir.name) / "k.csv"
        ruta.write_text("parte,eval,res\n1,5,A,ok\n1,B,ok\n2,A,mal\n2,B,mal\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "kappa", str(ruta), "--parte", "parte",
                            "--evaluador", "eval", "--resultado", "res", "--json"], capture_output=True, encoding="utf-8")
        self.assert_error_claro(p, "fila 2", "4 columnas", "encabezado tiene 3")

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
