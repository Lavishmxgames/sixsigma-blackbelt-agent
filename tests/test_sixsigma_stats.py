"""Tests for herramientas/sixsigma_stats.py, with expected values computed by hand."""
import contextlib
import io
import json
import math
import subprocess
import sys
import tempfile
import warnings
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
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


def anderson_darling_a2_by_hand(x):
    """Independent A² for normality with only the math module (no numpy, no scipy)."""
    x = sorted(x)
    n = len(x)
    m = sum(x) / n
    s = math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))
    f = [0.5 * math.erfc(-(v - m) / (s * math.sqrt(2))) for v in x]
    return -n - sum((2 * i - 1) * (math.log(f[i - 1]) + math.log(1 - f[n - i])) for i in range(1, n + 1)) / n


# Invented data. 24 values close to normal scores around 10, plus one high value of 14.5.
# One long tail: Shapiro-Wilk rejects, Anderson-Darling does not.
DESACUERDO = [8.0, 8.5, 8.7, 8.9, 9.1, 9.2, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 10.0,
              10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.8, 10.9, 11.1, 11.3, 11.5, 14.5]
# Blom normal scores 10 + Φ⁻¹((i - 0.375) / (n + 0.25)), n = 30, rounded to 0.1.
NORMAL = [8.0, 8.4, 8.6, 8.8, 9.0, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 10.0,
          10.0, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8, 10.9, 11.0, 11.2, 11.4, 11.6, 12.0]
# Exponential quantiles -ln(1 - (i - 0.5) / 30), n = 30, rounded to 0.01: strongly skewed.
EXPONENCIAL = [round(-math.log(1 - (i - 0.5) / 30), 2) for i in range(1, 31)]


