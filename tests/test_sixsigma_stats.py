"""Tests for herramientas/sixsigma_stats.py, with expected values computed by hand."""
import contextlib
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class ConCsv(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, df: pd.DataFrame, nombre="datos.csv") -> str:
        ruta = Path(self.dir.name) / nombre
        df.to_csv(ruta, index=False)
        return str(ruta)


class TestSigma(unittest.TestCase):
    def test_3_4_dpmo_is_six_sigma(self):
        res = ss.cmd_sigma(Namespace(defectos=34, unidades=10_000_000, oportunidades=1))
        self.assertAlmostEqual(res["DPMO"], 3.4, places=3)
        self.assertEqual(res["nivel_sigma_corto_plazo (Z+1.5)"], 6.0)

    def test_opportunities_divide_dpmo(self):
        res = ss.cmd_sigma(Namespace(defectos=50, unidades=1000, oportunidades=5))
        self.assertAlmostEqual(res["DPMO"], 10_000.0)
        self.assertAlmostEqual(res["DPU"], 0.05)


class TestCapacidad(ConCsv):
    def test_indices_match_hand_calculation(self):
        x = [9.0, 11.0] * 10  # mean 10, every moving range is 2
        ruta = self.csv(pd.DataFrame({"Y": x}))
        res = ss.cmd_capacidad(Namespace(archivo=ruta, col="Y", lie=4.0, lse=16.0, subgrupo=None))
        s_dentro = 2 / 1.128
        s_total = math.sqrt(20 / 19)
        self.assertAlmostEqual(res["corto_plazo"]["Cp"], 12 / (6 * s_dentro), places=3)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"], 6 / (3 * s_dentro), places=3)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], 12 / (6 * s_total), places=3)
        self.assertEqual(res["fuera_de_especificacion_observados"], 0)

    def test_one_sided_and_out_of_spec_count(self):
        ruta = self.csv(pd.DataFrame({"Y": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]}))
        res = ss.cmd_capacidad(Namespace(archivo=ruta, col="Y", lie=None, lse=8.5, subgrupo=None))
        self.assertIsNone(res["corto_plazo"]["Cp"])
        self.assertEqual(res["corto_plazo"]["Cpk"], res["corto_plazo"]["CPU"])
        self.assertEqual(res["fuera_de_especificacion_observados"], 2)

    def test_pooled_subgroup_sigma(self):
        df = pd.DataFrame({"Lote": [1, 1, 2, 2], "Y": [1.0, 3.0, 10.0, 12.0]})
        sigma, _ = ss.sigma_dentro(df, "Y", "Lote")
        self.assertAlmostEqual(sigma, math.sqrt(2.0))  # each subgroup has variance 2


class TestCartaIMR(ConCsv):
    def test_stable_process(self):
        # Deterministic: crosses the center line every few points and stays well inside the limits.
        ruta = self.csv(pd.DataFrame({"Y": 10 + 0.5 * np.sin(np.arange(60))}))
        res = ss.cmd_carta_imr(Namespace(archivo=ruta, col="Y", grafica=None))
        self.assertIn("estable", res["conclusion"])

    def test_detects_outlier_and_run(self):
        x = [10, 11] * 10 + [30] + [10.6] * 9
        ruta = self.csv(pd.DataFrame({"Y": x}))
        res = ss.cmd_carta_imr(Namespace(archivo=ruta, col="Y", grafica=None))
        self.assertEqual(res["regla1_puntos_fuera_de_limites"][0]["punto"], 21)
        self.assertIn("INESTABLE", res["conclusion"])


