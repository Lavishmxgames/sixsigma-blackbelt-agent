"""QA checks of the tamano-muestra command against references that do not depend on the code.

References:
* R package pwr, CRAN vignette "Getting started with the pwr package": printed outputs of pwr.t.test
  and pwr.anova.test. R computes them with its own noncentral t and F, not with SciPy.
* Minitab Help, "Methods and formulas for Power and Sample Size for 1 Proportion", "for 2 Proportions"
  and "Sample Size for Estimation" (mean, standard deviation not known). The formulas are written out
  again here from the Minitab pages.
* Numerical integration of the noncentral t over the chi square distribution, without scipy nct.
"""
import math
import sys
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
from scipy import integrate, stats

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402


def calc(prueba, **kw):
    base = dict(prueba=prueba, diferencia=None, sigma=None, p0=None, p1=None, p2=None, grupos=None,
                margen=None, alfa=0.05, potencia=None, n=None, unilateral=False)
    base.update(kw)
    return ss.cmd_tamano_muestra(Namespace(**base))


def potencia_t1_integral(d, n, alfa):
    """Two sided power of the one sample t, both tails, T = (Z + ncp) / sqrt(V / nu)."""
    nu, ncp = n - 1, d * math.sqrt(n)
    tc = stats.t.ppf(1 - alfa / 2, nu)
    arriba = integrate.quad(lambda v: stats.norm.sf(tc * math.sqrt(v / nu) - ncp) * stats.chi2.pdf(v, nu),
                            0, np.inf, limit=200)[0]
    abajo = integrate.quad(lambda v: stats.norm.cdf(-tc * math.sqrt(v / nu) - ncp) * stats.chi2.pdf(v, nu),
                           0, np.inf, limit=200)[0]
    return arriba + abajo


class TestPaquetePwrDeR(unittest.TestCase):
    """Values printed in the CRAN vignette of the R package pwr."""

    def test_two_sample_power_and_n(self):
        # pwr.t.test(n = 30, d = 0.5) gives power 0.4778965; pwr.t.test(d = 0.5, power = 0.8) gives n 63.77.
        res = calc("t2", diferencia=0.5, sigma=1, n=30)
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"], 0.4779, places=4)
        self.assertEqual(res["n_por_grupo_requerido"], 64)

    def test_two_sample_small_effect(self):
        # d = 0.75 / 2.25: pwr.t.test gives n = 142.2462, so 143 per group.
        self.assertEqual(calc("t2", diferencia=0.75, sigma=2.25)["n_por_grupo_requerido"], 143)

    def test_one_sample_one_sided(self):
        # d = 0.5 / 2.25, power 0.90, alternative greater: n = 174.7796, so 175.
        self.assertEqual(calc("t1", diferencia=0.5, sigma=2.25, potencia=0.9, unilateral=True)["n_requerido"], 175)

    def test_paired_one_sided(self):
        # d = 0.08 / 0.25, n = 24 pairs: power 0.4508691; power 0.8 needs n = 61.75, so 62.
        res = calc("pareada", diferencia=0.08, sigma=0.25, unilateral=True, n=24)
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"], 0.4509, places=4)
        self.assertEqual(res["n_requerido"], 62)
        # d = 0.08 / (0.1 sqrt 2): n = 20.74, so 21.
        self.assertEqual(calc("pareada", diferencia=0.08, sigma=0.1 * math.sqrt(2), unilateral=True)["n_requerido"], 21)

    def test_anova_cohen_f(self):
        # pwr.anova.test(k = 3, f = 0.25, sig.level = 0.01, power = 0.9) gives n = 94.49, so 95 per group.
        # pwr uses lambda = k n f^2. The least favorable case with a maximum difference D has
        # lambda = n D^2 / (2 sigma^2), so D = f sigma sqrt(2 k) = 0.25 sqrt(6).
        res = calc("anova", grupos=3, diferencia=0.25 * math.sqrt(6), sigma=1, alfa=0.01, potencia=0.9)
        self.assertEqual(res["n_por_grupo_requerido"], 95)


class TestFormulasMinitab(unittest.TestCase):
    """Formulas from the Minitab Methods and formulas pages, written out again."""

    def test_one_proportion_two_sided(self):
        p0, p1, a = 0.10, 0.20, 0.05
        z = stats.norm.ppf(1 - a / 2)
        for n in (20, 50, 137, 400):
            s0, s1 = math.sqrt(p0 * (1 - p0) / n), math.sqrt(p1 * (1 - p1) / n)
            minitab = (1 - stats.norm.cdf((p0 - p1 + z * s0) / s1)) + stats.norm.cdf((p0 - p1 - z * s0) / s1)
            with self.subTest(n=n):
                self.assertAlmostEqual(calc("prop1", p0=p0, p1=p1, n=n)["con_n_actual"]["potencia_lograda"],
                                       minitab, places=4)

    def test_two_proportions_two_sided_pooled(self):
        p1, p2, a = 0.08, 0.04, 0.05
        pc, z = (p1 + p2) / 2, stats.norm.ppf(1 - a / 2)
        for n in (100, 300, 553, 1000):
            s0 = math.sqrt(2 * pc * (1 - pc) / n)
            s1 = math.sqrt(p2 * (1 - p2) / n + p1 * (1 - p1) / n)
            minitab = (1 - stats.norm.cdf((-(p1 - p2) + z * s0) / s1)) + stats.norm.cdf((-(p1 - p2) - z * s0) / s1)
            with self.subTest(n=n):
                self.assertAlmostEqual(calc("prop2", p1=p1, p2=p2, n=n)["con_n_actual"]["potencia_lograda"],
                                       minitab, places=4)

    def test_margin_is_the_minimum_n_of_the_minitab_inequality(self):
        # Minitab, mean with sigma not known: minimum n with n / t(alpha/2, n - 1)^2 >= (S / ME)^2.
        for s, me, a in ((1, 0.5, 0.05), (2.3, 0.4, 0.05), (1, 0.1, 0.01), (5, 4, 0.10), (1, 2, 0.05)):
            cumple = lambda n: n / stats.t.ppf(1 - a / 2, n - 1) ** 2 >= (s / me) ** 2
            esperado = next(n for n in range(2, 100_000) if cumple(n))
            with self.subTest(s=s, me=me, a=a):
                self.assertEqual(calc("margen", sigma=s, margen=me, alfa=a)["n_requerido"], esperado)


