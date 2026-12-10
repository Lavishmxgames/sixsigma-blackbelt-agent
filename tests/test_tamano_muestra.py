"""Tests for the tamano-muestra command of herramientas/sixsigma_stats.py.

Expected values come from published tables, hand computation with the textbook formulas, or the
statsmodels power classes as an independent implementation. None come from the code under test.
"""
import json
import math
import subprocess
import sys
import unittest
from argparse import Namespace
from pathlib import Path

from scipy import stats
from statsmodels.stats.power import FTestAnovaPower, TTestIndPower, TTestPower

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


def args(prueba, **kw):
    base = dict(prueba=prueba, diferencia=None, sigma=None, p0=None, p1=None, p2=None, grupos=None,
                margen=None, alfa=0.05, potencia=None, n=None, unilateral=False)
    base.update(kw)
    return Namespace(**base)


def error(prueba, **kw):
    with unittest.TestCase().assertRaises(SystemExit) as cm:
        ss.cmd_tamano_muestra(args(prueba, **kw))
    return str(cm.exception.code)


class TestTMuestras(unittest.TestCase):
    def test_cohen_table_two_sample(self):
        # Cohen (1988), Table 2.4.1, two tailed alpha 0.05, power 0.80: d = 0.5 needs 64 per group,
        # d = 0.8 needs 26 per group.
        self.assertEqual(ss.cmd_tamano_muestra(args("t2", diferencia=0.5, sigma=1))["n_por_grupo_requerido"], 64)
        self.assertEqual(ss.cmd_tamano_muestra(args("t2", diferencia=4, sigma=5))["n_por_grupo_requerido"], 26)

    def test_two_sample_matches_statsmodels(self):
        res = ss.cmd_tamano_muestra(args("t2", diferencia=2, sigma=3, potencia=0.9, n=20))
        d = 2 / 3
        self.assertEqual(res["n_por_grupo_requerido"],
                         math.ceil(TTestIndPower().solve_power(d, alpha=0.05, power=0.9)))
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"], TTestIndPower().power(d, 20, 0.05), places=4)
        self.assertEqual(res["n_total_requerido"], 2 * res["n_por_grupo_requerido"])

    def test_one_sample_and_paired_match_statsmodels(self):
        # statsmodels solves n = 33.37 for d = 0.5, so the smallest integer is 34.
        for prueba in ("t1", "pareada"):
            res = ss.cmd_tamano_muestra(args(prueba, diferencia=0.5, sigma=1))
            self.assertEqual(res["n_requerido"], 34)
            self.assertAlmostEqual(res["potencia_lograda_con_n_requerido"], TTestPower().power(0.5, 34, 0.05), places=4)

    def test_one_sided_matches_statsmodels(self):
        res = ss.cmd_tamano_muestra(args("t1", diferencia=0.5, sigma=1, unilateral=True, n=15))
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"],
                               TTestPower().power(0.5, 15, 0.05, alternative="larger"), places=4)
        self.assertEqual(res["n_requerido"],
                         math.ceil(TTestPower().solve_power(0.5, alpha=0.05, power=0.8, alternative="larger")))

    def test_n_required_is_the_smallest_that_reaches_the_target(self):
        res = ss.cmd_tamano_muestra(args("t2", diferencia=0.5, sigma=1))
        self.assertGreaterEqual(res["potencia_lograda_con_n_requerido"], 0.80)
        self.assertLess(TTestIndPower().power(0.5, 63, 0.05), 0.80)

    def test_large_sample_approaches_normal_formula(self):
        # Hand formula with the normal approximation: n = 2 (z_0.975 + z_0.80)^2 / d^2 = 1569.8 for d = 0.1.
        # The exact t answer is one or two above it.
        z = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)
        aprox = 2 * z ** 2 / 0.1 ** 2
        n = ss.cmd_tamano_muestra(args("t2", diferencia=0.1, sigma=1))["n_por_grupo_requerido"]
        self.assertTrue(math.ceil(aprox) <= n <= math.ceil(aprox) + 2, n)

    def test_low_power_warns_about_sample_size(self):
        res = ss.cmd_tamano_muestra(args("t2", diferencia=0.5, sigma=1, n=10))
        self.assertFalse(res["con_n_actual"]["suficiente"])
        self.assertIn("falta de muestra", res["interpretacion"])

    def test_huge_effect_needs_the_minimum(self):
        self.assertEqual(ss.cmd_tamano_muestra(args("t1", diferencia=100, sigma=1))["n_requerido"], 2)