class TestGageRR(ConCsv):
    def estudio(self, sesgo_operador=0.0, ruido=0.01, semilla=0):
        rng = np.random.default_rng(semilla)
        partes = np.linspace(5, 15, 10)
        filas = []
        for p, valor in enumerate(partes, 1):
            for o, op in enumerate("ABC"):
                for _ in range(3):
                    filas.append({"Parte": p, "Operador": op,
                                  "Medicion": valor + o * sesgo_operador + rng.normal(0, ruido)})
        return self.csv(pd.DataFrame(filas))

    def correr(self, ruta, tolerancia=None):
        return ss.cmd_gage_rr(Namespace(archivo=ruta, parte="Parte", operador="Operador",
                                        medicion="Medicion", tolerancia=tolerancia))

    def test_good_gauge_is_acceptable(self):
        res = self.correr(self.estudio())
        self.assertLess(res["pct_variacion_estudio"]["Gage_RR_total"], 10)
        self.assertGreaterEqual(res["ndc"], 5)
        self.assertTrue(res["conclusion"].startswith("ACEPTABLE"))

    def test_operator_bias_shows_as_reproducibility(self):
        res = self.correr(self.estudio(sesgo_operador=2.0))
        pct = res["pct_variacion_estudio"]
        self.assertGreater(pct["Reproducibilidad"], pct["Repetibilidad"])
        self.assertTrue(res["conclusion"].startswith("NO ACEPTABLE"))

    def test_contributions_add_up_to_100(self):
        res = self.correr(self.estudio(ruido=0.5), tolerancia=20)
        c = res["pct_contribucion_varianza"]
        self.assertAlmostEqual(c["Gage_RR_total"] + c["Parte_a_parte"], 100, places=1)
        self.assertIn("pct_tolerancia_Gage_RR (6σ/tol)", res)


class TestPruebas(ConCsv):
    def test_two_sample_t_detects_difference(self):
        rng = np.random.default_rng(2)
        df = pd.DataFrame({"Turno": ["A"] * 30 + ["B"] * 30,
                           "Y": np.r_[rng.normal(10, 1, 30), rng.normal(12, 1, 30)]})
        res = ss.cmd_prueba_t(Namespace(archivo=self.csv(df), col="Y", grupo="Turno", objetivo=None))
        self.assertLess(res["p"], 0.05)

    def test_one_sample_t_on_target(self):
        df = pd.DataFrame({"Y": [9.0, 11.0] * 10})
        res = ss.cmd_prueba_t(Namespace(archivo=self.csv(df), col="Y", grupo=None, objetivo=10.0))
        self.assertAlmostEqual(res["p"], 1.0)

    def test_paired_difference(self):
        df = pd.DataFrame({"Antes": [10, 12, 11, 13, 12, 11, 10, 12],
                           "Despues": [9, 10.5, 10, 11.6, 10.4, 10, 8.8, 10.9]})
        res = ss.cmd_pareada(Namespace(archivo=self.csv(df), antes="Antes", despues="Despues"))
        self.assertLess(res["diferencia_media (después-antes)"], 0)
        self.assertLess(res["p"], 0.05)

    def test_anova_three_groups(self):
        rng = np.random.default_rng(3)
        df = pd.DataFrame({"Maquina": np.repeat(["M1", "M2", "M3"], 20),
                           "Y": np.r_[rng.normal(10, 1, 20), rng.normal(10, 1, 20), rng.normal(14, 1, 20)]})
        res = ss.cmd_anova(Namespace(archivo=self.csv(df), col="Y", grupo="Maquina"))
        self.assertLess(res["p"], 0.05)
        self.assertEqual(len(res["grupos"]), 3)

    def test_chi_square_independence(self):
        df = pd.DataFrame({"Turno": ["A"] * 100 + ["B"] * 100,
                           "Resultado": ["OK"] * 95 + ["NOK"] * 5 + ["OK"] * 70 + ["NOK"] * 30})
        res = ss.cmd_chi2(Namespace(archivo=self.csv(df), fila="Turno", columna="Resultado"))
        self.assertLess(res["p"], 0.05)
        self.assertEqual(res["gl"], 1)

    def test_regression_recovers_slope(self):
        rng = np.random.default_rng(4)
        x = np.linspace(0, 10, 50)
        df = pd.DataFrame({"X": x, "Y": 2 * x + 1 + rng.normal(0, 0.1, 50)})
        res = ss.cmd_regresion(Namespace(archivo=self.csv(df), y="Y", x=["X"]))
        pendiente = next(c for c in res["coeficientes"] if c["termino"] == "X")
        self.assertAlmostEqual(pendiente["coef"], 2.0, places=1)
        self.assertGreater(res["R2"], 0.99)


