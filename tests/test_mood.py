"""Tests for the mood command, Mood's median test (issue #174).

Expected values come from hand computation, with the arithmetic written in each test, and from scipy's
median_test on the same numbers. All data is invented, none comes from proyectos/.
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar(self, filas: list[str], *args: str):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), "mood", str(ruta), *args, "--json"],
                              capture_output=True, encoding="utf-8")

    def correr(self, filas: list[str], *args: str) -> dict:
        p = self.ejecutar(filas, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    @staticmethod
    def filas(**grupos) -> list[str]:
        return ["g,x"] + [f"{n},{v}" for n, vs in grupos.items() for v in vs]


class Mood(Base):
    ARGS = ("--col", "x", "--grupo", "g")

    def test_two_groups_split_apart(self):
        # A = 1..5 and B = 6..10. Overall median = 5.5. A has 5 values below and 0 above, B has 0 and 5.
        # Pearson chi-square of [[5, 0], [0, 5]] = n (ad - bc)^2 / (row1 row2 col1 col2) = 10 * 25^2 / 5^4 = 10.
        # With 1 degree of freedom the p value is erfc(sqrt(10 / 2)).
        res = self.correr(self.filas(A=range(1, 6), B=range(6, 11)), *self.ARGS)
        self.assertEqual(res["mediana_global"], 5.5)
        self.assertEqual(res["tabla_conteos"]["en_o_abajo_de_la_mediana_global"], [5, 0])
        self.assertEqual(res["tabla_conteos"]["arriba_de_la_mediana_global"], [0, 5])
        self.assertAlmostEqual(res["estadistico"]["chi2"], 10.0, places=4)
        self.assertEqual(res["estadistico"]["gl"], 1)
        self.assertAlmostEqual(res["p"], math.erfc(math.sqrt(5)), places=4)
        self.assertEqual(res["grupos"]["A"]["mediana"], 3.0)
        self.assertEqual(res["grupos"]["B"]["mediana"], 8.0)

    def test_ties_with_the_median_count_as_not_above(self):
        # A = 1..5 and B = 3..7. Sorted: 1 2 3 3 4 4 5 5 6 7, so the overall median is (4 + 4) / 2 = 4.
        # Above 4: A has {5} = 1 and B has {5, 6, 7} = 3. At or below 4: A has 4 and B has 2.
        # chi-square = 10 * (1*2 - 3*4)^2 / (4 * 6 * 5 * 5) = 10 * 100 / 600 = 1.6667, p = erfc(sqrt(1.6667 / 2)).
        res = self.correr(self.filas(A=range(1, 6), B=range(3, 8)), *self.ARGS)
        self.assertEqual(res["mediana_global"], 4.0)
        self.assertEqual(res["tabla_conteos"]["en_o_abajo_de_la_mediana_global"], [4, 2])
        self.assertEqual(res["tabla_conteos"]["arriba_de_la_mediana_global"], [1, 3])
        self.assertAlmostEqual(res["estadistico"]["chi2"], 10 / 6, places=4)
        self.assertAlmostEqual(res["p"], math.erfc(math.sqrt(10 / 6 / 2)), places=4)
        self.assertTrue(any("iguales a la mediana global" in n for n in res["notas"]))

    def test_three_groups(self):
        # A = 1..3, B = 4..6, C = 7..9. Overall median 5. At or below: A 3, B 2, C 0. Above: A 0, B 1, C 3.
        # Expected: below 5 * 3 / 9 = 1.6667 and above 4 * 3 / 9 = 1.3333 in each column.
        # chi-square = (1.3333^2 + 0.3333^2 + 1.6667^2) / 1.6667 + (1.3333^2 + 0.3333^2 + 1.6667^2) / 1.3333
        #            = 4.6667 / 1.6667 + 4.6667 / 1.3333 = 2.8 + 3.5 = 6.3
        # With 2 degrees of freedom the p value is exp(-chi2 / 2) = exp(-3.15).
        res = self.correr(self.filas(A=[1, 2, 3], B=[4, 5, 6], C=[7, 8, 9]), *self.ARGS)
        self.assertEqual(res["mediana_global"], 5.0)
        self.assertAlmostEqual(res["estadistico"]["chi2"], 6.3, places=4)
        self.assertEqual(res["estadistico"]["gl"], 2)
        self.assertAlmostEqual(res["p"], math.exp(-3.15), places=4)
        self.assertIn("< 0.05", res["decision"])

    def test_matches_scipy_on_skewed_response_times(self):
        # Long right tails, like response times. ties="below" and no correction is the Minitab convention.
        rng = np.random.default_rng(174)
        a = np.round(rng.lognormal(1.0, 0.9, 40), 2)
        b = np.round(rng.lognormal(1.6, 0.9, 35), 2)
        c = np.round(rng.lognormal(1.2, 0.9, 30), 2)
        chi2, p, mediana, _ = stats.median_test(a, b, c, ties="below", correction=False)
        res = self.correr(self.filas(A=a, B=b, C=c), *self.ARGS)
        self.assertAlmostEqual(res["estadistico"]["chi2"], chi2, places=3)
        self.assertAlmostEqual(res["p"], p, places=4)
        self.assertAlmostEqual(res["mediana_global"], mediana, places=4)
        self.assertEqual(sum(res["tabla_conteos"]["en_o_abajo_de_la_mediana_global"])
                         + sum(res["tabla_conteos"]["arriba_de_la_mediana_global"]), 105)

    def test_small_expected_counts_are_flagged(self):
        res = self.correr(self.filas(A=range(1, 6), B=range(6, 11)), *self.ARGS)
        self.assertTrue(any("menores que 5" in n for n in res["notas"]))

    def test_one_tie_is_singular_and_many_ties_are_counted(self):
        # A = 1 2 3, B = 3 4 5 6: the median of the 7 values is 3, and 2 of them are equal to it
        muchos = self.correr(self.filas(A=[1, 3, 3, 3, 3], B=[3, 3, 3, 8, 9]), *self.ARGS)
        self.assertEqual(muchos["mediana_global"], 3.0)
        self.assertIn("7 datos son iguales a la mediana global y se cuentan", " ".join(muchos["notas"]))
        uno = self.correr(self.filas(A=[1, 2, 3], B=[4, 5]), *self.ARGS)
        self.assertIn("1 dato es igual a la mediana global y se cuenta", " ".join(uno["notas"]))

    def test_the_text_output_without_json(self):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("\n".join(self.filas(A=range(1, 6), B=range(6, 11))) + "\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "mood", str(ruta), *self.ARGS], capture_output=True,
                           encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("mediana_global: 5.5", p.stdout)
        self.assertIn("chi2: 10.0", p.stdout)

    def test_ignored_rows_are_reported(self):
        filas = self.filas(A=range(1, 6), B=range(6, 11)) + ["B,", ",7"]
        res = self.correr(filas, *self.ARGS)
        self.assertGreaterEqual(res["filas_ignoradas"]["cantidad"], 2)
        self.assertEqual(sum(g["n"] for g in res["grupos"].values()), 10)

    def test_one_group_gives_no_verdict(self):
        p = self.ejecutar(self.filas(A=range(1, 6)), *self.ARGS)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("2 o más niveles", p.stderr)
        self.assertNotIn("decision", p.stdout)

    def test_all_values_equal_gives_no_verdict(self):
        p = self.ejecutar(self.filas(A=[5, 5, 5], B=[5, 5, 5]), *self.ARGS)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("todos los valores son iguales", p.stderr)
        self.assertNotIn("decision", p.stdout)

    def test_nothing_above_the_median_gives_no_verdict(self):
        # Median 5 and no value above it: the table has an empty row, there is nothing to test.
        p = self.ejecutar(self.filas(A=[5, 5, 5, 5, 1], B=[5, 5, 5, 5, 2]), *self.ARGS)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("ningún dato queda arriba", p.stderr)
        self.assertNotIn("decision", p.stdout)

    def test_missing_column(self):
        p = self.ejecutar(self.filas(A=[1, 2], B=[3, 4]), "--col", "z", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no existe la columna 'z'", p.stderr)


if __name__ == "__main__":
    unittest.main()
