"""Tests for the correlacion command (issue #68).

Published example: first data set of Anscombe, "Graphs in Statistical Analysis", The American Statistician
27(1), 1973, pp. 17-21 (r = 0.816). Everything else is invented.
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scipy import stats

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"
X = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5]
Y = [8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68]


class Correlacion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def correr(self, columnas: dict, *extra, cols=None):
        p = self.dir / "d.csv"
        filas = zip(*columnas.values())
        p.write_text(",".join(columnas) + "\n" + "".join(",".join(map(str, f)) + "\n" for f in filas),
                     encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), "correlacion", str(p), "--col",
                               *(cols or columnas), "--json", *extra], capture_output=True, text=True,
                              encoding="utf-8")

    def resultado(self, columnas, *extra, **kw):
        p = self.correr(columnas, *extra, **kw)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_anscombe_matches_the_published_value_and_scipy(self):
        res = self.resultado({"x": X, "y": Y})
        par = res["pares"][0]
        self.assertAlmostEqual(par["pearson_r"], 0.816, places=3)
        self.assertEqual(res["n"], 11)
        esperado = stats.pearsonr(X, Y)
        self.assertAlmostEqual(par["pearson_p"], esperado.pvalue, places=6)
        for valor, ref in zip(par["pearson_ic95"], esperado.confidence_interval(0.95)):
            self.assertAlmostEqual(valor, ref, places=4)
        self.assertAlmostEqual(par["spearman_rho"], stats.spearmanr(X, Y).statistic, places=4)
        self.assertIn("tiende a subir", par["lectura"])
        self.assertIn("no es causa", res["nota"])

    def test_spearman_by_hand(self):
        # Ranks of y are 1, 3, 2, 5, 4: sum d^2 = 4, rho = 1 - 6*4 / (5*24) = 0.8
        par = self.resultado({"x": [1, 2, 3, 4, 5], "y": [10, 30, 20, 50, 40]})["pares"][0]
        self.assertEqual(par["spearman_rho"], 0.8)
        z, m = math.atanh(0.8), 1.959964 * math.sqrt((1 + 0.8 ** 2 / 2) / 2)
        self.assertAlmostEqual(par["spearman_ic95"][0], math.tanh(z - m), places=4)
        self.assertAlmostEqual(par["spearman_ic95"][1], math.tanh(z + m), places=4)

    def test_negative_and_perfect(self):
        par = self.resultado({"x": [1, 2, 3, 4], "y": [8, 6, 4, 2]})["pares"][0]
        self.assertEqual((par["pearson_r"], par["spearman_rho"]), (-1.0, -1.0))
        self.assertEqual(par["pearson_ic95"], [-1.0, -1.0])
        self.assertIn("tiende a bajar", par["lectura"])

    def test_three_columns_give_a_matrix_and_a_warning(self):
        res = self.resultado({"a": X, "b": Y, "c": list(range(11))})
        self.assertEqual(len(res["pares"]), 3)
        self.assertEqual(res["matriz_pearson"]["a"]["a"], 1.0)
        self.assertEqual(res["matriz_pearson"]["a"]["b"], res["matriz_pearson"]["b"]["a"])
        self.assertTrue(any("3 pares" in a for a in res["avisos"]))

    def test_curve_is_not_reported_as_no_relation(self):
        x = list(range(-5, 6))
        par = self.resultado({"x": x, "y": [v * v for v in x]})["pares"][0]
        self.assertIn("no descarta", par["lectura"])

    def test_incomplete_rows_are_left_out_for_every_pair(self):
        res = self.resultado({"x": [1, 2, 3, 4, 5], "y": [2, "", 5, 4, 6]})
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)

    def test_scatter_plot(self):
        for columnas in ({"x": X, "y": Y}, {"x": X, "y": Y, "z": X[::-1]}):
            png = self.dir / f"{len(columnas)}.png"
            self.resultado(columnas, "--grafica", str(png))
            self.assertEqual(png.read_bytes()[:4], b"\x89PNG")

    def test_errors_are_in_spanish_without_traceback(self):
        casos = [({"x": [1, 2, 3]}, None, "al menos 2 columnas"),
                 ({"x": [1, 2, 3], "y": [1, 2, 4]}, ["x", "x"], "repite"),
                 ({"x": [1, 2, 3], "y": [1, 2, 4]}, ["x", "w"], "no existe la columna"),
                 ({"x": [1, 2], "y": [1, 4]}, None, "al menos 3 filas"),
                 ({"x": [23.45] * 7, "y": list(range(7))}, None, "no varía")]
        for columnas, cols, texto in casos:
            p = self.correr(columnas, cols=cols)
            self.assertEqual(p.returncode, 1, texto)
            self.assertIn(texto, p.stderr)
            self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