class TestCartasAtributos(ConCsv):
    def correr(self, tipo, conteos, tamanos, grafica=None):
        ruta = self.csv(pd.DataFrame({"Def": conteos, "N": tamanos}))
        if tipo == "p":
            return ss.cmd_carta_p(Namespace(archivo=ruta, defectuosos="Def", tamano="N", grafica=grafica))
        return ss.cmd_carta_u(Namespace(archivo=ruta, defectos="Def", unidades="N", grafica=grafica))

    def error(self, tipo, conteos, tamanos):
        with self.assertRaises(SystemExit) as e:
            self.correr(tipo, conteos, tamanos)
        return str(e.exception)

    def test_montgomery_example_7_1_p_chart(self):
        # Montgomery, Introduction to SQC, 7th ed., Example 7.1 (orange juice cans): 30 samples of n = 50,
        # 347 nonconforming cans. Published: pbar = 0.2313, UCL = 0.4102, LCL = 0.0524,
        # samples 15 (22 / 50 = 0.44) and 23 (24 / 50 = 0.48) are above the UCL.
        d = [12, 15, 8, 10, 4, 7, 16, 9, 14, 10, 5, 6, 17, 12, 22,
             8, 10, 5, 13, 11, 20, 18, 24, 15, 9, 12, 7, 13, 9, 6]
        res = self.correr("p", d, [50] * 30)
        self.assertEqual(res["total_defectuosos"], 347)
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.2313, delta=1e-4)
        self.assertAlmostEqual(res["carta_p"]["LCS"], 0.4102, delta=1e-4)
        self.assertAlmostEqual(res["carta_p"]["LCI"], 0.0524, delta=1e-4)
        self.assertEqual([f["muestra"] for f in res["regla1_puntos_fuera_de_limites"]], [15, 23])
        self.assertEqual(res["tamano_muestra"], 50)
        self.assertIn("INESTABLE", res["conclusion"])

    def test_montgomery_u_chart_personal_computers(self):
        # Montgomery, 7th ed., section 7.3.1, u chart for personal computers: 20 samples of 5 computers,
        # 193 defects. Published: ubar = 1.93, UCL = 3.79, LCL = 0.07, process in control.
        # 3 sqrt(1.93 / 5) = 1.8639, so UCL = 3.7939 and LCL = 0.0661.
        c = [10, 12, 8, 14, 10, 16, 11, 7, 10, 15, 9, 5, 7, 11, 12, 6, 8, 10, 7, 5]
        res = self.correr("u", c, [5] * 20)
        self.assertAlmostEqual(res["carta_u"]["LC"], 1.93, places=6)
        self.assertAlmostEqual(res["carta_u"]["LCS"], 3.7939, delta=1e-4)
        self.assertAlmostEqual(res["carta_u"]["LCI"], 0.0661, delta=1e-4)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"], "ninguno")
        self.assertIn("estable", res["conclusion"])

    def test_p_chart_variable_size_hand_calculation(self):
        # pbar = 54 / 1000 = 0.054 and pbar (1 - pbar) = 0.051084.
        # n = 100: 3 sqrt(0.051084 / 100) = 0.067805, UCL 0.121805, LCL negative so 0.
        # n = 400: 3 sqrt(0.051084 / 400) = 0.033903, UCL 0.087903, LCL 0.020097.
        # n = 300: 3 sqrt(0.051084 / 300) = 0.039147, UCL 0.093147, LCL 0.014853.
        # Sample 2: 36 / 400 = 0.09 > 0.087903, out. Sample 3: 8 / 100 = 0.08 < 0.121805, in.
        # Sample 5: 4 / 300 = 0.013333 < 0.014853, out below.
        res = self.correr("p", [4, 36, 8, 2, 4], [100, 400, 100, 100, 300])
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.054, places=9)
        self.assertEqual(res["tamano_muestra"], "variable (100 a 400)")
        lim = {d["n"]: d for d in res["carta_p"]["limites_por_tamano"]}
        self.assertAlmostEqual(lim[100]["LCS"], 0.121805, delta=2e-6)
        self.assertEqual(lim[100]["LCI"], 0.0)
        self.assertAlmostEqual(lim[400]["LCS"], 0.087903, delta=2e-6)
        self.assertAlmostEqual(lim[400]["LCI"], 0.020097, delta=2e-6)
        self.assertAlmostEqual(lim[300]["LCI"], 0.014853, delta=2e-6)
        fuera = res["regla1_puntos_fuera_de_limites"]
        self.assertEqual([f["muestra"] for f in fuera], [2, 5])
        self.assertAlmostEqual(fuera[0]["LCS"], 0.087903, delta=2e-6)
        self.assertEqual(fuera[1]["n"], 300)

    def test_u_chart_variable_size_hand_calculation(self):
        # ubar = 30 / 15 = 2. n = 4: UCL 2 + 3 sqrt(0.5) = 4.121320, and 17 / 4 = 4.25 is out.
        # n = 5: UCL 2 + 3 sqrt(0.4) = 3.897367, LCL 0.102633. n = 1: UCL 6.242641, LCL 0.
        res = self.correr("u", [2, 6, 1, 17, 4], [2, 5, 1, 4, 3])
        self.assertEqual(res["carta_u"]["LC"], 2.0)
        lim = {d["n"]: d for d in res["carta_u"]["limites_por_tamano"]}
        self.assertAlmostEqual(lim[4]["LCS"], 4.121320, delta=2e-6)
        self.assertAlmostEqual(lim[5]["LCS"], 3.897367, delta=2e-6)
        self.assertAlmostEqual(lim[5]["LCI"], 0.102633, delta=2e-6)
        self.assertEqual(lim[1]["LCI"], 0.0)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"],
                         [{"muestra": 4, "n": 4, "u": 4.25, "LCI": 0.0, "LCS": 4.12132}])

    def test_u_chart_accepts_fractional_units(self):
        # 3 defects in 1.5 m2 and 6 in 3 m2: ubar = 9 / 4.5 = 2 defects per m2.
        res = self.correr("u", [3, 6], [1.5, 3])
        self.assertEqual(res["carta_u"]["LC"], 2.0)
        self.assertEqual(res["total_unidades"], 4.5)

    def test_rule_2_run_of_nine(self):
        # 10 samples with p = 0.02 then 10 with p = 0.06, n = 100: pbar = 0.04, UCL 0.098788, LCL 0.
        # No point is out; runs of 9 on one side end at samples 9 and 19.
        res = self.correr("p", [2] * 10 + [6] * 10, [100] * 20)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"], "ninguno")
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_muestra"], [9, 19])
        self.assertIn("INESTABLE", res["conclusion"])

    def test_missing_values_keep_the_row_number(self):
        # Same data as the hand calculation with a blank row inserted as data row 2:
        # the results do not change and the signals are reported at data rows 3 and 6.
        res = self.correr("p", [4, None, 36, 8, 2, 4], [100, 100, 400, 100, 100, 300])
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.054, places=9)
        self.assertEqual(res["muestras"], 5)
        self.assertEqual([f["muestra"] for f in res["regla1_puntos_fuera_de_limites"]], [3, 6])

    def test_semicolon_decimal_comma_csv(self):
        ruta = Path(self.dir.name) / "excel.csv"
        ruta.write_text("Defectos;Unidades\n3;1,5\n6;3\n", encoding="utf-8")
        res = ss.cmd_carta_u(Namespace(archivo=str(ruta), defectos="Defectos", unidades="Unidades", grafica=None))
        self.assertEqual(res["carta_u"]["LC"], 2.0)

    def test_zero_defects_is_rejected(self):
        self.assertIn("no hay ningún defectuoso", self.error("p", [0, 0, 0], [50, 50, 50]))
        self.assertIn("no hay ningún defecto", self.error("u", [0, 0], [1, 2]))

    def test_all_defective_is_rejected(self):
        self.assertIn("todas las piezas son defectuosas", self.error("p", [50, 40], [50, 40]))

    def test_size_zero_is_rejected(self):
        msg = self.error("p", [1, 0, 2], [50, 0, 50])
        self.assertIn("mayor que 0", msg)
        self.assertIn("[2]", msg)
        self.assertIn("mayor que 0", self.error("u", [1, 2], [1, 0]))

    def test_more_defectives_than_inspected_is_rejected(self):
        self.assertIn("más defectuosos que piezas", self.error("p", [3, 60], [50, 50]))

    def test_invalid_counts_are_rejected(self):
        self.assertIn("conteo entero", self.error("p", [2.5, 3], [50, 50]))
        self.assertIn("conteo entero", self.error("u", [-1, 3], [1, 1]))
        self.assertIn("número entero de piezas", self.error("p", [2, 3], [50.5, 50]))

    def test_single_sample_is_rejected(self):
        self.assertIn("al menos 2 muestras", self.error("p", [2, None], [50, 50]))

    def test_chart_is_saved(self):
        ruta = Path(self.dir.name) / "p.png"
        res = self.correr("p", [4, 36, 8, 2, 4], [100, 400, 100, 100, 300], grafica=str(ruta))
        self.assertTrue(ruta.exists() and ruta.stat().st_size > 0)
        self.assertEqual(res["grafica"], str(ruta))

    def test_p_chart_from_the_command_line(self):
        ruta = Path(self.dir.name) / "p.csv"
        ruta.write_text("Def,N\n2,100\n6,100\n")
        out = subprocess.run([sys.executable, str(SCRIPT), "carta-p", str(ruta), "--defectuosos", "Def",
                              "--tamano", "N", "--json"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["carta_p"]["LC"], 0.04)

    def texto(self, tipo, contenido):
        ruta = Path(self.dir.name) / "texto.csv"
        ruta.write_text(contenido, encoding="utf-8")
        aviso = io.StringIO()
        with contextlib.redirect_stderr(aviso):
            if tipo == "p":
                res = ss.cmd_carta_p(Namespace(archivo=str(ruta), defectuosos="Def", tamano="N", grafica=None))
            else:
                res = ss.cmd_carta_u(Namespace(archivo=str(ruta), defectos="Def", unidades="N", grafica=None))
        return res, aviso.getvalue()

    def test_infinite_and_nan_text_are_dropped_like_blanks(self):
        # Rows with "inf", "-inf" or "nan" are not counts or sizes: they are dropped with the warning.
        # u: rows 1 and 4 remain, ubar = (2 + 4) / (1 + 1) = 3. p: rows 1 and 3 remain, pbar = 6 / 100 = 0.06.
        res, aviso = self.texto("u", "Def,N\n2,1\ninf,1\n5,-inf\n4,1\n")
        self.assertEqual(res["carta_u"]["LC"], 3.0)
        self.assertEqual(res["muestras"], 2)
        self.assertIn("2 filas", aviso)
        self.assertIn("infinito", aviso)
        res, aviso = self.texto("p", "Def,N\n2,50\ninf,50\n4,50\n3,nan\n1,inf\n")
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.06, places=12)
        self.assertEqual(res["muestras"], 2)
        self.assertIn("3 filas", aviso)

    def test_values_too_large_to_add_are_rejected(self):
        # 1e308 is finite, but 1e308 + 1e308 overflows to infinity: clear error, not a traceback.
        self.assertIn("demasiado grandes", self.error("u", [1e308, 1e308], [1, 1]))

    def test_p_chart_upper_limit_is_capped_at_1(self):
        # pbar = 4 / 8 = 0.5, n = 4: 3 sqrt(0.5 * 0.5 / 4) = 0.75, so the formula gives UCL 1.25 and
        # LCL -0.25. A proportion cannot pass 1, so UCL is 1 (qcc limits.p, Minitab) and LCL is 0.
        res = self.correr("p", [1, 3], [4, 4])
        self.assertEqual(res["carta_p"]["LC"], 0.5)
        self.assertEqual(res["carta_p"]["LCS"], 1.0)
        self.assertEqual(res["carta_p"]["LCI"], 0.0)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"], "ninguno")

    def test_p_chart_cap_with_variable_size(self):
        # pbar = 54 / 108 = 0.5. n = 4: UCL 1.25 capped to 1, LCL 0. n = 100: 3 sqrt(0.25 / 100) = 0.15,
        # UCL 0.65 and LCL 0.35, not capped. Sample 1 is 4 / 4 = 1, equal to the capped UCL and
        # not beyond it, the same result as with the uncapped 1.25: the cap does not change signals.
        res = self.correr("p", [4, 0, 50], [4, 4, 100])
        lim = {d["n"]: d for d in res["carta_p"]["limites_por_tamano"]}
        self.assertEqual(lim[4]["LCS"], 1.0)
        self.assertEqual(lim[4]["LCI"], 0.0)
        self.assertAlmostEqual(lim[100]["LCS"], 0.65, places=9)
        self.assertAlmostEqual(lim[100]["LCI"], 0.35, places=9)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"], "ninguno")


