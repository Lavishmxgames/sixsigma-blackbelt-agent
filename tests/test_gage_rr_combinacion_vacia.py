"""Tests for gage-rr when every measurement of one part and operator is ignored (issue #135).

The balance check counted only the combinations that had data, so a combination with none passed, the
interaction variance came out negative and the script ended with ValueError. Now it exits with a message
that names the combination and the file rows. All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"

BALANCEADO = ("parte,op,med\nP1,A,1.0\nP1,A,1.1\nP1,B,1.2\nP1,B,1.1\nP2,A,2.1\nP2,A,2.2\nP2,B,2.0\nP2,B,2.3\n"
              "P3,A,3.1\nP3,A,3.2\nP3,B,3.0\nP3,B,3.3\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto, *extra):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "gage-rr", str(ruta), "--parte", "parte",
                               "--operador", "op", "--medicion", "med", *extra],
                              capture_output=True, encoding="utf-8")

    def assert_limpio(self, p):
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertNotIn("ValueError", p.stderr)
        self.assertEqual(p.stdout.strip(), "")


class CombinacionSinMediciones(Base):
    def test_blank_cells_of_one_combination(self):
        # 3 parts, 2 operators, 2 trials, with both cells of P1 and A empty (rows 2 and 3 of the file).
        texto = BALANCEADO.replace("P1,A,1.0\nP1,A,1.1\n", "P1,A,\nP1,A,\n")
        p = self.correr(texto)
        self.assert_limpio(p)
        self.assertIn("parte 'P1' con operador 'A'", p.stderr)
        self.assertIn("fila 2 = vacío", p.stderr)
        self.assertIn("fila 3 = vacío", p.stderr)
        self.assertIn("no está balanceado", p.stderr)

    def test_text_cells_show_their_value(self):
        texto = BALANCEADO.replace("P2,B,2.0\nP2,B,2.3\n", "P2,B,n/d\nP2,B,roto\n")
        p = self.correr(texto)
        self.assert_limpio(p)
        self.assertIn("parte 'P2' con operador 'B'", p.stderr)
        self.assertIn("fila 8 = 'n/d'", p.stderr)
        self.assertIn("fila 9 = 'roto'", p.stderr)

    def test_combination_that_has_no_rows_in_the_file(self):
        texto = "\n".join(l for l in BALANCEADO.splitlines() if not l.startswith("P3,B")) + "\n"
        p = self.correr(texto)
        self.assert_limpio(p)
        self.assertIn("parte 'P3' con operador 'B' (no hay filas en el archivo)", p.stderr)

    def test_several_missing_combinations_are_cut(self):
        filas = ["parte,op,med"]
        for pa in "ABCDE":
            for op in ("X", "Y"):
                for _ in range(2):
                    filas.append(f"{pa},{op}," + ("" if op == "Y" and pa != "E" else "1.5"))
        p = self.correr("\n".join(filas) + "\n")
        self.assert_limpio(p)
        self.assertIn("y 1 combinaciones más", p.stderr)

    def test_the_old_check_still_reports_uneven_repetitions(self):
        texto = BALANCEADO.replace("P1,A,1.1\n", "")
        p = self.correr(texto)
        self.assert_limpio(p)
        self.assertIn("debe ser balanceado", p.stderr)


class EstudioBalanceado(Base):
    def test_balanced_study_gives_the_same_result(self):
        p = self.correr(BALANCEADO, "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res["diseno"], {"partes": 3, "operadores": 2, "repeticiones": 2})
        self.assertIn("conclusion", res)

    def test_an_ignored_cell_in_a_combination_that_keeps_data_is_not_this_error(self):
        # P1 and A keeps 1 valid value of 2: the old unbalanced message applies, not the new one.
        texto = BALANCEADO.replace("P1,A,1.1\n", "P1,A,n/d\n")
        p = self.correr(texto)
        self.assert_limpio(p)
        self.assertIn("debe ser balanceado", p.stderr)
        self.assertNotIn("ninguna medición válida", p.stderr)


if __name__ == "__main__":
    unittest.main()
