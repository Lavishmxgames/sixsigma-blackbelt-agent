"""Tests for regresion with large x values and for models that cannot be fitted (issue #134).

With x = 100000001 to 100000012 and y = 0.37 i + 5 (a perfect line) the old code gave y = 0 + 0 x, R2 = 0 and
p = nan, with both coefficients marked significant. The fit is now made on centered data. The expected
values are computed by hand: i = x - 100000000, so y = 0.37 x - 36999995, because 5 - 0.37e8 = -36999995.
All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import statsmodels.api as sm

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto: str, *args: str):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "regresion", str(ruta), *args, "--json"],
                              capture_output=True, encoding="utf-8")

    def json(self, texto, *args):
        p = self.correr(texto, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def assert_error(self, texto, mensaje, *args):
        p = self.correr(texto, *args)
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertNotIn("Warning", p.stderr)
        self.assertIn(mensaje, p.stderr)
        self.assertEqual(p.stdout.strip(), "", "a failed fit must not print coefficients")


class XGrande(Base):
    def test_issue_case_gives_the_hand_computed_line(self):
        filas = "x,y\n" + "\n".join(f"{100000000 + i},{0.37 * i + 5:.2f}" for i in range(1, 13)) + "\n"
        res = self.json(filas, "--y", "y", "--x", "x")
        coef = {c["termino"]: c for c in res["coeficientes"]}
        self.assertAlmostEqual(coef["x"]["coef"], 0.37, places=4)
        self.assertAlmostEqual(coef["const"]["coef"], -36999995.0, places=1)
        self.assertEqual(res["R2"], 1.0)
        self.assertEqual(res["R2_ajustado"], 1.0)
        self.assertTrue(coef["x"]["significativo"])
        self.assertEqual(res["correlacion_pearson"]["r"], 1.0)
        self.assertIn("0.37·x", res["ecuacion"])

    def test_excel_dates_with_noise_match_the_numpy_solution(self):
        rng = np.random.default_rng(11)
        x = 45001.0 + np.arange(30)
        y = 0.1 * x + rng.normal(0, 0.3, 30)
        filas = "x,y\n" + "\n".join(f"{a:.0f},{b:.6f}" for a, b in zip(x, np.round(y, 6))) + "\n"
        res = self.json(filas, "--y", "y", "--x", "x")
        yr = np.round(y, 6)
        pendiente, const = np.polyfit(x - x.mean(), yr, 1)[0], yr.mean() - np.polyfit(x - x.mean(), yr, 1)[0] * x.mean()
        coef = {c["termino"]: c["coef"] for c in res["coeficientes"]}
        self.assertAlmostEqual(coef["x"], pendiente, places=4)
        self.assertAlmostEqual(coef["const"], const, delta=1e-3)

    def test_failed_fit_never_marks_a_coefficient_significant(self):
        # The old result for the issue case: both coefficients significant with p = nan.
        filas = "x,y\n" + "\n".join(f"{100000000 + i},{0.37 * i + 5:.2f}" for i in range(1, 13)) + "\n"
        res = self.json(filas, "--y", "y", "--x", "x")
        for c in res["coeficientes"]:
            self.assertEqual(c["p"], c["p"], "p is not nan")


class SinCambiosEnCasosCorrectos(Base):
    def comparar(self, x_cols, y, nombres, desplazamiento=0.0):
        X = np.column_stack(x_cols) + desplazamiento
        filas = "y," + ",".join(nombres) + "\n" + "\n".join(
            f"{yy:.6f}," + ",".join(f"{v:.6f}" for v in fila) for yy, fila in zip(y, X)) + "\n"
        res = self.json(filas, "--y", "y", "--x", *nombres)
        yr = np.round(y, 6)
        Xr = np.round(X, 6)
        crudo = sm.OLS(yr, sm.add_constant(Xr)).fit()
        coef = res["coeficientes"]
        self.assertEqual([c["termino"] for c in coef], ["const", *nombres])
        for i, c in enumerate(coef):
            self.assertAlmostEqual(c["coef"], crudo.params[i], delta=max(1e-4, abs(crudo.params[i]) * 1e-4))
            self.assertAlmostEqual(c["p"], crudo.pvalues[i], delta=1e-4 + abs(crudo.pvalues[i]) * 1e-3)
            self.assertEqual(c["significativo"], bool(crudo.pvalues[i] < 0.05))
        self.assertAlmostEqual(res["R2"], crudo.rsquared, places=4)
        self.assertAlmostEqual(res["R2_ajustado"], crudo.rsquared_adj, places=4)
        self.assertAlmostEqual(res["p_modelo"], crudo.f_pvalue, delta=1e-4 + crudo.f_pvalue * 1e-3)
        self.assertEqual(res["n"], len(yr))

    def test_one_x_small_values(self):
        rng = np.random.default_rng(1)
        x = rng.uniform(0, 10, 40)
        self.comparar([x], 2.0 + 0.5 * x + rng.normal(0, 1, 40), ["x"])

    def test_two_x(self):
        rng = np.random.default_rng(2)
        a, b = rng.uniform(0, 10, 50), rng.uniform(50, 60, 50)
        self.comparar([a, b], 1.0 + 0.3 * a - 0.2 * b + rng.normal(0, 0.5, 50), ["a", "b"])

    def test_one_x_with_a_moderate_offset(self):
        rng = np.random.default_rng(3)
        x = 20000 + rng.uniform(0, 100, 40)
        self.comparar([x], 5 + 0.01 * x + rng.normal(0, 0.4, 40), ["x"])

    def test_intercept_error_is_recovered(self):
        # The intercept p value of the original scale, not of the centered fit, must be reported.
        rng = np.random.default_rng(4)
        x = rng.uniform(10, 20, 25)
        y = 3 + 0.4 * x + rng.normal(0, 3, 25)
        filas = "x,y\n" + "\n".join(f"{a:.6f},{b:.6f}" for a, b in zip(x, y)) + "\n"
        coef = {c["termino"]: c for c in self.json(filas, "--y", "y", "--x", "x")["coeficientes"]}
        crudo = sm.OLS(np.round(y, 6), sm.add_constant(np.round(x, 6))).fit()
        self.assertAlmostEqual(coef["const"]["p"], crudo.pvalues[0], places=4)


class ModelosQueNoSeAjustan(Base):
    def test_x_without_variation(self):
        self.assert_error("x,y\n5,1\n5,2\n5,3\n5,4\n", "'x' tiene todos los valores iguales", "--y", "y", "--x", "x")

    def test_y_without_variation(self):
        self.assert_error("x,y\n1,7\n2,7\n3,7\n4,7\n", "'y' tiene todos los valores iguales", "--y", "y", "--x", "x")

    def test_collinear_x(self):
        self.assert_error("a,b,y\n1,2,3\n2,4,5\n3,6,9\n4,8,10\n5,10,13\n", "colineales", "--y", "y", "--x", "a", "b")

    def test_not_enough_data(self):
        self.assert_error("x,y\n1,2\n2,3\n", "se necesitan más datos que coeficientes", "--y", "y", "--x", "x")

    def test_two_x_with_three_rows(self):
        self.assert_error("a,b,y\n1,5,2\n2,3,4\n3,9,5\n", "se necesitan más datos que coeficientes",
                          "--y", "y", "--x", "a", "b")


if __name__ == "__main__":
    unittest.main()
