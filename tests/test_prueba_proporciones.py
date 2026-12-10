"""Tests for the prueba-proporciones command of herramientas/sixsigma_stats.py (issue #66).

Expected values come from hand computation with the textbook formulas (binomial and hypergeometric
sums, z statistics), from the beta quantile form of the Clopper-Pearson interval, and from scipy and
statsmodels used as independent implementations. All data is invented. No comparison with Minitab was
done: results can differ (Minitab uses separate p estimates in the 2 proportion z and adjusted Blaker for the
exact 1 proportion test by default).
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from scipy import stats
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

Z975 = 1.959963984540054  # standard normal quantile 0.975, from tables: 1.96


def args(**kw):
    base = dict(archivo=None, col=None, exito=None, grupo=None, eventos=None, n=None, eventos2=None, n2=None,
                p0=None, alfa=0.05, alternativa="distinto", metodo=None)
    base.update(kw)
    return Namespace(**base)


def error(**kw):
    with unittest.TestCase().assertRaises(SystemExit) as cm:
        ss.cmd_prueba_proporciones(args(**kw))
    return str(cm.exception.code)


def binom_pmf(k, n, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


class TestUnaProporcion(unittest.TestCase):
    def test_exact_one_sided_by_hand(self):
        # 3 events in 20 against 0.10, H1 p > 0.10: P(X >= 3) = 1 - P(0) - P(1) - P(2) = 0.3230732
        esperado = 1 - sum(binom_pmf(k, 20, 0.1) for k in range(3))
        res = ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1, alternativa="mayor"))
        self.assertAlmostEqual(res["p"], esperado, places=4)
        self.assertAlmostEqual(res["p"], 0.3230732, places=4)
        self.assertEqual(res["metodo"], "binomial exacta")

    def test_exact_two_sided_sums_probabilities_not_larger_than_observed(self):
        # 7 of 40 against 0.10: the two sided p adds every P(k) <= P(7) (scipy binomtest rule)
        obs = binom_pmf(7, 40, 0.1)
        esperado = sum(binom_pmf(k, 40, 0.1) for k in range(41) if binom_pmf(k, 40, 0.1) <= obs * (1 + 1e-7))
        res = ss.cmd_prueba_proporciones(args(eventos=7, n=40, p0=0.1))
        self.assertAlmostEqual(res["p"], esperado, places=4)
        self.assertAlmostEqual(res["p"], stats.binomtest(7, 40, 0.1).pvalue, places=4)

    def test_clopper_pearson_matches_beta_quantiles(self):
        # Clopper-Pearson: lower = Beta(a/2; x, n-x+1), upper = Beta(1-a/2; x+1, n-x)
        res = ss.cmd_prueba_proporciones(args(eventos=7, n=40, p0=0.1, metodo="exacto"))
        ic = res["intervalo_confianza"]
        self.assertAlmostEqual(ic["inferior"], stats.beta.ppf(0.025, 7, 34), places=5)
        self.assertAlmostEqual(ic["superior"], stats.beta.ppf(0.975, 8, 33), places=5)
        self.assertEqual(ic["nivel_confianza"], 0.95)

    def test_exact_with_zero_events_has_lower_bound_zero(self):
        # x = 0: lower limit 0 and upper limit 1 - (alpha/2)^(1/n) (rule of three style), by hand
        res = ss.cmd_prueba_proporciones(args(eventos=0, n=30, p0=0.1))
        ic = res["intervalo_confianza"]
        self.assertEqual(ic["inferior"], 0.0)
        self.assertAlmostEqual(ic["superior"], 1 - 0.025 ** (1 / 30), places=5)
        self.assertTrue(0 < res["p"] <= 1)

    def test_normal_z_by_hand(self):
        # 60 of 100 against 0.5: z = 0.1 / sqrt(0.25 / 100) = 2, p = 2 * (1 - 0.97725) = 0.0455
        res = ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5))
        self.assertIn("normal", res["metodo"])
        self.assertAlmostEqual(res["estadistico_z"], 2.0, places=4)
        self.assertAlmostEqual(res["p"], 0.0455003, places=4)
        # Wald interval: 0.6 +- 1.96 * sqrt(0.6 * 0.4 / 100) = 0.6 +- 0.096
        ic = res["intervalo_confianza"]
        self.assertAlmostEqual(ic["inferior"], 0.6 - 1.96 * math.sqrt(0.0024), places=3)
        self.assertAlmostEqual(ic["superior"], 0.6 + 1.96 * math.sqrt(0.0024), places=3)
        self.assertNotIn("advertencias", res)

    def test_normal_matches_statsmodels(self):
        z, p = proportions_ztest(60, 100, 0.5, prop_var=0.5)
        res = ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5))
        self.assertAlmostEqual(res["estadistico_z"], z, places=4)
        self.assertAlmostEqual(res["p"], p, places=4)
        bajo, alto = proportion_confint(60, 100, alpha=0.05, method="normal")
        self.assertAlmostEqual(res["intervalo_confianza"]["inferior"], bajo, places=5)
        self.assertAlmostEqual(res["intervalo_confianza"]["superior"], alto, places=5)

    def test_textbook_style_defective_fraction(self):
        # 13 defective of 200 against 0.05: z = (13 - 10) / sqrt(200 * 0.05 * 0.95) = 3 / 3.0822 = 0.9733
        res = ss.cmd_prueba_proporciones(args(eventos=13, n=200, p0=0.05))
        self.assertAlmostEqual(res["estadistico_z"], 3 / math.sqrt(9.5), places=4)
        self.assertAlmostEqual(res["p"], 2 * (1 - stats.norm.cdf(3 / math.sqrt(9.5))), places=4)

    def test_one_sided_normal_bound(self):
        # H1 p > p0 gives a lower bound with z = 1.645: 0.6 - 1.645 * 0.04899 = 0.5194
        res = ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5, alternativa="mayor"))
        self.assertAlmostEqual(res["p"], 0.0227501, places=4)  # 1 - Phi(2)
        self.assertAlmostEqual(res["intervalo_confianza"]["inferior"], 0.6 - 1.644854 * math.sqrt(0.0024), places=4)
        self.assertIsNone(res["intervalo_confianza"]["superior"])
        res = ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5, alternativa="menor"))
        self.assertAlmostEqual(res["p"], 0.9772499, places=4)
        self.assertIsNone(res["intervalo_confianza"]["inferior"])

    def test_exact_one_sided_shows_0_or_1_for_the_missing_bound(self):
        res = ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1, alternativa="mayor"))
        self.assertEqual(res["intervalo_confianza"]["superior"], 1.0)
        self.assertGreater(res["intervalo_confianza"]["inferior"], 0.0)
        res = ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1, alternativa="menor"))
        self.assertEqual(res["intervalo_confianza"]["inferior"], 0.0)

    def test_fisher_odds_ratio_of_zero_is_a_real_value(self):
        # 0/10 vs 8/10: a = 0, so ad / bc = 0 is a valid odds ratio and must be shown as a number
        res = ss.cmd_prueba_proporciones(args(eventos=0, n=10, eventos2=8, n2=10, metodo="fisher"))
        self.assertEqual(res["razon_de_momios"], 0.0)

    def test_fisher_infinite_or_undefined_odds_ratio_is_stated_in_words(self):
        # 8/10 vs 0/10: bc = 0 and the odds ratio is infinite
        res = ss.cmd_prueba_proporciones(args(eventos=8, n=10, eventos2=0, n2=10, metodo="fisher"))
        self.assertEqual(res["razon_de_momios"], "no definida o infinita")

    def test_method_choice_and_reason(self):
        # n p0 = 2 < 5 picks the exact test; n p0 = 50 picks the normal one
        self.assertEqual(ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1))["metodo"], "binomial exacta")
        self.assertIn("exacto", ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1))["motivo_metodo"])
        self.assertIn("normal", ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5))["metodo"])
        self.assertIn("--metodo", ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1, metodo="exacto"))["motivo_metodo"])

    def test_expected_count_of_exactly_5_uses_normal(self):
        # n = 50, p0 = 0.1: n p0 = 5 and n (1 - p0) = 45, "at least 5" holds, so the normal test is used.
        # 8 of 50: z = (0.16 - 0.1) / sqrt(0.1 * 0.9 / 50) = 1.41421, p = 2 * (1 - Phi(1.41421)) = 0.157299
        res = ss.cmd_prueba_proporciones(args(eventos=8, n=50, p0=0.1))
        self.assertIn("normal", res["metodo"])
        self.assertAlmostEqual(res["estadistico_z"], math.sqrt(2), places=4)
        self.assertAlmostEqual(res["p"], 0.157299, places=4)

    def test_forced_normal_warns_when_conditions_fail(self):
        res = ss.cmd_prueba_proporciones(args(eventos=3, n=20, p0=0.1, metodo="normal"))
        textos = " ".join(res["advertencias"])
        self.assertIn("n·p0 = 2", textos)  # 20 * 0.1 = 2 expected events
        self.assertIn("3 éxitos", textos)  # observed events below 5 for the interval
        self.assertAlmostEqual(res["estadistico_z"], (0.15 - 0.1) / math.sqrt(0.09 / 20), places=4)

    def test_alpha_changes_the_interval(self):
        res = ss.cmd_prueba_proporciones(args(eventos=60, n=100, p0=0.5, alfa=0.10))
        self.assertAlmostEqual(res["intervalo_confianza"]["nivel_confianza"], 0.90)
        self.assertAlmostEqual(res["intervalo_confianza"]["superior"], 0.6 + 1.644854 * math.sqrt(0.0024), places=4)

    def test_p_value_just_above_alpha_is_not_shown_as_alpha(self):
        res = ss.cmd_prueba_proporciones(args(eventos=7, n=40, p0=0.1))
        self.assertGreater(res["p"], 0.05)
        self.assertIn("no hay evidencia", res["interpretacion"])


class TestDosProporciones(unittest.TestCase):
    def test_normal_by_hand(self):
        # 45/100 vs 30/100: pooled p = 0.375, se = sqrt(0.375 * 0.625 * 0.02) = 0.068465, z = 0.15 / se = 2.1909
        res = ss.cmd_prueba_proporciones(args(eventos=45, n=100, eventos2=30, n2=100))
        self.assertIn("normal", res["metodo"])
        self.assertAlmostEqual(res["estadistico_z"], 0.15 / math.sqrt(0.375 * 0.625 * 0.02), places=4)
        self.assertAlmostEqual(res["estadistico_z"], 2.1909, places=4)
        self.assertAlmostEqual(res["p"], 2 * stats.norm.sf(2.1909), places=4)
        # interval with the unpooled se = sqrt(0.2475 / 100 + 0.21 / 100) = 0.067639: 0.15 +- 1.96 * se
        ic = res["intervalo_confianza_diferencia"]
        self.assertAlmostEqual(ic["inferior"], 0.15 - 1.96 * math.sqrt(0.004575), places=3)
        self.assertAlmostEqual(ic["superior"], 0.15 + 1.96 * math.sqrt(0.004575), places=3)
        self.assertEqual(res["diferencia"], 0.15)
        self.assertNotIn("advertencias", res)

    def test_normal_matches_statsmodels(self):
        z, p = proportions_ztest([45, 30], [100, 100])
        res = ss.cmd_prueba_proporciones(args(eventos=45, n=100, eventos2=30, n2=100))
        self.assertAlmostEqual(res["estadistico_z"], z, places=4)
        self.assertAlmostEqual(res["p"], p, places=4)

    def test_unequal_sizes_and_direction(self):
        # group 1 lower than group 2: H1 "menor" is the significant side
        z, p = proportions_ztest([18, 40], [100, 120], alternative="smaller")
        res = ss.cmd_prueba_proporciones(args(eventos=18, n=100, eventos2=40, n2=120, alternativa="menor"))
        self.assertAlmostEqual(res["p"], p, places=4)
        self.assertLess(res["estadistico_z"], 0)
        res = ss.cmd_prueba_proporciones(args(eventos=18, n=100, eventos2=40, n2=120, alternativa="mayor"))
        self.assertAlmostEqual(res["p"], 1 - p, places=4)

    def test_fisher_by_hand(self):
        # 2/10 vs 8/10: margins fixed, P(k) = C(10,k) C(10,10-k) / C(20,10) with C(20,10) = 184756.
        # P(0) = 1, P(1) = 100, P(2) = 2025 (over 184756). Two sided = 2 * (1 + 100 + 2025) / 184756.
        res = ss.cmd_prueba_proporciones(args(eventos=2, n=10, eventos2=8, n2=10, metodo="fisher"))
        self.assertEqual(res["metodo"], "exacta de Fisher")
        self.assertAlmostEqual(res["p"], 4252 / 184756, places=4)
        self.assertAlmostEqual(res["razon_de_momios"], (2 * 2) / (8 * 8), places=4)  # ad / bc = 4 / 64

    def test_fisher_one_sided_by_hand(self):
        # H1 p1 < p2 for 2/10 vs 8/10: P(X <= 2) = (1 + 100 + 2025) / 184756
        res = ss.cmd_prueba_proporciones(args(eventos=2, n=10, eventos2=8, n2=10, alternativa="menor", metodo="fisher"))
        self.assertAlmostEqual(res["p"], 2126 / 184756, places=4)
        res = ss.cmd_prueba_proporciones(args(eventos=2, n=10, eventos2=8, n2=10, alternativa="mayor", metodo="fisher"))
        self.assertAlmostEqual(res["p"], stats.fisher_exact([[2, 8], [8, 2]], alternative="greater")[1], places=4)

    def test_fisher_matches_scipy(self):
        res = ss.cmd_prueba_proporciones(args(eventos=3, n=20, eventos2=12, n2=25, metodo="fisher"))
        odds, p = stats.fisher_exact([[3, 17], [12, 13]])
        self.assertAlmostEqual(res["p"], p, places=4)
        self.assertAlmostEqual(res["razon_de_momios"], odds, places=4)

    def test_auto_picks_fisher_for_small_expected_counts(self):
        # 1/8 vs 4/9: pooled p = 5/17, expected events in group 1 = 8 * 5/17 = 2.35 < 5
        res = ss.cmd_prueba_proporciones(args(eventos=1, n=8, eventos2=4, n2=9))
        self.assertEqual(res["metodo"], "exacta de Fisher")
        self.assertIn("Fisher", res["motivo_metodo"])

    def test_expected_count_of_exactly_5_uses_normal(self):
        # 5/10 vs 5/10: pooled p = 0.5 and every expected count is 10 * 0.5 = 5, so "at least 5" holds.
        # Equal groups give z = 0 and p = 1
        res = ss.cmd_prueba_proporciones(args(eventos=5, n=10, eventos2=5, n2=10))
        self.assertIn("normal", res["metodo"])
        self.assertAlmostEqual(res["estadistico_z"], 0.0, places=6)
        self.assertAlmostEqual(res["p"], 1.0, places=6)

    def test_warns_when_a_group_has_fewer_than_5_observed_but_the_rule_of_5_holds(self):
        # 2/10 vs 8/10: pooled p = 0.5, expected counts are all 5, so z is used: z = 0.6 / sqrt(0.25 * 0.2) =
        # 2.6833, p = 2 * (1 - Phi(2.6833)) = 0.0073. Fisher gives 4252 / 184756 = 0.0230, three times larger
        res = ss.cmd_prueba_proporciones(args(eventos=2, n=10, eventos2=8, n2=10))
        self.assertIn("normal", res["metodo"])  # the default method does not change
        self.assertAlmostEqual(res["p"], 0.0073, places=4)
        self.assertTrue(any("valor p de z puede ser optimista" in t and "--metodo fisher" in t
                            for t in res["advertencias"]))
        # with 5 or more observed in every cell there is no such warning
        res = ss.cmd_prueba_proporciones(args(eventos=45, n=100, eventos2=30, n2=100))
        self.assertNotIn("advertencias", res)

    def test_forced_normal_warns_when_conditions_fail(self):
        res = ss.cmd_prueba_proporciones(args(eventos=1, n=8, eventos2=4, n2=9, metodo="normal"))
        self.assertTrue(any("frecuencias esperadas" in t for t in res["advertencias"]))
        self.assertIn("normal", res["metodo"])

    def test_normal_with_zero_events_in_both_groups_is_refused(self):
        self.assertIn("--metodo fisher", error(eventos=0, n=10, eventos2=0, n2=12, metodo="normal"))

    def test_zero_events_in_both_groups_auto_uses_fisher_and_p_is_one(self):
        res = ss.cmd_prueba_proporciones(args(eventos=0, n=10, eventos2=0, n2=12))
        self.assertEqual(res["metodo"], "exacta de Fisher")
        self.assertAlmostEqual(res["p"], 1.0)


    def test_interval_of_the_difference_is_not_estimable_without_events(self):
        # 0/10 vs 0/12: the unpooled standard error is 0, so the Wald interval would be [0, 0]
        res = ss.cmd_prueba_proporciones(args(eventos=0, n=10, eventos2=0, n2=12))
        ic = res["intervalo_confianza_diferencia"]
        self.assertIsNone(ic["inferior"])
        self.assertIsNone(ic["superior"])
        self.assertIn("no estimable", ic["nota"])
        self.assertIn("dentro de cada grupo", ic["nota"])
        self.assertNotIn("ninguno de los dos grupos", ic["nota"])
        self.assertIn("advertencias", res)  # the existing warning about few observed counts stays
        # with some variation the interval is still reported
        res = ss.cmd_prueba_proporciones(args(eventos=0, n=10, eventos2=3, n2=12))
        self.assertIsNotNone(res["intervalo_confianza_diferencia"]["inferior"])


class TestEntradas(unittest.TestCase):
    def test_errors_are_clear_and_in_spanish(self):
        self.assertIn("más eventos", error(eventos=11, n=10, p0=0.5))
        self.assertIn("--p0", error(eventos=5, n=10))
        self.assertIn("no aplica a 2 grupos", error(eventos=5, n=10, eventos2=3, n2=10, p0=0.5))
        self.assertIn("entre 0 y 1", error(eventos=5, n=10, p0=1.0))
        self.assertIn("entero", error(eventos=2.5, n=10, p0=0.5))
        self.assertIn("entero", error(eventos=float("nan"), n=10, p0=0.5))
        self.assertIn("n = 0", error(eventos=0, n=0, p0=0.5))
        self.assertIn("no aplica", error(eventos=5, n=10, p0=0.5, metodo="fisher"))
        self.assertIn("no aplica", error(eventos=5, n=10, eventos2=3, n2=10, metodo="exacto"))
        self.assertIn("--alfa", error(eventos=5, n=10, p0=0.5, alfa=1.5))
        self.assertIn("uno de los dos", error())
        self.assertIn("--n2", error(eventos=5, n=10, eventos2=3))

    def test_file_and_counts_cannot_be_mixed(self):
        self.assertIn("uno de los dos", error(archivo="x.csv", eventos=5, n=10, col="y", exito="1"))


class TestArchivo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto, *extra, ok=True):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "prueba-proporciones", str(ruta), *extra, "--json"],
                           capture_output=True, encoding="utf-8")
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode, 0)
        return p.stderr

    def test_one_sample_counts_from_a_column(self):
        # 14 rows, 3 defective (1): same result as the counts 3 of 14
        datos = "Defecto\n" + "\n".join(["1"] * 3 + ["0"] * 11) + "\n"
        res = self.correr(datos, "--col", "Defecto", "--exito", "1", "--p0", "0.1")
        esperado = ss.cmd_prueba_proporciones(args(eventos=3, n=14, p0=0.1))
        self.assertEqual((res["eventos"], res["n"]), (3, 14))
        self.assertEqual(res["p"], esperado["p"])
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 0)

    def test_text_labels_and_two_groups(self):
        filas = ["A,Defectuoso"] * 4 + ["A,Bueno"] * 16 + ["B,Defectuoso"] * 9 + ["B,Bueno"] * 11
        datos = "Linea,Estado\n" + "\n".join(filas) + "\n"
        res = self.correr(datos, "--col", "Estado", "--grupo", "Linea", "--exito", "Defectuoso")
        self.assertEqual(res["grupos"]["A"], {"n": 20, "eventos": 4, "proporcion": 0.2})
        self.assertEqual(res["grupos"]["B"], {"n": 20, "eventos": 9, "proporcion": 0.45})
        # 4/20 vs 9/20: the first level in alphabetical order is group 1
        self.assertEqual(res["diferencia"], -0.25)
        z, p = proportions_ztest([4, 9], [20, 20])
        self.assertAlmostEqual(res["p"], p, places=4)  # expected counts are 6.5 and 13.5, all at least 5

    def test_blank_cells_are_dropped_and_reported(self):
        # the last data line is a blank cell: reported with its file row and not counted as a good piece
        datos = "Linea,Defecto\nA,1\nA,1\nA,1\nA,0\nA,0\nA,0\nA,0\nA,0\nA,0\nA,0\nA,0\nA,0\nA,\n"
        res = self.correr(datos, "--col", "Defecto", "--exito", "1", "--p0", "0.1")
        self.assertEqual(res["n"], 12)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)
        self.assertEqual(res["filas_ignoradas"]["detalle"][0]["fila"], 14)

    def test_more_than_two_values_stops(self):
        err = self.correr("Defecto\n1\n0\n2\n", "--col", "Defecto", "--exito", "1", "--p0", "0.1", ok=False)
        self.assertIn("más de 2 valores", err)

    def test_mixed_case_values_suggest_checking_case_and_spaces(self):
        err = self.correr("Defecto\nSI\nsi\nNO\n", "--col", "Defecto", "--exito", "SI", "--p0", "0.1", ok=False)
        self.assertIn("más de 2 valores", err)
        self.assertIn("mayúsculas y espacios", err)

    def test_success_value_must_exist(self):
        err = self.correr("Defecto\n1\n0\n1\n", "--col", "Defecto", "--exito", "Si", "--p0", "0.1", ok=False)
        self.assertIn("--exito", err)
        self.assertIn("Valores encontrados", err)

    def test_group_column_needs_two_levels(self):
        err = self.correr("G,Y\nA,1\nB,0\nC,1\n", "--col", "Y", "--grupo", "G", "--exito", "1", ok=False)
        self.assertIn("exactamente 2 grupos", err)

    def test_missing_column(self):
        err = self.correr("Y\n1\n0\n", "--col", "Z", "--exito", "1", "--p0", "0.5", ok=False)
        self.assertIn("no existe la columna", err)

    def test_counts_through_the_cli(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "prueba-proporciones", "--eventos", "60", "--n", "100",
                            "--p0", "0.5", "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertAlmostEqual(json.loads(p.stdout)["p"], 0.0455003, places=4)


if __name__ == "__main__":
    unittest.main()
