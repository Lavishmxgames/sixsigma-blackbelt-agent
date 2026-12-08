"""Tests for capability with non-normal data: Box-Cox and the ISO 22514-2 percentile method.

Expected values are computed by hand with the math module, or with a maximum likelihood fit solved
here from its own equations, never with the functions under test. All data are invented.
"""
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
from scipy import optimize, special

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

CHI2_95_1GL = 3.841458820694124  # χ² 0.95 quantile with 1 degree of freedom, published tables: 3.841


def phi(z):
    """Standard normal CDF with the math module only."""
    return 0.5 * math.erfc(-z / math.sqrt(2))


def media_y_s(v):
    m = sum(v) / len(v)
    return m, math.sqrt(sum((t - m) ** 2 for t in v) / (len(v) - 1))


def lognormales(n=200, mu=1.0, sigma=0.5, semilla=17):
    # Process times, right skewed. Rounded to 4 decimals like a real measurement.
    return np.round(np.random.default_rng(semilla).lognormal(mu, sigma, n), 4)


def capacidad(ruta, lie=None, lse=None, transformacion=None, percentiles=None, lambda_=None, subgrupo=None):
    return ss.cmd_capacidad(Namespace(archivo=ruta, col="Y", lie=lie, lse=lse, subgrupo=subgrupo,
                                      transformacion=transformacion, percentiles=percentiles, lambda_=lambda_))


class ConCsv(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, valores, nombre="datos.csv") -> str:
        ruta = Path(self.dir.name) / nombre
        pd.DataFrame({"Y": valores}).to_csv(ruta, index=False)
        return str(ruta)

    def error(self, **kw) -> str:
        with self.assertRaises(SystemExit) as cm:
            capacidad(**kw)
        return str(cm.exception.code)