class TestNormalidad(unittest.TestCase):
    def normalidad(self, x):
        # SciPy 1.18 raises FutureWarning for anderson() without method; fail if any shows up.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            return ss.prueba_normalidad(np.array(x))

    def test_p_value_matches_published_critical_values(self):
        # D'Agostino and Stephens (1986), Table 4.7, case 3: modified A*² for 10, 5, 2.5 and 1 %.
        # anderson_darling_p takes A² and n, so A² = A*² / (1 + 0.75/n + 2.25/n²).
        n = 40
        factor = 1 + 0.75 / n + 2.25 / n ** 2
        for a_mod, alfa in [(0.631, 0.10), (0.752, 0.05), (0.873, 0.025), (1.035, 0.01)]:
            self.assertAlmostEqual(ss.anderson_darling_p(a_mod / factor, n), alfa, delta=0.001)

    def test_p_value_branches_by_hand(self):
        # exp(0.9177 - 4.279(0.5) - 1.38(0.25)) = exp(-1.5668) = 0.20872
        self.assertAlmostEqual(ss.anderson_darling_p(0.5, 10**9), 0.20872, places=4)
        # 1 - exp(-8.318 + 10.699 - 3.746125) = 1 - exp(-1.365125) = 0.74465
        self.assertAlmostEqual(ss.anderson_darling_p(0.25, 10**9), 0.74465, places=4)
        # 1 - exp(-13.436 + 10.114 - 2.2373) = 1 - exp(-5.5593) = 0.99615
        self.assertAlmostEqual(ss.anderson_darling_p(0.1, 10**9), 0.99615, places=4)

    def test_p_value_keeps_decreasing_for_huge_statistic(self):
        p = [ss.anderson_darling_p(a, 50) for a in (1, 10, 100, 200, 1000)]
        self.assertEqual(p, sorted(p, reverse=True))
        self.assertLess(p[-1], 1e-100)

    def test_tests_disagree_is_inconclusive(self):
        res = self.normalidad(DESACUERDO)
        self.assertAlmostEqual(res["anderson_darling_A2"], anderson_darling_a2_by_hand(DESACUERDO), places=4)
        self.assertAlmostEqual(res["anderson_darling_A2"], 0.5797, places=4)
        # A*² = 0.57972 (1 + 0.03 + 0.0036) = 0.59920; exp(0.9177 - 2.56397 - 0.49547) = 0.1174
        self.assertAlmostEqual(res["anderson_darling_p"], 0.1174, places=4)
        self.assertTrue(res["normal_AD"])
        self.assertFalse(res["normal_shapiro"])
        self.assertLess(res["shapiro_p"], 0.02)
        self.assertEqual(res["veredicto"], "no concluyente")
        self.assertIn("NO CONCLUYENTE", res["conclusion"])

    def test_clearly_normal(self):
        res = self.normalidad(NORMAL)
        self.assertAlmostEqual(res["anderson_darling_A2"], anderson_darling_a2_by_hand(NORMAL), places=4)
        self.assertGreater(res["anderson_darling_p"], 0.9)
        self.assertGreater(res["shapiro_p"], 0.9)
        self.assertEqual(res["veredicto"], "normal")
        self.assertIn("consistentes con una distribución normal", res["conclusion"])

    def test_clearly_not_normal(self):
        res = self.normalidad(EXPONENCIAL)
        a2 = anderson_darling_a2_by_hand(EXPONENCIAL)
        self.assertAlmostEqual(res["anderson_darling_A2"], a2, places=4)
        # A*² = 1.36049 (1 + 0.025 + 0.0025) = 1.39791; exp(1.2937 - 7.98067 + 0.03635) = 0.00129
        self.assertAlmostEqual(res["anderson_darling_p"], 0.0013, places=4)
        self.assertLess(res["shapiro_p"], 0.01)
        self.assertEqual(res["veredicto"], "no normal")

    def test_statistic_matches_scipy_when_method_is_available(self):
        from scipy import stats
        try:
            ref = stats.anderson(np.array(DESACUERDO), dist="norm", method="interpolate")
        except TypeError:
            self.skipTest("SciPy before 1.17 has no method argument")
        self.assertAlmostEqual(ss.anderson_darling_normal(np.array(DESACUERDO))[0], ref.statistic, places=8)
        # SciPy interpolates the tabulated values; different method, close answer.
        self.assertAlmostEqual(ss.anderson_darling_normal(np.array(DESACUERDO))[1], ref.pvalue, delta=0.01)

    def test_edge_cases_give_clear_messages(self):
        self.assertIsNone(self.normalidad([1.0, 2.0])["veredicto"])
        sin_variacion = self.normalidad([5.0] * 10)
        self.assertIsNone(sin_variacion["veredicto"])
        self.assertIn("no hay variación", sin_variacion["conclusion"])
        self.assertEqual(self.normalidad(NORMAL + [float("nan")])["veredicto"], "normal")

    def test_matches_statsmodels_normal_ad_on_random_samples(self):
        # statsmodels implements the same Table 4.9 formulas independently of this script.
        # Its A² uses log(F), which loses precision far in the tails (up to about 1e-6) and becomes inf
        # in the extreme ones, so the comparison allows 1e-5 and infinite cases are skipped.
        from statsmodels.stats.diagnostic import normal_ad
        rng = np.random.default_rng(20261208)
        comparados = 0
        for k in range(200):
            n = int(rng.integers(5, 200))
            x = [rng.normal(10, 2, n), rng.exponential(1, n), rng.uniform(0, 1, n), rng.standard_t(3, n)][k % 4]
            a2_ref, p_ref = normal_ad(x)
            if not np.isfinite(a2_ref) or a2_ref * (1 + 0.75 / n + 2.25 / n ** 2) > 13:
                continue  # statsmodels returns p = 0 above A*² = 13
            a2, p = ss.anderson_darling_normal(x)
            self.assertAlmostEqual(a2, a2_ref, delta=1e-5)
            self.assertAlmostEqual(p, p_ref, delta=1e-5)
            comparados += 1
        self.assertGreater(comparados, 150)

    def test_breakpoint_jumps_are_small_and_far_from_alpha(self):
        # The published fit is not exactly continuous: p jumps by about 0.0001, 0.0033 and 0.0025
        # at A*² = 0.2, 0.34 and 0.6. The 5 % decision sits at A*² = 0.752, inside the last piece.
        n = 10 ** 9
        for corte in (0.2, 0.34, 0.6):
            self.assertLess(abs(ss.anderson_darling_p(corte - 1e-9, n) - ss.anderson_darling_p(corte, n)), 0.004)
        self.assertGreater(ss.anderson_darling_p(0.6, n), 0.05)
        self.assertLess(ss.anderson_darling_p(0.76, n), 0.05)

    def test_infinite_values_are_dropped_not_judged(self):
        # Before: inf made A² and both p values None and the verdict "no normal".
        res = self.normalidad(NORMAL + [float("inf"), float("-inf")])
        self.assertEqual(res["valores_ignorados"], 2)
        self.assertAlmostEqual(res["anderson_darling_A2"], anderson_darling_a2_by_hand(NORMAL), places=4)
        self.assertEqual(res["veredicto"], "normal")

    def test_text_inf_in_the_file_is_dropped_with_the_warning(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("Y\n" + "\n".join(map(str, NORMAL)) + "\ninf\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), "normalidad", str(ruta), "--col", "Y", "--json"],
                                  capture_output=True, encoding="utf-8", check=True)
        res = json.loads(proc.stdout)
        self.assertEqual(res["n"], 30)
        self.assertEqual(res["veredicto"], "normal")
        self.assertIn("1 valores vacíos, no numéricos o infinitos", proc.stderr)

    def test_no_verdict_when_the_test_cannot_run(self):
        # 1e308 overflows the arithmetic, so no p value exists and there must be no verdict.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            res = ss.prueba_normalidad(np.array([1e308, -1e308, 0.0, 5.0]))
        self.assertIsNone(res["veredicto"])
        self.assertIn("No se pudo calcular", res["conclusion"])

    def test_above_5000_the_verdict_comes_from_anderson_darling_alone(self):
        # Blom normal scores, n = 6000, from the standard library: clearly normal.
        from statistics import NormalDist
        n = 6000
        x = [10 + NormalDist().inv_cdf((i - 0.375) / (n + 0.25)) for i in range(1, n + 1)]
        res = self.normalidad(x)
        self.assertNotIn("shapiro_p", res)
        self.assertEqual(res["veredicto"], "normal")
        self.assertIn("solo de Anderson-Darling", res["regla"])
        self.assertIn("las dos pruebas", self.normalidad(NORMAL)["regla"])

    def test_shown_p_value_never_contradicts_the_verdict(self):
        # 4 significant figures, more only when rounding would cross α = 0.05.
        self.assertEqual(ss.r_p(0.12345678), 0.1235)
        self.assertEqual(ss.r_p(0.049996), 0.049996)      # 4 figures would show 0.05
        self.assertEqual(ss.r_p(0.04999996), 0.04999996)
        self.assertEqual(ss.r_p(0.0500004), 0.05)         # 0.05 ≥ α, same side as the exact value
        self.assertEqual(ss.r_p(1e-190), 1e-190)          # 4 decimals would show 0.0
        self.assertIsNone(ss.r_p(float("nan")))
        from unittest import mock
        with mock.patch.object(ss, "anderson_darling_normal", return_value=(0.75, 0.049996)):
            res = ss.prueba_normalidad(np.array(NORMAL))
        self.assertFalse(res["normal_AD"])
        self.assertEqual(res["anderson_darling_p"], 0.049996)
        self.assertLess(res["anderson_darling_p"], ss.ALFA)

    def test_callers_read_the_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            pd.DataFrame({"Y": DESACUERDO}).to_csv(ruta, index=False)
            with warnings.catch_warnings():
                warnings.simplefilter("error", FutureWarning)
                cap = ss.cmd_capacidad(Namespace(archivo=str(ruta), col="Y", lie=7.0, lse=15.0, subgrupo=None))
                t = ss.cmd_prueba_t(Namespace(archivo=str(ruta), col="Y", grupo=None, objetivo=10.0))
        self.assertEqual(cap["normalidad"]["veredicto"], "no concluyente")
        self.assertIn("NO CONCLUYENTE", t["normalidad"])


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


class TestConstantesCarta(unittest.TestCase):
    # Rounded values of the exact constants: 3 decimals, 4 for c4. One entry follows the common
    # printed tables instead: D4(3) = 2.574, from the rounded d2 and d3 (1 + 3 * 0.888 / 1.693);
    # the exact value is 2.5746 and NIST prints 2.575. This table guards against regressions and
    # gross errors; it is not an independent source. The independent checks (NIST table, closed
    # forms, qcc) are in test_cartas_xbar_referencias.py. Columns: d2, d3, c4, A2, A3, B3, B4, D3, D4.
    TABLA = {
        2: (1.128, 0.853, 0.7979, 1.880, 2.659, 0.000, 3.267, 0.000, 3.267),
        3: (1.693, 0.888, 0.8862, 1.023, 1.954, 0.000, 2.568, 0.000, 2.574),
        4: (2.059, 0.880, 0.9213, 0.729, 1.628, 0.000, 2.266, 0.000, 2.282),
        5: (2.326, 0.864, 0.9400, 0.577, 1.427, 0.000, 2.089, 0.000, 2.114),
        6: (2.534, 0.848, 0.9515, 0.483, 1.287, 0.030, 1.970, 0.000, 2.004),
        7: (2.704, 0.833, 0.9594, 0.419, 1.182, 0.118, 1.882, 0.076, 1.924),
        8: (2.847, 0.820, 0.9650, 0.373, 1.099, 0.185, 1.815, 0.136, 1.864),
        9: (2.970, 0.808, 0.9693, 0.337, 1.032, 0.239, 1.761, 0.184, 1.816),
        10: (3.078, 0.797, 0.9727, 0.308, 0.975, 0.284, 1.716, 0.223, 1.777),
        15: (3.472, 0.756, 0.9823, 0.223, 0.789, 0.428, 1.572, 0.347, 1.653),
        20: (3.735, 0.729, 0.9869, 0.180, 0.680, 0.510, 1.490, 0.415, 1.585),
        25: (3.931, 0.708, 0.9896, 0.153, 0.606, 0.565, 1.435, 0.459, 1.541),
    }

    def test_constants_match_published_table(self):
        nombres = ("d2", "d3", "c4", "A2", "A3", "B3", "B4", "D3", "D4")
        for n, fila in self.TABLA.items():
            k = ss.constantes_carta(n)
            for nombre, publicado in zip(nombres, fila):
                # The table rounds to 3 or 4 decimals, and D3, D4 come from the rounded d2 and d3:
                # D4(3) is 2.574 in the table and 2.5746 with full precision.
                tol = 1e-4 if nombre == "c4" else 1e-3
                with self.subTest(n=n, constante=nombre):
                    self.assertAlmostEqual(k[nombre], publicado, delta=tol)

    def test_exact_values_for_n_2(self):
        # For n = 2: d2 = 2 / sqrt(pi), d3 = sqrt(2 - 4 / pi) and c4 = sqrt(2 / pi).
        k = ss.constantes_carta(2)
        self.assertAlmostEqual(k["d2"], 2 / math.sqrt(math.pi), places=9)
        self.assertAlmostEqual(k["d3"], math.sqrt(2 - 4 / math.pi), places=6)
        self.assertAlmostEqual(k["c4"], math.sqrt(2 / math.pi), places=12)

    def test_size_one_is_rejected(self):
        with self.assertRaises(ValueError):
            ss.constantes_carta(1)
        with self.assertRaises(ValueError):
            ss.constantes_s(1)


class TestXbarSRapida(ConCsv):
    def test_many_distinct_sizes_need_only_c4(self):
        # 100 subgroups of sizes 30 to 129: Xbar-S needs only c4, a closed form, so it must not
        # compute d2 and d3 (slow numerical integrals) for each size. An empty cache after the run
        # shows constantes_carta was never called; no wall clock limit, so slow CI machines pass.
        rng = np.random.default_rng(0)
        filas = [(k, y) for k in range(100) for y in rng.normal(10, 1, 30 + k)]
        ss.constantes_carta.cache_clear()
        res = ss.cmd_carta_xbar_s(Namespace(archivo=self.csv(pd.DataFrame(filas, columns=["Lote", "Y"])),
                                            col="Y", subgrupo="Lote", grafica=None))
        self.assertEqual(len(res["carta_S"]["limites_por_tamano"]), 100)
        self.assertEqual(ss.constantes_carta.cache_info().currsize, 0)


class TestCartaXbar(ConCsv):
    def correr(self, tipo, filas, grafica=None):
        df = pd.DataFrame(filas, columns=["Lote", "Y"])
        fn = ss.cmd_carta_xbar_r if tipo == "R" else ss.cmd_carta_xbar_s
        return fn(Namespace(archivo=self.csv(df), col="Y", subgrupo="Lote", grafica=grafica))

    @staticmethod
    def filas(grupos):
        return [(g, y) for g, valores in grupos for y in valores]

    def test_xbar_r_hand_calculation(self):
        # Means 10, 11, 9, 10 so the grand mean is 10; every range is 2 so Rbar = 2.
        # n = 3: A2 = 1.023, D3 = 0 and D4 = 2.575 as printed in the NIST e-Handbook 6.3.2.1 table
        # (D4 = 2.5746 before rounding). d2 = 3 / sqrt(pi) = 1.6926, exact closed form for n = 3.
        # Xbar: 10 +- 1.023 * 2 = 12.046 and 7.954. R: 2.575 * 2 = 5.150 (5.149 unrounded) and 0.
        # Sigma = 2 / 1.6926 = 1.1816.
        grupos = [(1, [9, 10, 11]), (2, [10, 11, 12]), (3, [8, 9, 10]), (4, [9, 10, 11])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["carta_Xbar"]["LC"], 10.0)
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], 12.046, delta=2e-3)
        self.assertAlmostEqual(res["carta_Xbar"]["LCI"], 7.954, delta=2e-3)
        self.assertEqual(res["carta_R"]["LC"], 2.0)
        self.assertAlmostEqual(res["carta_R"]["LCS"], 5.150, delta=2e-3)
        self.assertEqual(res["carta_R"]["LCI"], 0.0)
        self.assertAlmostEqual(res["sigma_dentro"], 1.1816, delta=1e-4)
        self.assertIn("estable", res["conclusion"])
        self.assertTrue(any("20 a 25" in av for av in res["avisos"]))

    def test_xbar_s_hand_calculation(self):
        # Each subgroup has deviations -1, +1, -1, +1: s = sqrt(4 / 3) = 1.1547. Means 10, 11, 9, 10.
        # n = 4: A3 = 1.628, B4 = 2.266, B3 = 0, c4 = 0.9213.
        # Xbar: 10 +- 1.628 * 1.1547 = 11.880 and 8.120. S: 2.266 * 1.1547 = 2.6166. Sigma = 1.1547 / 0.9213 = 1.2533.
        grupos = [(1, [9, 11, 9, 11]), (2, [10, 12, 10, 12]), (3, [8, 10, 8, 10]), (4, [9, 11, 9, 11])]
        res = self.correr("S", self.filas(grupos))
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], 11.880, delta=2e-3)
        self.assertAlmostEqual(res["carta_Xbar"]["LCI"], 8.120, delta=2e-3)
        self.assertAlmostEqual(res["carta_S"]["LC"], 1.1547, delta=1e-4)
        self.assertAlmostEqual(res["carta_S"]["LCS"], 2.6166, delta=2e-3)
        self.assertEqual(res["carta_S"]["LCI"], 0.0)
        self.assertAlmostEqual(res["sigma_dentro"], 1.2533, delta=1e-3)

    def test_xbar_s_unequal_sizes(self):
        # Minitab Sbar method. G1 = [9, 11]: n = 2, s = 1.41421. G2 = [9, 10, 11, 10]: n = 4, s = 0.81650.
        # Grand mean of the 6 values = 60 / 6 = 10.
        # h = c4^2 / (1 - c4^2): h1 = 0.63664 / 0.36336 = 1.7521, h2 = 0.84879 / 0.15121 = 5.6135.
        # sigma = (1.7521 * 1.41421 / 0.7979 + 5.6135 * 0.81650 / 0.9213) / 7.3656 = 8.0805 / 7.3656 = 1.0970.
        # Xbar UCL: n = 2, 10 + 3 * 1.0970 / sqrt(2) = 12.327; n = 4, 10 + 3 * 1.0970 / 2 = 11.646.
        # S chart for n = 4: center 0.9213 * 1.0970 = 1.0107, UCL 1.0107 + 3 * 1.0970 * sqrt(1 - 0.9213^2) = 2.2905.
        res = self.correr("S", self.filas([(1, [9, 11]), (2, [9, 10, 11, 10])]))
        self.assertAlmostEqual(res["sigma_dentro"], 1.0970, delta=1e-3)
        self.assertEqual(res["tamano_subgrupo"], "variable (2 a 4)")
        xbar = {d["n"]: d for d in res["carta_Xbar"]["limites_por_tamano"]}
        self.assertAlmostEqual(xbar[2]["LCS"], 12.327, delta=2e-3)
        self.assertAlmostEqual(xbar[4]["LCS"], 11.646, delta=2e-3)
        s4 = next(d for d in res["carta_S"]["limites_por_tamano"] if d["n"] == 4)
        self.assertAlmostEqual(s4["LC"], 1.0107, delta=1e-3)
        self.assertAlmostEqual(s4["LCS"], 2.2905, delta=2e-3)

    def test_rule_1_on_xbar(self):
        # 20 subgroups with mean 10 and one with mean 21. Grand mean 10.524, Rbar 2, A2(2) = 1.880:
        # UCL = 10.524 + 3.760 = 14.284, so only subgroup 21 is out.
        grupos = [(i, [9, 11]) for i in range(1, 21)] + [(21, [20, 22])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], [{"subgrupo": 21, "media": 21.0}])
        self.assertIn("INESTABLE", res["conclusion"])

    def test_rule_1_on_range_is_reported_first(self):
        # Rbar = (20 * 2 + 10) / 21 = 2.381, D4(2) = 3.267: UCL = 7.779, so the range 10 is out.
        grupos = [(i, [9, 11]) for i in range(1, 21)] + [(21, [5, 15])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_R_fuera_de_limites"], [{"subgrupo": 21, "rango": 10.0}])
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertIn("carta R tiene señales", res["conclusion"])

    def test_rule_2_uses_file_order(self):
        # Labels run from 20 down to 1, so the file order is not the sorted order.
        # 10 subgroups with mean 10 then 10 with mean 11; the center is 10.5 and the limits
        # 10.5 +- 3.76, so there is no rule 1 signal. Runs of 9 end at file positions 9 and 19.
        grupos = [(21 - i, [9, 11] if i <= 10 else [10, 12]) for i in range(1, 21)]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], [12, 2])

    def test_missing_values_are_skipped(self):
        filas = self.filas([(1, [9, 11, 9, 11]), (2, [10, 12, 10, 12]), (3, [8, 10, 8, 10]), (4, [9, 11, 9, 11])])
        filas += [(4, None), (None, 50)]
        res = self.correr("S", filas)
        self.assertEqual(res["n_total"], 16)
        self.assertAlmostEqual(res["carta_S"]["LC"], 1.1547, delta=1e-4)

    def test_unequal_sizes_rejected_by_xbar_r(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("R", self.filas([(1, [9, 11]), (2, [9, 10, 11])]))
        self.assertIn("carta-xbar-s", str(e.exception))

    def test_subgroup_of_one_is_rejected(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("S", self.filas([(1, [9, 11]), (2, [10])]))
        self.assertIn("carta-imr", str(e.exception))

    def test_single_subgroup_is_rejected(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("R", self.filas([(1, [9, 10, 11])]))
        self.assertIn("al menos 2 subgrupos", str(e.exception))

    def test_zero_variation_is_rejected(self):
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, self.filas([(1, [10, 10]), (2, [10, 10])]))
            self.assertIn("resolución del instrumento", str(e.exception))

    def test_large_subgroups_in_xbar_r_get_a_warning(self):
        # The threshold in the warning is the guide's 10, not the size of the data (here 12).
        grupos = [(i, list(range(12))) for i in range(1, 21)]
        res = self.correr("R", self.filas(grupos))
        aviso = next(av for av in res["avisos"] if "carta-xbar-s" in av)
        self.assertIn("de 10 o más", aviso)
        self.assertNotIn("de 12 o más", aviso)

    def test_restarting_labels_are_an_error_not_a_merge(self):
        # QA example: lots L01 to L20 on day 1, the numbering restarts on day 2 and the mean
        # shifts by +3. Merging the two L01 blocks would put the shift into the within sigma
        # and hide it, so the command must stop and name the label and its rows.
        rng = np.random.default_rng(1)
        filas = [(f"L{k:02d}", 10 + 3 * dia + y) for dia in (0, 1) for k in range(1, 21)
                 for y in rng.normal(0, 1, 5)]
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, filas)
            msg = str(e.exception)
            # L01 is in data rows 1 to 5 and 101 to 105, which are file rows 2 to 6 and 102 to 106.
            self.assertIn("'L01' (filas 2 a 6 y 102 a 106)", msg)
            self.assertIn("y 17 más", msg)
            self.assertIn("agregando la fecha", msg)

    def test_many_reappearances_give_a_short_message(self):
        # Machines M1 and M2 alternate 200 times, 2 rows each: M1 is in file rows 2 to 3, 6 to 7,
        # 10 to 11 and so on, 200 ranges. Only the first 3 ranges per label are listed.
        filas = [(m, y) for _ in range(200) for m in ("M1", "M2") for y in (9, 11)]
        with self.assertRaises(SystemExit) as e:
            self.correr("S", filas)
        msg = str(e.exception)
        self.assertIn("'M1' (filas 2 a 3, 6 a 7, 10 a 11 y 197 tramos más)", msg)
        self.assertIn("'M2' (filas 4 a 5, 8 a 9, 12 a 13 y 197 tramos más)", msg)
        self.assertLess(len(msg), 600)

    def test_unique_labels_find_the_restart_shift(self):
        # Same data with the date in the label: 40 subgroups of 5, and the +3 shift shows up.
        rng = np.random.default_rng(1)
        filas = [(f"D{dia + 1} L{k:02d}", 10 + 3 * dia + y) for dia in (0, 1) for k in range(1, 21)
                 for y in rng.normal(0, 1, 5)]
        res = self.correr("R", filas)
        self.assertEqual(res["subgrupos"], 40)
        self.assertIn("INESTABLE", res["conclusion"])

    def test_a_label_may_repeat_inside_its_own_block(self):
        # Rows of one subgroup are consecutive, even with a missing value between them.
        filas = [(1, 9), (1, None), (1, 11), (2, 10), (2, 12)]
        res = self.correr("R", filas)
        self.assertEqual(res["subgrupos"], 2)

    def test_a_label_split_by_rows_without_values_is_an_error(self):
        # A, A, then B with no values, then A, A: the two A blocks were taken at different times,
        # so they must not become one subgroup just because the B rows are dropped as missing.
        filas = [("A", 9), ("A", 11), ("B", None), ("B", None), ("A", 10), ("A", 12)]
        filas += [(f"C{k}", y) for k in range(5) for y in (9, 11)]
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, filas)
            # A is in data rows 1 to 2 and 5 to 6, which are file rows 2 to 3 and 6 to 7.
            self.assertIn("'A' (filas 2 a 3 y 6 a 7)", str(e.exception))

    def test_date_labels_are_plain_text_in_the_output(self):
        # 9 subgroups above the center, then 9 below: rule 2 ends at the 9th date.
        fechas = pd.date_range("2026-01-01", periods=18, freq="D")
        filas = [(f, y + (1 if i < 9 else -1)) for i, f in enumerate(fechas) for y in (9, 11)]
        df = pd.DataFrame(filas, columns=["Fecha", "Y"])
        ruta = Path(self.dir.name) / "fechas.xlsx"
        df.to_excel(ruta, index=False)
        res = ss.cmd_carta_xbar_r(Namespace(archivo=str(ruta), col="Y", subgrupo="Fecha", grafica=None))
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], ["2026-01-09", "2026-01-18"])
        texto = io.StringIO()
        with redirect_stdout(texto):
            ss.salida(res, como_json=False)
        self.assertIn("['2026-01-09', '2026-01-18']", texto.getvalue())
        self.assertNotIn("Timestamp", texto.getvalue())

    def test_whole_number_labels_stay_numbers_after_missing_labels(self):
        # A blank label turns the column into floats; the output still says 2, not 2.0.
        filas = [(1, 9), (1, 11), (None, 50), (2, 10), (2, 12)]
        filas += [(k, y) for k in range(3, 22) for y in (9, 11)]
        filas += [(22, 20), (22, 22)]
        res = self.correr("R", filas)
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"][0]["subgrupo"], 22)
        self.assertIsInstance(res["regla1_Xbar_fuera_de_limites"][0]["subgrupo"], int)

    def test_chart_is_saved(self):
        ruta = Path(self.dir.name) / "xbar.png"
        grupos = [(1, [9, 11]), (2, [9, 10, 11, 10]), (3, [10, 12, 11])]
        res = self.correr("S", self.filas(grupos), grafica=str(ruta))
        self.assertTrue(ruta.exists() and ruta.stat().st_size > 0)
        self.assertEqual(res["grafica"], str(ruta))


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


