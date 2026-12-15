"""Tests for the mood command (Mood's median test, issue #174).

Expected values are worked by hand, with the arithmetic written in each test, and checked against
scipy.stats.chi2_contingency on the same table of counts. All data is invented, none comes from proyectos/.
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


class Mood(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar(self, filas, *args, json_=True):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
        extra = ["--json"] if json_ else []
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "mood", str(ruta), *args, *extra],
                              capture_output=True, encoding="utf-8")

    def correr(self, filas, *args):
        p = self.ejecutar(filas, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    @staticmethod
    def filas(**grupos):
        return ["g,x"] + [f"{n},{v}" for n, vals in grupos.items() for v in vals]

    def test_two_groups_by_hand(self):
        # A = 1 2 3 4 10 and B = 5 6 7 8 9: 10 values, overall median (5 + 6) / 2 = 5.5.
        # Above 5.5: A has {10} = 1, B has {6, 7, 8, 9} = 4. At or below: A 4, B 1. Table [[1, 4], [4, 1]].
        # Every expected count is 5 * 5 / 10 = 2.5, so chi2 = 4 * (1 - 2.5)^2 / 2.5 = 3.6 with 1 df.
        res = self.correr(self.filas(A=[1, 2, 3, 4, 10], B=[5, 6, 7, 8, 9]), "--col", "x", "--grupo", "g")
        self.assertEqual(res["mediana_global"], 5.5)
        self.assertEqual(res["tabla_de_conteos"]["valores"], [[1, 4], [4, 1]])
        self.assertAlmostEqual(res["estadistico"]["chi2"], 3.6, places=4)
        self.assertEqual(res["estadistico"]["gl"], 1)
        ref = stats.chi2_contingency(np.array([[1, 4], [4, 1]]), correction=False)
        self.assertAlmostEqual(res["p"], round(ref[1], 4), places=4)
        self.assertAlmostEqual(res["p"], 0.0578, places=4)

    def test_three_groups_by_hand_with_a_closed_form_p_value(self):
        # A = 1..4, B = 5..8, C = 9..12: median 6.5. Above: 0, 2, 4. At or below: 4, 2, 0. Every expected count is
        # 6 * 4 / 12 = 2, chi2 = (0-2)^2/2 + (4-2)^2/2 for each row = 8 with 2 df. With 2 df the survival function
        # is exp(-chi2 / 2), so p = exp(-4) = 0.018316.
        res = self.correr(self.filas(A=[1, 2, 3, 4], B=[5, 6, 7, 8], C=[9, 10, 11, 12]), "--col", "x", "--grupo", "g")
        self.assertEqual(res["mediana_global"], 6.5)
        self.assertEqual(res["tabla_de_conteos"]["valores"], [[0, 2, 4], [4, 2, 0]])
        self.assertAlmostEqual(res["estadistico"]["chi2"], 8.0, places=4)
        self.assertEqual(res["estadistico"]["gl"], 2)
        self.assertAlmostEqual(res["p"], round(math.exp(-4), 4), places=4)
        self.assertIn("rechaza H0", res["decision"])
        self.assertEqual({n: g["mediana"] for n, g in res["grupos"].items()}, {"A": 2.5, "B": 6.5, "C": 10.5})

    def test_values_equal_to_the_median_count_as_at_or_below(self):
        # A = 1 2 3, B = 3 3 3 3 9: 8 values, median 3. Above 3: A none, B {9} = 1. At or below: A 3, B 4.
        res = self.correr(self.filas(A=[1, 2, 3], B=[3, 3, 3, 3, 9]), "--col", "x", "--grupo", "g")
        self.assertEqual(res["mediana_global"], 3)
        self.assertEqual(res["tabla_de_conteos"]["valores"], [[0, 1], [3, 4]])
        self.assertTrue(any("iguales a la mediana" in n for n in res["notas"]))

    def test_small_expected_counts_are_flagged(self):
        res = self.correr(self.filas(A=[1, 2, 3, 4, 10], B=[5, 6, 7, 8, 9]), "--col", "x", "--grupo", "g")
        self.assertTrue(any("menores que 5" in n for n in res["notas"]))

    def test_large_samples_have_no_small_count_warning(self):
        a = list(range(1, 41)) + [100] * 10
        b = list(range(30, 70)) + [100] * 10
        res = self.correr(self.filas(A=a, B=b), "--col", "x", "--grupo", "g")
        self.assertFalse(any("menores que 5" in n for n in res["notas"]))

    def test_matches_scipy_on_the_same_counts(self):
        rng = np.random.default_rng(7)
        datos = {"A": rng.exponential(2, 40).round(3), "B": rng.exponential(3, 35).round(3),
                 "C": rng.exponential(2.5, 30).round(3)}
        res = self.correr(self.filas(**{k: list(v) for k, v in datos.items()}), "--col", "x", "--grupo", "g")
        todos = np.concatenate(list(datos.values()))
        mediana = np.median(todos)
        tabla = np.array([[(v > mediana).sum() for v in datos.values()], [(v <= mediana).sum() for v in datos.values()]])
        ref = stats.chi2_contingency(tabla, correction=False)
        self.assertEqual(res["tabla_de_conteos"]["valores"], tabla.tolist())
        self.assertAlmostEqual(res["estadistico"]["chi2"], ref[0], places=3)
        self.assertAlmostEqual(res["p"], ref[1], places=4)

    def test_blank_cells_are_reported_and_left_out(self):
        filas = self.filas(A=[1, 2, 3, 4, 10], B=[5, 6, 7, 8, 9]) + ["A,"]
        res = self.correr(filas, "--col", "x", "--grupo", "g")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)
        self.assertEqual(res["grupos"]["A"]["n"], 5)

    def test_when_nothing_is_above_the_median_the_test_does_not_run_and_gives_no_verdict(self):
        p = self.ejecutar(self.filas(A=[5, 5, 5], B=[5, 5, 5]), "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no se puede calcular", p.stderr)
        self.assertNotIn("decision", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_one_group_is_an_error(self):
        p = self.ejecutar(self.filas(A=[1, 2, 3]), "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("2 o más niveles", p.stderr)

    def test_missing_column_is_a_clear_error(self):
        p = self.ejecutar(self.filas(A=[1, 2], B=[3, 4]), "--col", "nada", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no existe la columna", p.stderr)

    def test_plain_output_shows_the_table_and_the_p_value(self):
        p = self.ejecutar(self.filas(A=[1, 2, 3, 4, 10], B=[5, 6, 7, 8, 9]), "--col", "x", "--grupo", "g", json_=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        for texto in ("mediana_global: 5.5", "tabla_de_conteos", "p: 0.05778"):
            self.assertIn(texto, p.stdout)


class Documentacion(unittest.TestCase):
    def test_the_guide_and_the_skill_mention_the_command(self):
        for ruta in ("conocimiento/guia-herramientas-estadisticas.md", ".claude/skills/analisis-estadistico/SKILL.md"):
            with self.subTest(archivo=ruta):
                self.assertIn("`mood`", (RAIZ / ruta).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
