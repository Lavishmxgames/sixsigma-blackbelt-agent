"""Tests for the gage bias, linearity and stability studies (issue #70).

Published data: AIAG, Measurement Systems Analysis reference manual, 4th ed., bias example (reference 6.00,
15 readings) and linearity example (5 parts, 12 readings each). The linearity results are the printed ones.
For bias only the data, mean and bias are taken from the manual: the script uses the sample standard deviation
with n - 1 degrees of freedom, checked against scipy; the manual may estimate it from the range instead.
Everything else is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"
SESGO = [5.8, 5.7, 5.9, 5.9, 6.0, 6.1, 6.0, 6.1, 6.4, 6.3, 6.0, 6.1, 6.2, 5.6, 6.0]
LINEALIDAD = {2: [2.7, 2.5, 2.4, 2.5, 2.7, 2.3, 2.5, 2.5, 2.4, 2.4, 2.6, 2.4],
              4: [5.1, 3.9, 4.2, 5.0, 3.8, 3.9, 3.9, 3.9, 3.9, 4.0, 4.1, 3.8],
              6: [5.8, 5.7, 5.9, 5.9, 6.0, 6.1, 6.0, 6.1, 6.4, 6.3, 6.0, 6.1],
              8: [7.6, 7.7, 7.8, 7.7, 7.8, 7.8, 7.8, 7.7, 7.8, 7.5, 7.6, 7.7],
              10: [9.1, 9.3, 9.5, 9.3, 9.4, 9.5, 9.5, 9.5, 9.6, 9.2, 9.3, 9.4]}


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

    def correr(self, comando: str, datos: dict, *args: str) -> dict:
        r = script(comando, self.csv(datos), *args, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def assert_error(self, comando: str, datos: dict, texto: str, *args: str):
        r = script(comando, self.csv(datos), *args)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(texto, r.stderr)
        self.assertNotIn("Traceback", r.stderr)


class Sesgo(Base):
    def test_aiag_example(self):
        res = self.correr("gage-sesgo", {"y": SESGO}, "--col", "y", "--referencia", "6")
        self.assertAlmostEqual(res["media"], 6.0067, places=4)
        self.assertAlmostEqual(res["sesgo"], 0.0067, places=4)
        self.assertAlmostEqual(res["repetibilidad_desv_est"], 0.2120, places=4)
        referencia = stats.ttest_1samp(SESGO, 6.0)
        self.assertAlmostEqual(res["p"], referencia.pvalue, places=3)
        ic = referencia.confidence_interval()
        self.assertAlmostEqual(res["ic95_sesgo"][0], ic.low - 6, places=5)
        self.assertAlmostEqual(res["ic95_sesgo"][1], ic.high - 6, places=5)
        self.assertIn("Sin evidencia de sesgo", res["conclusion"])

    def test_a_clear_bias_is_reported_with_its_direction(self):
        res = self.correr("gage-sesgo", {"y": SESGO}, "--col", "y", "--referencia", "5.5")
        self.assertIn("de más", res["conclusion"])
        self.assertIn("de menos", self.correr("gage-sesgo", {"y": SESGO}, "--col", "y",
                                              "--referencia", "6.5")["conclusion"])

    def test_base_percentages_and_poor_repeatability(self):
        res = self.correr("gage-sesgo", {"y": SESGO}, "--col", "y", "--referencia", "6", "--tolerancia", "2")
        self.assertAlmostEqual(res["base"]["repetibilidad_6s_pct"], 63.6, places=1)
        self.assertTrue(any("repetibilidad" in v for v in res["avisos"]))

    def test_poor_repeatability_is_not_a_pass(self):
        res = self.correr("gage-sesgo", {"y": SESGO}, "--col", "y", "--referencia", "6", "--tolerancia", "1")
        self.assertIn("No se puede concluir", res["conclusion"])

    def test_unusable_input_stops(self):
        self.assert_error("gage-sesgo", {"y": [6.0] * 12}, "no hay variación", "--col", "y", "--referencia", "6")
        self.assert_error("gage-sesgo", {"y": SESGO}, "mayor que 0", "--col", "y", "--referencia", "6",
                          "--tolerancia", "0")
        self.assert_error("gage-sesgo", {"y": SESGO}, "debe ser un número", "--col", "y", "--referencia", "nan")


def largo(datos: dict) -> dict:
    return {"ref": [k for k, v in datos.items() for _ in v], "y": [x for v in datos.values() for x in v]}


class Linealidad(Base):
    def test_aiag_example(self):
        res = self.correr("gage-linealidad", largo(LINEALIDAD), "--col", "y", "--referencia", "ref")
        self.assertAlmostEqual(res["pendiente"], -0.1317, places=4)
        self.assertAlmostEqual(res["intercepto"], 0.7367, places=4)
        self.assertAlmostEqual(res["R2"], 0.714, places=3)
        for fila, publicado in zip(res["por_referencia"], (0.4917, 0.125, 0.025, -0.2917, -0.6167)):
            self.assertAlmostEqual(fila["sesgo_medio"], publicado, places=4)
        self.assertFalse(res["cero_dentro_de_la_banda_95"])
        self.assertIn("Problema de linealidad", res["conclusion"])

    def test_the_fit_matches_statsmodels(self):
        d = largo(LINEALIDAD)
        m = sm.OLS(np.array(d["y"]) - d["ref"], sm.add_constant(np.array(d["ref"], dtype=float))).fit()
        res = self.correr("gage-linealidad", d, "--col", "y", "--referencia", "ref", "--variacion-proceso", "6")
        self.assertAlmostEqual(res["p_pendiente"] / m.pvalues[1], 1, places=3)
        self.assertAlmostEqual(res["p_intercepto"] / m.pvalues[0], 1, places=3)
        self.assertAlmostEqual(res["linealidad_pct"], 13.17, places=2)
        self.assertAlmostEqual(res["base"]["linealidad"], 0.79, places=5)

    def test_constant_bias_and_no_bias(self):
        ruido = [-0.1, 0.1] * 6
        sin = {k: [k + e for e in ruido] for k in (1, 2, 3, 4, 5)}
        res = self.correr("gage-linealidad", largo(sin), "--col", "y", "--referencia", "ref")
        self.assertIn("Sin evidencia de problema", res["conclusion"])
        con = {k: [k + 0.5 + e for e in ruido] for k in (1, 2, 3, 4, 5)}
        res = self.correr("gage-linealidad", largo(con), "--col", "y", "--referencia", "ref")
        self.assertIn("pero hay sesgo", res["conclusion"])

    def test_a_curved_bias_is_not_called_fine(self):
        ruido = [-0.05, 0.05] * 6
        curva = {k: [k + 0.3 * ((k - 3) ** 2 - 2) + e for e in ruido] for k in (1, 2, 3, 4, 5)}
        res = self.correr("gage-linealidad", largo(curva), "--col", "y", "--referencia", "ref")
        self.assertNotIn("Sin evidencia de problema", res["conclusion"])
        self.assertIn("curva", res["conclusion"])

    def test_a_noisy_gauge_is_not_a_pass(self):
        ruido = [-3, 3] * 6
        malo = largo({k: [k + e for e in ruido] for k in (1, 2, 3, 4, 5)})
        res = self.correr("gage-linealidad", malo, "--col", "y", "--referencia", "ref", "--tolerancia", "1")
        self.assertIn("No se puede concluir", res["conclusion"])
        self.assertTrue(any("repetibilidad" in v for v in res["avisos"]))
        sin_base = self.correr("gage-linealidad", malo, "--col", "y", "--referencia", "ref")
        self.assertTrue(any("No se evaluó" in v for v in sin_base["avisos"]))
        self.assertIn("no se evaluó la repetibilidad", sin_base["conclusion"])

    def test_a_reference_that_always_reads_the_same_wrong_value_is_named(self):
        datos = {k: [k - 0.4, k + 0.4] * 6 for k in (1, 2, 4, 5)}
        datos[3] = [3.4] * 12
        res = self.correr("gage-linealidad", largo(datos), "--col", "y", "--referencia", "ref")
        self.assertNotIn("Sin evidencia de problema", res["conclusion"])
        self.assertTrue(any("siempre la misma lectura" in v for v in res["avisos"]))

    def test_graph_and_errors(self):
        png = Path(self.dir.name) / "l.png"
        self.correr("gage-linealidad", largo(LINEALIDAD), "--col", "y", "--referencia", "ref", "--grafica", str(png))
        self.assertGreater(png.stat().st_size, 1000)
        self.assert_error("gage-linealidad", largo(LINEALIDAD), "no se pudo guardar", "--col", "y",
                          "--referencia", "ref", "--grafica", str(Path(self.dir.name) / "no" / "existe.png"))
        self.assert_error("gage-linealidad", {"ref": [2] * 5, "y": [1, 2, 3, 2, 1]}, "al menos 2 valores de referencia",
                          "--col", "y", "--referencia", "ref")
        self.assert_error("gage-linealidad", {"ref": [1, 1, 2, 2], "y": [1, 1, 2, 2]}, "no hay variación",
                          "--col", "y", "--referencia", "ref")
        self.assert_error("gage-linealidad", largo(LINEALIDAD), "dos columnas distintas",
                          "--col", "y", "--referencia", "y")


class Estabilidad(Base):
    def test_a_stable_master_and_a_shift(self):
        estable = [10 + 0.1 * ((i * 7) % 5 - 2) for i in range(25)]
        res = self.correr("gage-estabilidad", {"y": estable}, "--col", "y", "--referencia", "9.5")
        self.assertIn("Medición estable", res["conclusion"])
        self.assertAlmostEqual(res["sesgo_del_periodo"], float(np.mean(estable)) - 9.5, places=3)
        self.assertNotIn("avisos", res)
        salto = estable[:15] + [v + 2 for v in estable[15:]]
        self.assertIn("INESTABLE", self.correr("gage-estabilidad", {"y": salto}, "--col", "y")["conclusion"])

    def test_the_period_bias_survives_tiny_units(self):
        y = [0.0025 + 0.00003 + 0.000002 * ((i * 7) % 5 - 2) for i in range(30)]
        res = self.correr("gage-estabilidad", {"y": y}, "--col", "y", "--referencia", "0.0025")
        self.assertAlmostEqual(res["sesgo_del_periodo"] / (float(np.mean(y)) - 0.0025), 1, places=5)
        chicos = [1.5e-7 + 4.95e-8 + 1e-9 * ((i * 7) % 5 - 2) for i in range(30)]
        res = self.correr("gage-estabilidad", {"y": chicos, "dia": [i // 3 for i in range(30)]},
                          "--col", "y", "--subgrupo", "dia", "--referencia", "1.5e-7")
        self.assertGreater(res["sesgo_del_periodo"], 4e-8)

    def test_two_points_do_not_conclude(self):
        res = self.correr("gage-estabilidad", {"y": [1.0, 1.1]}, "--col", "y")
        self.assertIn("No se puede concluir", res["conclusion"])

    def test_it_gives_the_same_limits_as_the_control_charts(self):
        y = [10 + 0.1 * ((i * 7) % 5 - 2) for i in range(30)]
        dia = [i // 3 for i in range(30)]
        a = self.correr("gage-estabilidad", {"y": y}, "--col", "y")
        self.assertEqual(a["carta_I"], self.correr("carta-imr", {"y": y}, "--col", "y")["carta_I"])
        sub = self.correr("gage-estabilidad", {"y": y, "dia": dia}, "--col", "y", "--subgrupo", "dia")
        self.assertTrue(any("subgrupos" in v for v in sub["avisos"]))


if __name__ == "__main__":
    unittest.main()