class TestPotenciaTIndependiente(unittest.TestCase):
    def test_two_sided_power_counts_both_tails(self):
        # With almost no difference, two sided power must be close to alpha, not alpha / 2.
        # d = 0.01, n = 10: 0.05009 by numerical integration.
        p = calc("t1", diferencia=0.01, sigma=1, n=10)["con_n_actual"]["potencia_lograda"]
        self.assertAlmostEqual(p, 0.0501, places=4)

    def test_small_n_where_the_opposite_tail_matters(self):
        # n = 3, d = 0.2: the opposite tail is 0.0141 of a total power of 0.0555.
        p = calc("t1", diferencia=0.2, sigma=1, n=3)["con_n_actual"]["potencia_lograda"]
        self.assertAlmostEqual(p, potencia_t1_integral(0.2, 3, 0.05), places=4)

    def test_grid_against_numerical_integration(self):
        for d, n, a in ((0.5, 10, 0.05), (1.0, 5, 0.01), (0.3, 40, 0.10), (2.0, 3, 0.05)):
            with self.subTest(d=d, n=n, a=a):
                p = calc("t1", diferencia=d, sigma=1, n=n, alfa=a)["con_n_actual"]["potencia_lograda"]
                self.assertAlmostEqual(p, potencia_t1_integral(d, n, a), places=4)


class TestAlfaChico(unittest.TestCase):
    """SciPy 1.18 nct.cdf returns NaN for ncp above about 4.9 when alpha <= 0.01. These inputs are valid;
    before the fix they ended in the error "no convergió"."""

    def test_power_with_alpha_0_001(self):
        # n = 4, d = 3.5, alpha 0.001: power 0.1745 by numerical integration.
        p = calc("t1", diferencia=3.5, sigma=1, alfa=0.001, n=4)["con_n_actual"]["potencia_lograda"]
        self.assertAlmostEqual(p, 0.1745, places=4)

    def test_n_with_alpha_0_001(self):
        # d = 0.5, alpha 0.001, power 0.80: power 0.7940 at n = 73 and 0.8025 at n = 74.
        self.assertEqual(calc("t1", diferencia=0.5, sigma=1, alfa=0.001)["n_requerido"], 74)

    def test_n_with_alpha_0_01(self):
        # d = 2.87, alpha 0.01, power 0.80: power 0.5813 at n = 4 and 0.8664 at n = 5.
        self.assertEqual(calc("t1", diferencia=2.87, sigma=1, alfa=0.01)["n_requerido"], 5)

    def test_sweep_over_alpha_never_fails_and_n_is_minimal(self):
        # Alpha 0.001 to 0.10, both hypotheses, the three t tests, effects 0.5 to 8 sigma. The QA sweep
        # found 2,411 failures out of 18,000 before the fix. Here every case must give a finite n where
        # n - 1 misses the target power and n reaches it.
        for alfa in (0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.10):
            for prueba in ("t1", "pareada", "t2"):
                for unilateral in (False, True):
                    for d in np.linspace(0.5, 8, 8):
                        with self.subTest(alfa=alfa, prueba=prueba, unilateral=unilateral, d=d):
                            kw = dict(diferencia=float(d), sigma=1, alfa=alfa, unilateral=unilateral)
                            res = calc(prueba, **kw)
                            n = res["n_por_grupo_requerido" if prueba == "t2" else "n_requerido"]
                            self.assertGreaterEqual(res["potencia_lograda_con_n_requerido"], 0.80)
                            if n > 2:
                                antes = calc(prueba, n=n - 1, **kw)["con_n_actual"]["potencia_lograda"]
                                self.assertLess(antes, 0.80)

    def test_small_alpha_grid_against_numerical_integration(self):
        # n >= 3: with n = 2 (one degree of freedom) the quadrature of the reference is not reliable.
        for alfa, d, n in ((0.001, 2.0, 3), (0.001, 5.0, 5), (0.01, 3.5, 3), (0.01, 7.0, 4), (0.005, 1.5, 8)):
            with self.subTest(alfa=alfa, d=d, n=n):
                p = calc("t1", diferencia=d, sigma=1, alfa=alfa, n=n)["con_n_actual"]["potencia_lograda"]
                self.assertAlmostEqual(p, potencia_t1_integral(d, n, alfa), places=4)


if __name__ == "__main__":
    unittest.main()
