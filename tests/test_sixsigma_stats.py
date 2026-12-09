"""Tests for herramientas/sixsigma_stats.py, with expected values computed by hand."""
import json
import math
import subprocess
import sys
import tempfile
import warnings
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
                                  capture_output=True, text=True, check=True)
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
        # Round to 0 decimals so 26/35 = 0.7429 shows as 1.0: the level must still be ACEPTABLE.
        from unittest import mock
        with mock.patch.object(ss, "r", lambda x, n=4: None if x is None else round(float(x), 0)):
            res = self.correr(self.tabla())
        self.assertTrue(res["conclusion"].startswith("Sistema de medición ACEPTABLE según"))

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
        self.assertEqual(res["conclusion"], "Sistema de medición ACEPTABLE según kappa todos los evaluadores "
                                            "contra el estándar = 0.7429; revisa las alertas")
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