class TestBoxCox(ConCsv):
    def test_lambda_zero_is_the_natural_log_by_hand(self):
        x = lognormales()
        res = capacidad(self.csv(x), lie=0.5, lse=15.0, transformacion="box-cox", lambda_=0.0)
        y = [math.log(v) for v in x]
        m, s = media_y_s(y)
        mr = sum(abs(y[i] - y[i - 1]) for i in range(1, len(y))) / (len(y) - 1)
        s_dentro = mr / 1.128  # d2 for n = 2, AIAG SPC manual Appendix
        ppu, ppl = (math.log(15.0) - m) / (3 * s), (m - math.log(0.5)) / (3 * s)
        self.assertEqual(res["transformacion"], "ln(x)")
        self.assertAlmostEqual(res["LSE_transformado"], math.log(15.0), places=6)
        self.assertAlmostEqual(res["largo_plazo"]["PPU"], ppu, places=4)
        self.assertAlmostEqual(res["largo_plazo"]["PPL"], ppl, places=4)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], min(ppu, ppl), places=4)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], (math.log(15.0) - math.log(0.5)) / (6 * s), places=4)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"],
                               min(math.log(15.0) - m, m - math.log(0.5)) / (3 * s_dentro), places=4)
        ppm = (1 - phi(3 * ppu) + phi(-3 * ppl)) * 1e6
        self.assertAlmostEqual(res["ppm_esperado_largo_plazo"], ppm, delta=0.06)

    def test_optimal_lambda_and_interval_match_the_profile_likelihood(self):
        x = lognormales()
        res = capacidad(self.csv(x), lse=15.0, transformacion="box-cox")
        # Box and Cox (1964): llf(λ) = (λ - 1) Σ ln x - n/2 ln(σ̂²), σ̂² with divisor n. Grid search.
        ln = np.log(x)
        n = len(x)

        def llf(lam):
            y = ln if lam == 0 else (x ** lam - 1) / lam
            return (lam - 1) * ln.sum() - n / 2 * math.log(((y - y.mean()) ** 2).mean())

        rejilla = np.round(np.arange(-1.0, 1.0, 1e-4), 4)
        valores = np.array([llf(l) for l in rejilla])
        lam = rejilla[valores.argmax()]
        dentro = rejilla[valores >= valores.max() - CHI2_95_1GL / 2]
        self.assertAlmostEqual(res["lambda_optima"], lam, places=3)
        self.assertEqual(res["lambda_usada"], res["lambda_optima"])
        self.assertAlmostEqual(res["intervalo_95_lambda"][0], dentro.min(), places=3)
        self.assertAlmostEqual(res["intervalo_95_lambda"][1], dentro.max(), places=3)
        # Lognormal data: the interval holds 0 and not 1.
        self.assertIn("λ = 0", res["lectura_lambda"])
        self.assertNotIn("λ = 1", res["lectura_lambda"])
        # The transformed data look normal, so no extra warning.
        self.assertNotIn("tampoco", res["advertencia"])

    def test_limits_use_the_same_lambda(self):
        res = capacidad(self.csv(lognormales()), lie=0.5, lse=15.0, transformacion="box-cox", lambda_=0.5)
        self.assertAlmostEqual(res["LSE_transformado"], (math.sqrt(15.0) - 1) / 0.5, places=6)
        self.assertAlmostEqual(res["LIE_transformado"], (math.sqrt(0.5) - 1) / 0.5, places=6)

    def test_negative_lambda_matches_minitab_power_form_with_swapped_limits(self):
        # Minitab transforms with x^λ. With λ = -1 that reverses the order, so the LSE becomes the
        # lower limit. The index must be the same as with (x^λ - 1) / λ.
        x = np.round(1 / np.random.default_rng(5).normal(1.0, 0.08, 120), 4)
        res = capacidad(self.csv(x), lie=0.8, lse=1.4, transformacion="box-cox", lambda_=-1.0)
        y = [1 / v for v in x]
        m, s = media_y_s(y)
        lim_bajo, lim_alto = 1 / 1.4, 1 / 0.8  # transformed LSE, transformed LIE
        self.assertAlmostEqual(res["largo_plazo"]["PPU"], (m - lim_bajo) / (3 * s), places=4)
        self.assertAlmostEqual(res["largo_plazo"]["PPL"], (lim_alto - m) / (3 * s), places=4)
        self.assertLess(res["LIE_transformado"], res["LSE_transformado"])

    def test_zero_or_negative_values_are_refused(self):
        x = list(lognormales(50)) + [0.0, -1.2]
        msg = self.error(ruta=self.csv(x), lse=15.0, transformacion="box-cox")
        self.assertIn("Box-Cox no aplica", msg)
        self.assertIn("0 o menos (2 de 52", msg)
        self.assertIn("--percentiles", msg)

    def test_limit_at_zero_is_refused(self):
        msg = self.error(ruta=self.csv(lognormales()), lie=0.0, lse=15.0, transformacion="box-cox")
        self.assertIn("--lie = 0", msg)
        self.assertIn("quita ese límite", msg)

    def test_lambda_out_of_range_and_without_box_cox(self):
        ruta = self.csv(lognormales())
        self.assertIn("entre -5 y 5", self.error(ruta=ruta, lse=15.0, transformacion="box-cox", lambda_=7.0))
        self.assertIn("solo se usa con", self.error(ruta=ruta, lse=15.0, lambda_=0.0))

    def test_subgroups_use_pooled_sigma_of_transformed_data(self):
        ruta = Path(self.dir.name) / "lotes.csv"
        x = [1.0, math.e, math.e ** 2, math.e ** 3]  # ln: 0, 1, 2, 3
        pd.DataFrame({"Lote": [1, 1, 2, 2], "Y": x}).to_csv(ruta, index=False)
        res = capacidad(str(ruta), lse=math.e ** 6, transformacion="box-cox", lambda_=0.0, subgrupo="Lote")
        # Each subgroup of ln values has variance 0.5, so the pooled sigma is sqrt(0.5).
        self.assertAlmostEqual(res["sigma_dentro_transformada"], math.sqrt(0.5), places=6)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"], (6 - 1.5) / (3 * math.sqrt(0.5)), places=4)


