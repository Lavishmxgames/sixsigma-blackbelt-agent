"""Tests for the binary logistic regression (issue #69). Public textbook data and invented data only."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import statsmodels.api as sm

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"


def script(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, datos: dict) -> str:
        ruta = Path(self.dir.name) / "d.csv"
        pd.DataFrame(datos).to_csv(ruta, index=False)
        return str(ruta)

    def ajustar(self, datos: dict, *args: str) -> dict:
        r = script("regresion-logistica", self.csv(datos), *args, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def assert_error(self, datos: dict, texto: str, *args: str):
        r = script("regresion-logistica", self.csv(datos), *args)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(texto, r.stderr)
        self.assertNotIn("Traceback", r.stderr)


class EjemploPublicado(Base):
    """Spector and Mazzeo (1980), as reported in Greene, Econometric Analysis, binary choice chapter:
    logit of GRADE on GPA, TUCE and PSI. The data ship with statsmodels."""

    def setUp(self):
        super().setUp()
        self.d = sm.datasets.spector.load_pandas().data
        self.res = self.ajustar(self.d.to_dict("list"), "--y", "GRADE", "--x", "GPA", "TUCE", "PSI")

    def test_coefficients_and_fit_match_the_published_values(self):
        coef = {c["termino"]: c["coef"] for c in self.res["coeficientes"]}
        for termino, publicado in (("const", -13.021), ("GPA", 2.826), ("TUCE", 0.095), ("PSI", 2.379)):
            self.assertAlmostEqual(coef[termino], publicado, places=3)
        self.assertAlmostEqual(self.res["log_verosimilitud"], -12.890, places=3)
        self.assertAlmostEqual(self.res["pseudo_R2_McFadden"], 0.374, places=3)

    def test_errors_p_values_and_intervals_match_statsmodels(self):
        m = sm.Logit(self.d["GRADE"], sm.add_constant(self.d[["GPA", "TUCE", "PSI"]])).fit(disp=0)
        for c in self.res["coeficientes"]:
            self.assertAlmostEqual(c["error_estandar"], m.bse[c["termino"]], places=4)
            self.assertAlmostEqual(c["p"] / m.pvalues[c["termino"]], 1, places=3)
        ic = m.conf_int()
        for o in self.res["razones_de_momios"]:
            v = o["variable"]
            self.assertAlmostEqual(o["razon_de_momios"] / math.exp(m.params[v]), 1, places=3)
            self.assertAlmostEqual(o["ic95_bajo"] / math.exp(ic.loc[v, 0]), 1, places=3)
            self.assertAlmostEqual(o["ic95_alto"] / math.exp(ic.loc[v, 1]), 1, places=3)
        self.assertAlmostEqual(self.res["p_modelo"] / m.llr_pvalue, 1, places=3)

    def test_the_classification_table_matches_statsmodels(self):
        m = sm.Logit(self.d["GRADE"], sm.add_constant(self.d[["GPA", "TUCE", "PSI"]])).fit(disp=0)
        tabla = m.pred_table()
        t = self.res["tabla_de_clasificacion"]
        self.assertEqual([t["no_evento_predicho_no_evento"], t["no_evento_predicho_evento"],
                          t["evento_predicho_no_evento"], t["evento_predicho_evento"]],
                         [int(v) for v in tabla.ravel()])

    def test_it_reads_the_odds_in_spanish_and_warns_about_few_events(self):
        self.assertIn("las posibilidades (momios) de '1' suben", self.res["lectura"][0])
        self.assertIn("por cada unidad más se multiplican por 16.88", self.res["lectura"][0])
        self.assertIn("sin evidencia", self.res["lectura"][1])
        self.assertIn("Pocos eventos por variable", self.res["advertencias"][0])


X = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] * 4
Y = ([0, 0, 0, 1, 0, 1, 0, 1, 1, 1] + [0, 0, 1, 0, 0, 1, 1, 1, 1, 1]) * 2


class Entradas(Base):
    def test_text_results_need_exito_and_flipping_it_flips_the_sign(self):
        datos = {"x": X, "y": ["mal" if v else "bien" for v in Y]}
        self.assert_error(datos, "indica con --exito", "--y", "y", "--x", "x")
        mal = self.ajustar(datos, "--y", "y", "--x", "x", "--exito", "mal")
        bien = self.ajustar(datos, "--y", "y", "--x", "x", "--exito", "bien")
        self.assertAlmostEqual(mal["coeficientes"][1]["coef"], -bien["coeficientes"][1]["coef"], places=5)
        self.assertIn("suben", mal["lectura"][0])
        self.assertIn("bajan", bien["lectura"][0])

    def test_a_large_offset_gives_the_same_slope(self):
        base = self.ajustar({"x": X, "y": Y}, "--y", "y", "--x", "x")
        lejos = self.ajustar({"x": [100000000 + v for v in X], "y": Y}, "--y", "y", "--x", "x")
        self.assertAlmostEqual(base["coeficientes"][1]["coef"], lejos["coeficientes"][1]["coef"], places=5)

    def test_complete_and_quasi_complete_separation_stop(self):
        for nombre, x, y in (("completa", [1, 2, 3, 4, 5, 6], [0, 0, 0, 1, 1, 1]),
                             ("casi", [1, 2, 3, 3, 4, 5], [0, 0, 0, 1, 1, 1])):
            with self.subTest(nombre):
                self.assert_error({"x": x, "y": y}, "hay separación", "--y", "y", "--x", "x")

    def test_collinear_columns_stop_and_correlated_ones_warn(self):
        self.assert_error({"a": X, "b": [2 * v for v in X], "y": Y}, "colineales", "--y", "y", "--x", "a", "b")
        casi = [v + (i % 3) for i, v in enumerate(X)]
        res = self.ajustar({"a": X, "b": casi, "y": Y}, "--y", "y", "--x", "a", "b")
        self.assertTrue(any("VIF" in v for v in res["advertencias"]), res["advertencias"])

    def test_other_unusable_inputs_stop(self):
        self.assert_error({"x": X, "y": [v % 3 for v in X]}, "exactamente 2 resultados", "--y", "y", "--x", "x")
        self.assert_error({"x": [5] * 40, "y": Y}, "todos los valores iguales", "--y", "y", "--x", "x")
        self.assert_error({"x": X, "y": Y}, "no aparece", "--y", "y", "--x", "x", "--exito", "si")
        self.assert_error({"x": X, "y": Y}, "repite una columna", "--y", "y", "--x", "x", "x")

    def test_blank_cells_are_dropped_and_reported(self):
        res = self.ajustar({"x": [None, *X[1:]], "y": [*Y[:-1], None]}, "--y", "y", "--x", "x")
        self.assertEqual(res["n"], len(X) - 2)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 2)


class LecturaQueNoEnganya(Base):
    def test_a_near_perfect_cause_is_not_called_without_evidence(self):
        temp = list(range(1, 41))
        temp[19], temp[20] = 20.5, 20.0
        res = self.ajustar({"temp": temp, "falla": [0] * 20 + [1] * 20}, "--y", "falla", "--x", "temp")
        fila = res["coeficientes"][1]
        self.assertGreater(fila["p"], 0.05)
        self.assertLess(fila["p_razon_de_verosimilitud"], 1e-6)
        self.assertTrue(fila["significativo"])
        self.assertIn("no coinciden", res["lectura"][0])
        self.assertNotIn("sin evidencia de que cambie", res["lectura"][0])
        self.assertTrue(any("no coinciden" in v for v in res["advertencias"]))

    def test_with_one_x_the_likelihood_ratio_p_is_the_model_p(self):
        res = self.ajustar({"x": X, "y": Y}, "--y", "y", "--x", "x")
        self.assertEqual(res["coeficientes"][1]["p_razon_de_verosimilitud"], res["p_modelo"])

    def test_odds_ratios_never_read_as_one_or_zero_because_of_the_unit(self):
        for nombre, escala, base in (("grande", 10000.0, 0.0), ("pequeña", 0.0001, 5.0), ("invertida", -0.0001, 5.0)):
            with self.subTest(nombre):
                res = self.ajustar({"x": [base + escala * v for v in X], "y": Y}, "--y", "y", "--x", "x")
                o = res["razones_de_momios"][0]
                for campo in ("razon_de_momios", "ic95_bajo", "ic95_alto"):
                    self.assertNotIn(o[campo], (0.0, 1.0))
                self.assertIn("por cada desviación estándar", res["lectura"][0])
                self.assertGreater(o["razon_de_momios_por_desviacion_estandar"], 0)

    def test_a_text_x_is_named(self):
        self.assert_error({"x": ["A", "B"] * 20, "y": Y}, "'x' no tiene números", "--y", "y", "--x", "x")


if __name__ == "__main__":
    unittest.main()