class TestCartasAtributosReferencias(ConCsv):
    """Published data sets and an independent implementation for carta-p and carta-u."""

    def correr(self, tipo, conteos, tamanos):
        ruta = self.csv(pd.DataFrame({"C": conteos, "N": tamanos}))
        if tipo == "p":
            return ss.cmd_carta_p(Namespace(archivo=ruta, defectuosos="C", tamano="N", grafica=None))
        return ss.cmd_carta_u(Namespace(archivo=ruta, defectos="C", unidades="N", grafica=None))

    def test_nist_p_chart_example_from_fractions(self):
        # NIST/SEMATECH e-Handbook, section 6.3.3.2, p chart example: 30 wafers, 50 chips each, data given as
        # fractions defective. https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc332.htm
        # The same data are Montgomery Example 7.1 (qcc data set "orangejuice", samples 1 to 30).
        # pbar = 347 / 1500 = 0.231333, 3 sqrt(pbar (1 - pbar) / 50) = 0.178906, UCL 0.410239, LCL 0.052428.
        fracciones = [0.24, 0.30, 0.16, 0.20, 0.08, 0.14, 0.32, 0.18, 0.28, 0.20,
                      0.10, 0.12, 0.34, 0.24, 0.44, 0.16, 0.20, 0.10, 0.26, 0.22,
                      0.40, 0.36, 0.48, 0.30, 0.18, 0.24, 0.14, 0.26, 0.18, 0.12]
        d = [round(f * 50) for f in fracciones]
        res = self.correr("p", d, [50] * 30)
        self.assertEqual(res["total_defectuosos"], 347)
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.231333, delta=1e-6)
        self.assertAlmostEqual(res["carta_p"]["LCS"], 0.410239, delta=2e-6)
        self.assertAlmostEqual(res["carta_p"]["LCI"], 0.052428, delta=2e-6)
        self.assertEqual([f["muestra"] for f in res["regla1_puntos_fuera_de_limites"]], [15, 23])

    def test_montgomery_example_7_1_revised_limits(self):
        # Montgomery Example 7.1 continued: samples 15 and 23 have assignable causes and are removed.
        # pbar = 301 / 1400 = 0.215, 3 sqrt(0.215 * 0.785 / 50) = 0.174297, UCL 0.389297, LCL 0.040703.
        # Sample 21 (20 / 50 = 0.40) is now above the UCL; it is data row 20 after the removal.
        d = [12, 15, 8, 10, 4, 7, 16, 9, 14, 10, 5, 6, 17, 12,
             8, 10, 5, 13, 11, 20, 18, 15, 9, 12, 7, 13, 9, 6]
        res = self.correr("p", d, [50] * 28)
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.215, places=9)
        self.assertAlmostEqual(res["carta_p"]["LCS"], 0.389297, delta=2e-6)
        self.assertAlmostEqual(res["carta_p"]["LCI"], 0.040703, delta=2e-6)
        self.assertEqual([f["muestra"] for f in res["regla1_puntos_fuera_de_limites"]], [20])

    def test_dyed_cloth_u_chart_variable_fractional_units(self):
        # Montgomery, dyed cloth example (u chart with a variable number of 50 m2 inspection units per roll).
        # Data from the qcc R package, data set "dyedcloth" (CRAN, qcc 2.7, data/dyedcloth.txt.gz).
        # ubar = 153 / 107.5 = 1.423256.
        # n = 10: 3 sqrt(1.423256 / 10) = 1.131782, UCL 2.555038, LCL 0.291474.
        # n = 8: 3 sqrt(1.423256 / 8) = 1.265371, UCL 2.688626, LCL 0.157885.
        # n = 9.5: 3 sqrt(1.423256 / 9.5) = 1.161184, UCL 2.584440, LCL 0.262072.
        # Largest point: 23 / 12.5 = 1.84 against UCL 2.435552. No signal.
        c = [14, 12, 20, 11, 7, 10, 21, 16, 19, 23]
        n = [10, 8, 13, 10, 9.5, 10, 12, 10.5, 12, 12.5]
        res = self.correr("u", c, n)
        self.assertEqual(res["total_defectos"], 153)
        self.assertEqual(res["total_unidades"], 107.5)
        self.assertEqual(res["unidades_por_muestra"], "variable (8 a 13)")
        self.assertAlmostEqual(res["carta_u"]["LC"], 1.423256, delta=1e-6)
        lim = {d["n"]: d for d in res["carta_u"]["limites_por_tamano"]}
        self.assertEqual(len(lim), 7)
        self.assertAlmostEqual(lim[10]["LCS"], 2.555038, delta=2e-6)
        self.assertAlmostEqual(lim[10]["LCI"], 0.291474, delta=2e-6)
        self.assertAlmostEqual(lim[8]["LCS"], 2.688626, delta=2e-6)
        self.assertAlmostEqual(lim[8]["LCI"], 0.157885, delta=2e-6)
        self.assertAlmostEqual(lim[9.5]["LCS"], 2.584440, delta=2e-6)
        self.assertEqual(res["regla1_puntos_fuera_de_limites"], "ninguno")
        self.assertIn("estable", res["conclusion"])

    def test_matches_an_independent_implementation(self):
        # Seeded random data with variable sizes, checked against the textbook formulas written here
        # directly: per point limits, LCL floored at 0, strict comparison, runs of 9 broken by a point
        # exactly on the center line.
        rng = np.random.default_rng(20261208)
        for tipo in ("p", "u"):
            for _ in range(25):
                m = int(rng.integers(5, 40))
                if tipo == "p":
                    n = rng.integers(5, 400, m)
                    c = rng.binomial(n, rng.uniform(0.02, 0.5))
                else:
                    n = np.round(rng.uniform(0.5, 20, m), 1)
                    c = rng.poisson(n * rng.uniform(0.2, 4))
                if c.sum() == 0:
                    continue
                res = self.correr(tipo, c, n)
                cb = c.sum() / n.sum()
                sd = np.sqrt(cb * (1 - cb) / n) if tipo == "p" else np.sqrt(cb / n)
                lcs, lci, v = cb + 3 * sd, np.clip(cb - 3 * sd, 0, None), c / n
                fuera = [i + 1 for i in range(m) if v[i] > lcs[i] or v[i] < lci[i]]
                corridas, cuenta = [], 0
                for i in range(m):
                    lado = np.sign(v[i] - cb)
                    cuenta = 0 if lado == 0 else cuenta + 1 if i and lado == np.sign(v[i - 1] - cb) else 1
                    if cuenta == 9:
                        corridas.append(i + 1)
                obtenido = res["regla1_puntos_fuera_de_limites"]
                obtenido = [] if obtenido == "ninguno" else [f["muestra"] for f in obtenido]
                self.assertEqual(obtenido, fuera)
                obtenido = res["regla2_9_seguidos_mismo_lado_termina_en_muestra"]
                self.assertEqual([] if obtenido == "ninguno" else obtenido, corridas)
                self.assertAlmostEqual(res[f"carta_{tipo}"]["LC"], cb, delta=1e-6)

    def test_point_on_the_center_line_breaks_a_run(self):
        # 21 samples of n = 100 with 105 defectives: pbar = 0.05 exactly.
        # Samples 1 to 4 and 6 to 10 are above (0.06) and sample 5 sits on the line (0.05).
        # Samples 11 to 19 are 9 below in a row (0.04), samples 20 and 21 are on the line.
        # A point on the line breaks the run, as in carta-imr and in the qcc R package, so the 9 points
        # above do not fire rule 2. Only the run below fires, at sample 19.
        conteos = [6] * 4 + [5] + [6] * 5 + [4] * 9 + [5, 5]
        res = self.correr("p", conteos, [100] * 21)
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.05, places=12)
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_muestra"], [19])

    def test_points_on_the_center_line_are_not_a_run(self):
        # 11 samples of n = 100 with 55 defectives: pbar = 0.05 exactly. Sample 1 is below (0.04),
        # sample 2 above (0.06) and samples 3 to 11 are 9 points on the line (0.05). A point on the
        # line is on neither side, so 9 of them in a row are not a rule 2 run.
        res = self.correr("p", [4, 6] + [5] * 9, [100] * 11)
        self.assertAlmostEqual(res["carta_p"]["LC"], 0.05, places=12)
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_muestra"], "ninguno")
        self.assertIn("estable", res["conclusion"])


class TestLeer(ConCsv):
    def test_single_column_csv(self):
        df = ss.leer(self.csv(pd.DataFrame({"Y": [1.5, 2.5, 3.5]})))
        self.assertEqual(list(df.columns), ["Y"])

    def test_semicolon_csv_from_spanish_excel(self):
        ruta = Path(self.dir.name) / "excel.csv"
        ruta.write_text("﻿Turno;Y\nA;1,5\nB;2\n", encoding="utf-8")
        df = ss.leer(str(ruta))
        self.assertEqual(list(df.columns), ["Turno", "Y"])
        self.assertEqual(df["Y"].tolist(), [1.5, 2.0])


class TestCli(unittest.TestCase):
    def test_json_output(self):
        out = subprocess.run([sys.executable, str(SCRIPT), "sigma", "--defectos", "10", "--unidades", "1000", "--json"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["DPMO"], 10_000.0)

    def test_missing_column_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("A\n1\n2\n")
            res = subprocess.run([sys.executable, str(SCRIPT), "resumen", str(ruta), "--col", "B"],
                                 capture_output=True, text=True)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no existe la columna", res.stderr)


if __name__ == "__main__":
    unittest.main()