class TestPercentiles(ConCsv):
    def test_lognormal_percentiles_by_hand(self):
        x = lognormales()
        res = capacidad(self.csv(x), lie=0.5, lse=15.0, percentiles="lognormal")
        ln = [math.log(v) for v in x]
        mu = sum(ln) / len(ln)
        sigma = math.sqrt(sum((t - mu) ** 2 for t in ln) / len(ln))  # maximum likelihood, divisor n
        p50, p_alto, p_bajo = math.exp(mu), math.exp(mu + 3 * sigma), math.exp(mu - 3 * sigma)
        self.assertAlmostEqual(res["percentiles"]["P50 (mediana)"], p50, places=5)
        self.assertAlmostEqual(res["percentiles"]["P99.865"], p_alto, places=5)
        self.assertAlmostEqual(res["percentiles"]["P0.135"], p_bajo, places=5)
        ppu, ppl = (15.0 - p50) / (p_alto - p50), (p50 - 0.5) / (p50 - p_bajo)
        self.assertAlmostEqual(res["largo_plazo"]["PPU"], ppu, places=4)
        self.assertAlmostEqual(res["largo_plazo"]["PPL"], ppl, places=4)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], min(ppu, ppl), places=4)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], 14.5 / (p_alto - p_bajo), places=4)
        ppm = (1 - phi((math.log(15.0) - mu) / sigma) + phi((math.log(0.5) - mu) / sigma)) * 1e6
        self.assertAlmostEqual(res["ppm_esperado_largo_plazo"], ppm, delta=0.06)
        self.assertNotIn("corto_plazo", res)

    def test_auto_picks_lognormal_for_lognormal_data(self):
        res = capacidad(self.csv(lognormales()), lse=15.0, percentiles="auto")
        self.assertEqual(res["distribucion"], "lognormal")
        a2 = [f["anderson_darling_A2"] for f in res["ajustes"]]
        self.assertEqual(a2, sorted(a2))
        self.assertEqual({f["distribucion"] for f in res["ajustes"]}, {"normal", "lognormal", "weibull", "gamma"})

    def test_anderson_darling_of_a_fit_by_hand(self):
        x = sorted(lognormales(40, semilla=3))
        n = len(x)
        ln = [math.log(v) for v in x]
        mu = sum(ln) / n
        sigma = math.sqrt(sum((t - mu) ** 2 for t in ln) / n)
        f = [phi((t - mu) / sigma) for t in ln]
        a2 = -n - sum((2 * i - 1) * (math.log(f[i - 1]) + math.log(1 - f[n - i])) for i in range(1, n + 1)) / n
        res = capacidad(self.csv(x), lse=15.0, percentiles="lognormal")
        self.assertAlmostEqual(res["ajustes"][0]["anderson_darling_A2"], a2, places=4)

    def test_normal_distribution_gives_the_classic_indices(self):
        # With a normal fit P99.865 - P50 = 3s, so the ISO method must equal the normal Pp and Ppk.
        ruta = self.csv(np.round(np.random.default_rng(8).normal(10, 1, 60), 3))
        iso = capacidad(ruta, lie=6.0, lse=13.5, percentiles="normal")
        clasica = capacidad(ruta, lie=6.0, lse=13.5)
        for k in ("Pp", "Ppk", "PPU", "PPL"):
            self.assertAlmostEqual(iso["largo_plazo"][k], clasica["largo_plazo"][k], places=4)
        self.assertAlmostEqual(iso["ppm_esperado_largo_plazo"], clasica["ppm_esperado_largo_plazo"], delta=0.1)

    def test_weibull_against_its_own_likelihood_equation(self):
        x = np.round(np.random.default_rng(11).weibull(2.5, 150) * 40, 3)
        res = capacidad(self.csv(x), lse=110.0, percentiles="weibull")
        # Two parameter Weibull MLE: Σ x^k ln x / Σ x^k - 1/k - mean(ln x) = 0, scale = (mean x^k)^(1/k).
        ln = np.log(x)
        k = optimize.brentq(lambda k: (x ** k * ln).sum() / (x ** k).sum() - 1 / k - ln.mean(), 0.1, 20, xtol=1e-12)
        escala = (x ** k).mean() ** (1 / k)
        q = lambda p: escala * (-math.log(1 - p)) ** (1 / k)  # noqa: E731  Weibull quantile
        p50, p_alto = q(0.5), q(phi(3))
        self.assertAlmostEqual(res["ajustes"][0]["forma"], k, places=3)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], (110.0 - p50) / (p_alto - p50), places=3)
        self.assertAlmostEqual(res["ppm_esperado_largo_plazo"], math.exp(-(110.0 / escala) ** k) * 1e6, delta=0.5)

    def test_gamma_against_its_own_likelihood_equation(self):
        x = np.round(np.random.default_rng(12).gamma(3.0, 2.0, 150), 3)
        res = capacidad(self.csv(x), lse=30.0, percentiles="gamma")
        # Gamma MLE: ln k - ψ(k) = ln(mean x) - mean(ln x), scale = mean / k.
        d = math.log(x.mean()) - np.log(x).mean()
        k = optimize.brentq(lambda k: math.log(k) - special.digamma(k) - d, 0.01, 100, xtol=1e-12)
        self.assertAlmostEqual(res["ajustes"][0]["forma"], k, places=3)
        self.assertAlmostEqual(res["ajustes"][0]["escala"], x.mean() / k, places=3)

    def test_heavy_right_tail_normal_overstates_capability(self):
        x = lognormales(300, mu=0.0, sigma=0.9, semilla=21)
        ruta = self.csv(x)
        iso = capacidad(ruta, lse=12.0, percentiles="auto")
        normal = capacidad(ruta, lse=12.0)
        self.assertEqual(iso["distribucion"], "lognormal")
        self.assertLess(iso["largo_plazo"]["Ppk"], normal["largo_plazo"]["Ppk"])
        self.assertGreater(iso["ppm_esperado_largo_plazo"], normal["ppm_esperado_largo_plazo"])
        self.assertIn("sugerencia", normal)

    def test_zeros_leave_only_the_normal_candidate(self):
        x = list(np.round(np.random.default_rng(9).normal(5, 1, 40), 2)) + [0.0]
        res = capacidad(self.csv(x), lse=9.0, percentiles="auto")
        self.assertEqual(res["distribucion"], "normal")
        self.assertEqual(len(res["descartadas"]), 3)
        msg = self.error(ruta=self.csv(x), lse=9.0, percentiles="weibull")
        self.assertIn("solo admite valores mayores que 0", msg)

    def test_one_sided_lower_spec(self):
        res = capacidad(self.csv(lognormales()), lie=0.5, percentiles="lognormal")
        self.assertIsNone(res["largo_plazo"]["Pp"])
        self.assertIsNone(res["largo_plazo"]["PPU"])
        self.assertEqual(res["largo_plazo"]["Ppk"], res["largo_plazo"]["PPL"])

    def test_small_sample_warns(self):
        res = capacidad(self.csv(lognormales(20)), lse=15.0, percentiles="auto")
        self.assertIn("Solo hay 20 datos", res["advertencia"])
        self.assertNotIn("Solo hay", capacidad(self.csv(lognormales(100)), lse=15.0, percentiles="auto")["advertencia"])