class TestKappa(ConCsv):
    # Hand example: 6 parts, appraisers A and B, 2 trials, standard OK for parts 1 to 3 and NOK for 4 to 6.
    # A misses part 6 in trial 2; B calls part 3 NOK in both trials.
    ESTANDAR = ["OK", "OK", "OK", "NOK", "NOK", "NOK"]
    CALIFICACIONES = {
        "A": [["OK", "OK", "OK", "NOK", "NOK", "NOK"], ["OK", "OK", "OK", "NOK", "NOK", "OK"]],
        "B": [["OK", "OK", "NOK", "NOK", "NOK", "NOK"], ["OK", "OK", "NOK", "NOK", "NOK", "NOK"]],
    }

    def tabla(self, calificaciones=None, estandar=None):
        calificaciones = calificaciones or self.CALIFICACIONES
        estandar = estandar or self.ESTANDAR
        filas = [{"Parte": p + 1, "Evaluador": ev, "Resultado": v, "Estandar": estandar[p]}
                 for ev, ensayos in calificaciones.items() for ensayo in ensayos for p, v in enumerate(ensayo)]
        return pd.DataFrame(filas)

    def correr(self, df, estandar="Estandar"):
        return ss.cmd_kappa(Namespace(archivo=self.csv(df), parte="Parte", evaluador="Evaluador",
                                      resultado="Resultado", estandar=estandar))

    def test_conclusion_uses_unrounded_kappa(self):
        # Round to 0 decimals: 23/35 = 0.6571 (B vs standard) shows as 1.0 and the global 26/35 = 0.7429
        # shows as 1.0, but B is still below 0.7 and the system must still be NO ACEPTABLE.
        from unittest import mock
        with mock.patch.object(ss, "r", lambda x, n=4: None if x is None else round(float(x), 0)):
            res = self.correr(self.tabla())
        self.assertTrue(res["conclusion"].startswith("Sistema de medición NO ACEPTABLE: evaluadores con kappa < 0.7"))

    def test_acceptable_when_every_appraiser_is_at_least_0_7(self):
        # A: 20 parts (10 OK, 10 NOK) with 1 miss, one trial. Trial vs standard: P_o = 19/20, shares OK
        # 21/40 and NOK 19/40, P_e = 802/1600, kappa = (0.95 - 0.50125) / 0.49875 = 0.8997 (acceptable).
        # B is perfect (kappa 1). Global = (0.8997 + 1) / 2 = 0.9499 (excellent). Nobody is below 0.7.
        est = ["OK"] * 10 + ["NOK"] * 10
        a = ["OK"] * 10 + ["OK"] + ["NOK"] * 9
        res = self.correr(self.tabla({"A": [a], "B": [est]}, est))
        self.assertAlmostEqual(res["cada_evaluador_vs_estandar"][0]["kappa_fleiss"], 0.8997, places=4)
        self.assertEqual(res["conclusion"], "Sistema de medición EXCELENTE según kappa todos los "
                                            "evaluadores contra el estándar = 0.9499")

    def test_hand_example(self):
        res = self.correr(self.tabla())
        dentro = {d["evaluador"]: d for d in res["dentro_de_cada_evaluador"]}
        # Fleiss within A: P_o = 5/6, p_OK = 7/12, P_e = 74/144, kappa = 23/35
        self.assertAlmostEqual(dentro["A"]["kappa_fleiss"], 23 / 35, places=4)
        self.assertAlmostEqual(dentro["A"]["pct_acuerdo"], 100 * 5 / 6, places=2)
        self.assertEqual(dentro["B"]["kappa_fleiss"], 1.0)
        vs = {d["evaluador"]: d for d in res["cada_evaluador_vs_estandar"]}
        # Minitab's Fleiss with a known standard: each trial plus the standard as 2 ratings per part,
        # then the mean over trials. A trial 1 matches the standard: kappa 1. A trial 2 misses part 6:
        # P_o = 5/6, shares OK 7/12 and NOK 5/12, P_e = 74/144, kappa = (120 - 74) / (144 - 74) = 23/35.
        # A = (1 + 23/35) / 2 = 29/35.
        self.assertAlmostEqual(vs["A"]["kappa_fleiss"], 29 / 35, places=4)
        # B calls part 3 NOK in both trials: each trial P_o = 5/6, shares OK 5/12 and NOK 7/12,
        # P_e = 74/144, kappa = 23/35, and the mean is 23/35.
        self.assertAlmostEqual(vs["B"]["kappa_fleiss"], 23 / 35, places=4)
        self.assertTrue(vs["B"]["evaluacion"].startswith("NO"))
        # Fleiss between: P_o = 29/36, p_OK = 11/24, P_e = 290/576, kappa = 87/143
        entre = res["entre_evaluadores"]
        self.assertAlmostEqual(entre["kappa_fleiss"], 87 / 143, places=4)
        self.assertAlmostEqual(entre["pct_acuerdo"], 100 * 4 / 6, places=2)
        # With 2 trials the pairwise Cohen does not apply (trials of different appraisers are not linked)
        self.assertIn("no aplica", res["pares_de_evaluadores_cohen"])
        # All vs standard: mean of the 4 trial kappas (1, 23/35, 23/35, 23/35) = 104/140 = 26/35
        todos = res["todos_vs_estandar"]
        self.assertAlmostEqual(todos["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(todos["partes_coinciden"], 4)
        # Global 26/35 is acceptable, but A (repeatability) and B (vs standard) are below 0.7: owner's rule.
        self.assertEqual(res["conclusion"],
                         "Sistema de medición NO ACEPTABLE: evaluadores con kappa < 0.7: "
                         "A (repetibilidad, kappa 0.6571), B (contra el estándar, kappa 0.6571). "
                         "Kappa todos los evaluadores contra el estándar = 0.7429 (aceptable); revisa las alertas")
        # A within 23/35, B vs standard 23/35 and between 87/143 are below 0.7; no pairwise alert.
        self.assertEqual(res["alertas"], ["Repetibilidad de A: kappa 0.6571 < 0.7",
                                          "B contra el estándar: kappa 0.6571 < 0.7",
                                          "Entre evaluadores: kappa de Fleiss 0.6084 < 0.7"])

    def test_exact_confidence_interval(self):
        res = self.correr(self.tabla())
        b = next(d for d in res["dentro_de_cada_evaluador"] if d["evaluador"] == "B")
        # 6 of 6: Minitab uses alpha, not alpha/2, at 100 %: lower = 0.05^(1/6) = 60.70 %, upper = 100 %.
        self.assertAlmostEqual(b["IC95_pct"][0], 100 * 0.05 ** (1 / 6), places=2)
        self.assertEqual(b["IC95_pct"][1], 100.0)
        # 5 of 6: two-sided, upper = F(0.975; 6, 1) = 0.975^(1/6)
        a = next(d for d in res["dentro_de_cada_evaluador"] if d["evaluador"] == "A")
        self.assertAlmostEqual(a["IC95_pct"][1], 100 * 0.975 ** (1 / 6), places=2)

    def test_interval_at_zero_and_full_agreement(self):
        # Minitab, "Methods and formulas for assessment agreement": one-sided alpha at 0 % and 100 %.
        # 30 of 30: lower = 0.05^(1/30) = 90.50 %. 0 of 30: upper = 1 - 0.05^(1/30) = 9.50 %.
        # 50 of 50: 94.18 %, as in Minitab's published Attribute Agreement Analysis example.
        self.assertEqual(ss.acuerdo(30, 30)["IC95_pct"], [90.5, 100.0])
        self.assertEqual(ss.acuerdo(0, 30)["IC95_pct"], [0.0, 9.5])
        self.assertEqual(ss.acuerdo(50, 50)["IC95_pct"], [94.18, 100.0])

    def test_matches_statsmodels(self):
        from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa
        rng = np.random.default_rng(12)
        verdad = rng.choice(["A", "B", "C"], size=30)
        calificaciones = {ev: [[v if rng.random() < 0.8 else rng.choice(["A", "B", "C"]) for v in verdad]
                               for _ in range(3)] for ev in ("X", "Y", "Z")}
        res = self.correr(self.tabla(calificaciones, list(verdad)))
        todas = np.array([ensayo for ensayos in calificaciones.values() for ensayo in ensayos]).T
        esperado = fleiss_kappa(aggregate_raters(todas)[0], method="fleiss")
        self.assertAlmostEqual(res["entre_evaluadores"]["kappa_fleiss"], esperado, places=4)
        # Minitab's appraiser vs standard: statsmodels' Fleiss on (trial, standard) pairs, mean over trials
        por_ensayo = [fleiss_kappa(aggregate_raters(np.column_stack([t, verdad]))[0], method="fleiss")
                      for t in calificaciones["X"]]
        vs = next(d for d in res["cada_evaluador_vs_estandar"] if d["evaluador"] == "X")
        self.assertAlmostEqual(vs["kappa_fleiss"], float(np.mean(por_ensayo)), places=4)

    def test_perfect_agreement(self):
        perfecto = {"A": [self.ESTANDAR] * 3, "B": [self.ESTANDAR] * 3}
        res = self.correr(self.tabla(perfecto))
        self.assertEqual(res["todos_vs_estandar"]["kappa_fleiss"], 1.0)
        self.assertEqual(res["entre_evaluadores"]["kappa_fleiss"], 1.0)
        self.assertIn("EXCELENTE", res["conclusion"])
        self.assertEqual(res["alertas"], "ninguna")

    def test_single_category_is_not_computable(self):
        todo_ok = ["OK"] * 6
        res = self.correr(self.tabla({"A": [todo_ok] * 2, "B": [todo_ok] * 2}, todo_ok))
        self.assertIsNone(res["entre_evaluadores"]["kappa_fleiss"])
        self.assertIsNone(res["todos_vs_estandar"]["kappa_fleiss"])
        self.assertIn("una sola categoría", res["conclusion"])

    def test_empty_rows_are_ignored(self):
        df = pd.concat([self.tabla(), pd.DataFrame([{"Parte": 7, "Evaluador": "A"}])], ignore_index=True)
        res = self.correr(df)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(res["diseno"]["partes"], 6)

    def test_missing_rating_is_a_clear_error(self):
        df = self.tabla()
        df.loc[0, "Resultado"] = None
        with self.assertRaises(SystemExit) as e:
            self.correr(df)
        self.assertIn("balanceado", str(e.exception))
        self.assertIn("Se esperaban 2 calificaciones y hay otro número en: parte 1, evaluador A: 1.",
                      str(e.exception))

    def test_inconsistent_standard_is_a_clear_error(self):
        df = self.tabla()
        df.loc[0, "Estandar"] = "NOK"
        with self.assertRaises(SystemExit) as e:
            self.correr(df)
        self.assertIn("estándar", str(e.exception))

    def test_numeric_labels_with_missing_standard_cells(self):
        df = self.tabla().replace({"OK": 1, "NOK": 0})
        df.loc[df["Evaluador"] == "B", "Estandar"] = None  # pandas reads the column as float: 1.0, 0.0
        res = self.correr(df)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(res["diseno"]["categorias"], ["0", "1"])

    def test_one_appraiser_one_trial_without_standard(self):
        res = self.correr(self.tabla({"A": [self.ESTANDAR]}).drop(columns="Estandar"), estandar=None)
        self.assertIn("no aplica", res["dentro_de_cada_evaluador"])
        self.assertIn("no aplica", res["entre_evaluadores"])
        self.assertIn("No se puede evaluar", res["conclusion"])

    def test_thresholds(self):
        self.assertTrue(ss.nivel_kappa(0.9).startswith("excelente"))
        self.assertTrue(ss.nivel_kappa(0.7).startswith("aceptable"))
        self.assertTrue(ss.nivel_kappa(0.6999).startswith("NO"))
        self.assertTrue(ss.nivel_kappa(None).startswith("no calculable"))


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
                              "--tamano", "N", "--json"], capture_output=True, encoding="utf-8", check=True).stdout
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
                             capture_output=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out)["DPMO"], 10_000.0)

    def test_missing_column_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("A\n1\n2\n")
            res = subprocess.run([sys.executable, str(SCRIPT), "resumen", str(ruta), "--col", "B"],
                                 capture_output=True, encoding="utf-8")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no existe la columna", res.stderr)

    def test_xbar_r_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("Lote,Y\n1,9\n1,11\n2,10\n2,12\n")
            out = subprocess.run([sys.executable, str(SCRIPT), "carta-xbar-r", str(ruta), "--col", "Y",
                                  "--subgrupo", "Lote", "--json"], capture_output=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out)["carta_Xbar"]["LC"], 10.5)


if __name__ == "__main__":
    unittest.main()
