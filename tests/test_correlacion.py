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

    def test_spearman_interval_and_p_with_11_rows(self):
        res = self.resultado({"x": X, "y": Y})
        par = res["pares"][0]
        rho, p = stats.spearmanr(X, Y)
        self.assertAlmostEqual(par["spearman_p"], p, places=6)
        z, m = math.atanh(rho), 1.959964 * math.sqrt((1 + rho ** 2 / 2) / 8)
        self.assertAlmostEqual(par["spearman_ic95"][0], math.tanh(z - m), places=4)
        self.assertAlmostEqual(par["spearman_ic95"][1], math.tanh(z + m), places=4)
        self.assertEqual((par["x"], par["y"]), ("x", "y"))
        self.assertNotIn("avisos", res)

    def test_few_rows_use_the_exact_spearman_p(self):
        # Ranks of y 1, 2, 3, 5, 4: rho = 1 - 6*2/120 = 0.9; 10 of the 120 orderings reach |rho| >= 0.9
        par = self.resultado({"x": [1, 2, 3, 4, 5], "y": [10, 20, 30, 50, 40]})["pares"][0]
        self.assertEqual(par["spearman_rho"], 0.9)
        self.assertAlmostEqual(par["spearman_p"], 10 / 120, places=4)
        self.assertIsNone(par["spearman_ic95"])
        self.assertNotIn("Hay correlación", par["lectura"])
        self.assertIn("No se puede concluir", par["lectura"])

    def test_three_and_four_rows_never_conclude(self):
        for x, y, p in (([1, 2, 3, 4], [5.0, 6.1, 6.9, 8.0], 2 / 24), ([1, 2, 3], [2, 4, 6], 2 / 6)):
            res = self.resultado({"x": x, "y": y})
            par = res["pares"][0]
            self.assertAlmostEqual(par["spearman_p"], p, places=4)
            self.assertIn("No se puede concluir", par["lectura"])
            self.assertTrue(any("menos de 10" in a for a in res["avisos"]))
        self.assertIsNone(par["pearson_ic95"])

    def test_negative_and_perfect(self):
        par = self.resultado({"x": [1, 2, 3, 4, 5, 6], "y": [12, 10, 8, 6, 4, 2]})["pares"][0]
        self.assertEqual((par["pearson_r"], par["spearman_rho"], par["r2"]), (-1.0, -1.0, 1.0))
        self.assertEqual(par["pearson_ic95"], [-1.0, -1.0])
        self.assertIn("tiende a bajar", par["lectura"])
        self.assertIn("Mira la gráfica", par["lectura"])

    def test_outlier_and_opposite_signs_do_not_conclude(self):
        for x, y in (([1, 2, 3, 4, 5, 6, 7, 8, 9, 100], [5, 3, 8, 1, 9, 2, 7, 4, 6, 100]),
                     (list(range(1, 21)) + [200], list(range(20, 0, -1)) + [200])):
            self.assertIn("no coinciden", self.resultado({"x": x, "y": y})["pares"][0]["lectura"])

    def test_huge_offset_keeps_the_variation(self):
        # Whole numbers, so every pandas version reads them exactly: decimals this long are rounded by the
        # CSV reader of the oldest supported pandas before any calculation
        y = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
        res = self.resultado({"x": [8999999999999900 + v for v in y], "y": y, "z": y[::-1]})
        self.assertEqual(res["pares"][0]["pearson_r"], 1.0)
        self.assertEqual(res["matriz_pearson"]["x"]["y"], 1.0)

    def test_three_columns_give_a_matrix_and_a_warning(self):
        res = self.resultado({"a": X, "b": Y, "c": list(range(11))})
        self.assertEqual(len(res["pares"]), 3)
        self.assertEqual(res["matriz_pearson"]["a"]["a"], 1.0)
        self.assertEqual(res["matriz_pearson"]["a"]["b"], res["matriz_pearson"]["b"]["a"])
        self.assertTrue(any("3 pares" in a for a in res["avisos"]))
        self.assertAlmostEqual(res["matriz_spearman"]["a"]["b"], stats.spearmanr(X, Y).statistic, places=4)
        self.assertNotEqual(res["matriz_spearman"]["a"]["b"], res["matriz_pearson"]["a"]["b"])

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

    def test_true_false_column(self):
        defecto = ["FALSE"] * 6 + ["TRUE"] * 6
        res = self.resultado({"temp": list(range(12)), "defecto": defecto})
        esperado = stats.pearsonr(range(12), [0] * 6 + [1] * 6).statistic
        self.assertAlmostEqual(res["pares"][0]["pearson_r"], esperado, places=4)

    def test_one_huge_value_does_not_flatten_the_rest(self):
        x, y = [10 ** 17] + list(range(1, 12)), list(range(1, 13))
        par = self.resultado({"x": x, "y": y})["pares"][0]
        self.assertAlmostEqual(par["spearman_rho"], stats.spearmanr(x, y).statistic, places=4)

    def test_perfect_rank_correlation_explains_the_missing_interval(self):
        res = self.resultado({"x": list(range(12)), "y": [v ** 3 for v in range(12)]})
        self.assertIsNone(res["pares"][0]["spearman_ic95"])
        self.assertTrue(any("|rho| = 1" in a for a in res["avisos"]))

    def test_plot_problems_keep_the_result(self):
        res = self.resultado({"x": X, "y": Y}, "--grafica", str(self.dir / "no" / "hay" / "g.png"))
        self.assertIn("No se pudo guardar", res["grafica_error"])
        self.assertEqual(res["n"], 11)
        res = self.resultado({"Precio $x_$": X, "y": Y}, "--grafica", str(self.dir / "salida"))
        self.assertTrue(res["grafica"].endswith("salida.png"))
        self.assertTrue(Path(res["grafica"]).exists())

    def test_plot_of_9_columns_is_refused(self):
        p = self.correr({f"c{i}": X for i in range(9)}, "--grafica", str(self.dir / "g.png"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("hasta 8", p.stderr)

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