class TestCasosLimite(ConCsv):
    def test_too_few_or_constant_values(self):
        self.assertIn("al menos 3", self.error(ruta=self.csv([2.0, 3.0]), lse=5.0, percentiles="auto"))
        self.assertIn("iguales", self.error(ruta=self.csv([2.0] * 10), lse=5.0, transformacion="box-cox"))

    def test_limits_in_the_wrong_order(self):
        self.assertIn("menor que", self.error(ruta=self.csv(lognormales()), lie=9.0, lse=2.0, percentiles="auto"))

    def test_infinite_values_are_dropped(self):
        ruta = Path(self.dir.name) / "inf.csv"
        ruta.write_text("Y\n" + "\n".join(str(v) for v in lognormales(30)) + "\ninf\n")
        res = capacidad(str(ruta), lse=15.0, transformacion="box-cox")
        self.assertEqual(res["n"], 30)


class TestSugerencia(ConCsv):
    def test_capacidad_points_to_the_non_normal_methods(self):
        res = capacidad(self.csv(lognormales()), lse=15.0)
        self.assertIn("--transformacion box-cox", res["sugerencia"])
        self.assertIn("--percentiles", res["sugerencia"])

    def test_no_suggestion_for_normal_data(self):
        # Blom normal scores 10 + Φ⁻¹((i - 0.375) / (n + 0.25)), n = 30: as normal as data can be.
        from statistics import NormalDist
        x = [10 + NormalDist().inv_cdf((i - 0.375) / 30.25) for i in range(1, 31)]
        self.assertNotIn("sugerencia", capacidad(self.csv(x), lie=6.0, lse=14.0))

    def test_rule_reads_both_forms_of_the_normality_result(self):
        # The "veredicto" field (issue #32) and the older per test flags.
        self.assertTrue(ss.normalidad_dudosa({"veredicto": "no concluyente"}))
        self.assertTrue(ss.normalidad_dudosa({"veredicto": "no normal"}))
        self.assertFalse(ss.normalidad_dudosa({"veredicto": "normal"}))
        self.assertFalse(ss.normalidad_dudosa({"veredicto": None}))
        self.assertTrue(ss.normalidad_dudosa({"normal_AD": True, "normal_shapiro": False}))
        self.assertFalse(ss.normalidad_dudosa({"normal_AD": True, "normal_shapiro": True}))
        self.assertFalse(ss.normalidad_dudosa({}))


class TestCli(unittest.TestCase):
    def correr(self, *args):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            pd.DataFrame({"Y": lognormales()}).to_csv(ruta, index=False)
            return subprocess.run([sys.executable, str(SCRIPT), "capacidad", str(ruta), "--col", "Y", "--lse", "15", *args],
                                  capture_output=True, text=True)

    def test_percentiles_without_a_name_means_auto(self):
        res = self.correr("--percentiles", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["seleccion"], "menor Anderson-Darling entre las candidatas")

    def test_box_cox_from_the_command_line(self):
        res = self.correr("--transformacion", "box-cox", "--lambda", "0", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["transformacion"], "ln(x)")

    def test_both_methods_at_once_is_an_error(self):
        res = self.correr("--transformacion", "box-cox", "--percentiles")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not allowed with", res.stderr)


if __name__ == "__main__":
    unittest.main()