class TestProporciones(unittest.TestCase):
    def test_one_proportion_textbook_example(self):
        # Montgomery and Runger, Applied Statistics and Probability for Engineers, sec. 9-5: p0 = 0.05,
        # true p = 0.03, one sided alpha 0.05, beta 0.10. The book uses z_0.10 = 1.28 and gets n = 832.
        libro = ((1.645 * math.sqrt(0.05 * 0.95) + 1.28 * math.sqrt(0.03 * 0.97)) / 0.02) ** 2
        self.assertEqual(round(libro), 832)
        # With exact quantiles the formula gives 832.62, so 833.
        res = ss.cmd_tamano_muestra(args("prop1", p0=0.05, p1=0.03, potencia=0.9, unilateral=True))
        self.assertEqual(res["n_requerido"], 833)

    def test_two_proportions_hand_formula(self):
        # n = [z_0.975 sqrt(2 pm qm) + z_0.80 sqrt(p1 q1 + p2 q2)]^2 / (p1 - p2)^2 with pm = 0.075
        # = 434.43, so 435 per group (Montgomery and Runger, sec. 10-6).
        res = ss.cmd_tamano_muestra(args("prop2", p1=0.10, p2=0.05))
        self.assertEqual(res["n_por_grupo_requerido"], 435)
        self.assertEqual(res["n_total_requerido"], 870)

    def test_two_proportions_power_by_hand(self):
        # n = 200 per group, p1 = 0.10, p2 = 0.05: s0 = sqrt(2 * 0.075 * 0.925 / 200) = 0.026339,
        # s1 = sqrt((0.09 + 0.0475) / 200) = 0.026220, power = Phi((0.05 - 1.95996 * 0.026339) / 0.026220)
        # + Phi((-0.05 - 1.95996 * 0.026339) / 0.026220) = Phi(-0.0619) + Phi(-3.8758) = 0.4754.
        res = ss.cmd_tamano_muestra(args("prop2", p1=0.10, p2=0.05, n=200))
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"], 0.4754, places=3)

    def test_extreme_proportion_warns(self):
        res = ss.cmd_tamano_muestra(args("prop1", p0=0.5, p1=0.999))
        self.assertIn("advertencia", res)


class TestAnovaYMargen(unittest.TestCase):
    def test_anova_matches_statsmodels(self):
        # Montgomery DOE sec. 3.7.1 setting: a = 4 treatments, D = 75, sigma = 25, alpha 0.01, power 0.90.
        # Cohen's f^2 = D^2 / (2 a sigma^2); statsmodels takes the total n and solves 23.24, so 6 per group.
        f = math.sqrt(75 ** 2 / (2 * 4 * 25 ** 2))
        res = ss.cmd_tamano_muestra(args("anova", grupos=4, diferencia=75, sigma=25, alfa=0.01, potencia=0.9, n=4))
        self.assertEqual(res["n_por_grupo_requerido"], 6)
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"],
                               FTestAnovaPower().power(f, 16, 0.01, k_groups=4), places=4)

    def test_margin_from_t_table(self):
        # sigma 1, E 0.5, 95 %: t(0.975, 16) / sqrt(17) = 2.1199 / 4.1231 = 0.514 > 0.5 and
        # t(0.975, 17) / sqrt(18) = 2.1098 / 4.2426 = 0.497 <= 0.5, so n = 18. The z formula would give 16.
        res = ss.cmd_tamano_muestra(args("margen", sigma=1, margen=0.5, n=10))
        self.assertEqual(res["n_requerido"], 18)
        self.assertAlmostEqual(res["con_n_actual"]["margen_logrado"], 2.2622 / math.sqrt(10), places=3)
        self.assertFalse(res["con_n_actual"]["suficiente"])


class TestValidacion(unittest.TestCase):
    def test_invalid_inputs_give_clear_spanish_errors(self):
        casos = [
            (("t2",), dict(diferencia=0, sigma=1), "--diferencia debe ser mayor que 0"),
            (("t2",), dict(diferencia=1, sigma=-1), "--sigma debe ser mayor que 0"),
            (("t2",), dict(diferencia=1), "necesita --sigma"),
            (("t1",), dict(diferencia=1, sigma=1, alfa=1.5), "--alfa debe estar entre 0 y 1"),
            (("t1",), dict(diferencia=1, sigma=1, potencia=1), "--potencia debe estar entre 0 y 1"),
            (("t1",), dict(diferencia=1, sigma=1, potencia=0.04), "mayor que --alfa"),
            (("t1",), dict(diferencia=1, sigma=1, n=1), "--n debe ser al menos 2"),
            (("prop1",), dict(p0=0.05, p1=0.05), "son iguales"),
            (("prop2",), dict(p1=0.1, p2=1.0), "--p2 debe ser una proporción"),
            (("anova",), dict(diferencia=1, sigma=1, grupos=1), "2 o más niveles"),
            (("margen",), dict(sigma=1, margen=0), "--margen debe ser mayor que 0"),
            (("t1",), dict(diferencia=1e-6, sigma=1), "10 millones"),
        ]
        for (prueba,), kw, texto in casos:
            with self.subTest(texto=texto):
                self.assertIn(texto, error(prueba, **kw))


class TestOpcionesQueNoAplican(unittest.TestCase):
    def test_options_that_do_not_apply_stop_with_a_clear_error(self):
        casos = [
            ("anova", dict(diferencia=1, sigma=1, grupos=3, unilateral=True), "--unilateral no aplica a la prueba 'anova'"),
            ("margen", dict(sigma=1, margen=0.5, unilateral=True), "--unilateral no aplica a la prueba 'margen'"),
            ("margen", dict(sigma=1, margen=0.5, potencia=0.9), "--potencia no aplica a la prueba 'margen'"),
            ("t1", dict(diferencia=1, sigma=1, grupos=3), "--grupos no aplica a la prueba 't1'"),
            ("t2", dict(diferencia=1, sigma=1, p0=0.5), "--p0 no aplica a la prueba 't2'"),
            ("prop2", dict(p0=0.1, p1=0.2, p2=0.3), "--p0 no aplica a la prueba 'prop2'"),
            ("prop1", dict(p0=0.1, p1=0.2, sigma=1), "--sigma no aplica a la prueba 'prop1'"),
        ]
        for prueba, kw, texto in casos:
            with self.subTest(texto=texto):
                self.assertIn(texto, error(prueba, **kw))

    def test_default_power_is_0_80(self):
        res = ss.cmd_tamano_muestra(args("t2", diferencia=0.5, sigma=1))
        self.assertEqual(res["potencia_objetivo"], 0.80)


class TestEntradasNoFinitas(unittest.TestCase):
    def test_nan_and_inf_are_rejected(self):
        for prueba, kw, texto in [
            ("t1", dict(diferencia=float("nan"), sigma=1), "--diferencia debe ser un número finito"),
            ("t1", dict(diferencia=1, sigma=float("inf")), "--sigma debe ser un número finito"),
            ("prop1", dict(p0=float("nan"), p1=0.2), "--p0 debe ser un número finito"),
            ("margen", dict(sigma=1, margen=float("inf")), "--margen debe ser un número finito"),
            ("t1", dict(diferencia=1, sigma=1, alfa=float("nan")), "--alfa debe ser un número finito"),
        ]:
            with self.subTest(texto=texto):
                self.assertIn(texto, error(prueba, **kw))


class TestPotenciaConNSinNRequerido(unittest.TestCase):
    def test_achieved_power_is_reported_when_n_required_is_out_of_reach(self):
        # d = 1e-4 sigma, n = 10: the effect is negligible, so the two sided power equals alpha = 0.05
        # to four decimals. The n for 0.80 is above 10 million and is reported as not reachable.
        res = ss.cmd_tamano_muestra(args("t1", diferencia=1e-4, sigma=1, n=10))
        self.assertAlmostEqual(res["con_n_actual"]["potencia_lograda"], 0.05, places=4)
        self.assertIsNone(res["n_requerido"])
        self.assertIn("10 millones", res["nota_n_requerido"])
        self.assertIn("Con n = 10", res["interpretacion"])
        self.assertIn("10 millones", res["interpretacion"])


class TestCliTamano(unittest.TestCase):
    def test_json_output(self):
        out = subprocess.run([sys.executable, str(SCRIPT), "tamano-muestra", "--prueba", "t2", "--diferencia", "0.5",
                              "--sigma", "1", "--json"], capture_output=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out)["n_por_grupo_requerido"], 64)

    def test_cli_rejects_nan_and_power_with_margin(self):
        for extra, texto in ((["--prueba", "t1", "--diferencia", "nan", "--sigma", "1"], "número finito"),
                             (["--prueba", "margen", "--sigma", "1", "--margen", "0.5", "--potencia", "0.9"],
                              "--potencia no aplica")):
            with self.subTest(texto=texto):
                proc = subprocess.run([sys.executable, str(SCRIPT), "tamano-muestra", *extra],
                                      capture_output=True, encoding="utf-8")
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(texto, proc.stderr)


if __name__ == "__main__":
    unittest.main()
