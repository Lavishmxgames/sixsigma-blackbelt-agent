"""Tests for prueba-z, prueba-varianza and prueba-signo (issue #186). Invented data only.

Expected values come from hand computation: the normal distribution through math.erfc, the chi-square
with an even number of degrees of freedom through its closed Poisson sum, and binomial sums with
math.comb. scipy is used only to invert the closed form for the interval limits (by bisection here).
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
Z975 = 1.959963984540054  # tables: 1.96
Z95 = 1.6448536269514722  # tables: 1.645


def fi(z):
    """Standard normal distribution function."""
    return 0.5 * math.erfc(-z / math.sqrt(2))


def chi2_sf(x, gl):
    """P(chi2 > x) for an even gl: the Poisson sum exp(-x/2) * sum (x/2)^k / k!, k < gl/2."""
    assert gl % 2 == 0
    return math.exp(-x / 2) * sum((x / 2) ** k / math.factorial(k) for k in range(gl // 2))


def chi2_cuantil_superior(cola, gl):
    bajo, alto = 0.0, 1000.0
    for _ in range(200):
        medio = (bajo + alto) / 2
        bajo, alto = (medio, alto) if chi2_sf(medio, gl) > cola else (bajo, medio)
    return bajo


def correr(*args, filas=None):
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "datos.csv"
        extra = []
        if filas is not None:
            ruta.write_text("x\n" + "\n".join(str(v) for v in filas) + "\n", encoding="utf-8")
            extra = [str(ruta), "--col", "x"]
        return subprocess.run([sys.executable, str(SCRIPT), args[0], *extra, *args[1:], "--json"],
                              capture_output=True, encoding="utf-8")


def ok(*args, filas=None):
    p = correr(*args, filas=filas)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class PruebaZ(unittest.TestCase):
    def test_summarized_two_sided_by_hand(self):
        # n=25, mean 10.2, mu0 10, sigma 0.5: se = 0.1, z = 2
        r = ok("prueba-z", "--n", "25", "--media", "10.2", "--objetivo", "10", "--sigma", "0.5")
        self.assertAlmostEqual(r["estadistico_z"], 2.0, places=4)
        self.assertAlmostEqual(r["p"], 2 * fi(-2), places=4)
        self.assertAlmostEqual(r["intervalo_confianza_media"]["inferior"], 10.2 - Z975 * 0.1, places=5)
        self.assertAlmostEqual(r["intervalo_confianza_media"]["superior"], 10.2 + Z975 * 0.1, places=5)
        self.assertNotIn("filas_ignoradas", r)

    def test_one_sided_has_one_bound_and_the_right_tail(self):
        base = ("prueba-z", "--n", "25", "--media", "10.2", "--objetivo", "10", "--sigma", "0.5", "--alternativa")
        mayor, menor = ok(*base, "mayor"), ok(*base, "menor")
        self.assertAlmostEqual(mayor["p"], 1 - fi(2), places=5)
        self.assertAlmostEqual(menor["p"], fi(2), places=4)
        self.assertAlmostEqual(mayor["intervalo_confianza_media"]["inferior"], 10.2 - Z95 * 0.1, places=5)
        self.assertIsNone(mayor["intervalo_confianza_media"]["superior"])
        self.assertIsNone(menor["intervalo_confianza_media"]["inferior"])

    def test_a_file_reports_the_ignored_rows(self):
        r = ok("prueba-z", "--objetivo", "10", "--sigma", "1", filas=[11, 12, 13, "n/d"])
        self.assertEqual((r["n"], r["media"]), (3, 12.0))
        self.assertAlmostEqual(r["estadistico_z"], 2 * math.sqrt(3), places=4)
        self.assertEqual(r["filas_ignoradas"]["cantidad"], 1)

    def test_very_small_and_very_large_means_keep_their_figures(self):
        # n=25, sigma 2e-8: se = 4e-9, so the limits are 3.2e-7 -+ 1.96 * 4e-9
        r = ok("prueba-z", "--n", "25", "--media", "3.2e-7", "--objetivo", "3e-7", "--sigma", "2e-8")
        ic = r["intervalo_confianza_media"]
        self.assertAlmostEqual(ic["inferior"] / (3.2e-7 - Z975 * 4e-9), 1, places=8)
        self.assertAlmostEqual(ic["superior"] / (3.2e-7 + Z975 * 4e-9), 1, places=8)
        grande = ok("prueba-z", "--n", "25", "--media", "1000000.4", "--objetivo", "1000000", "--sigma", "0.5")
        self.assertEqual(grande["media"], 1000000.4)

    def test_another_alpha_and_the_wording_without_evidence(self):
        r = ok("prueba-z", "--n", "25", "--media", "10.1", "--objetivo", "10", "--sigma", "0.5", "--alfa", "0.10")
        self.assertEqual(r["intervalo_confianza_media"]["nivel_confianza"], 0.9)
        self.assertAlmostEqual(r["intervalo_confianza_media"]["inferior"], 10.1 - Z95 * 0.1, places=8)
        self.assertIn("para afirmar que la media difiere", r["interpretacion"])

    def test_bad_input_stops_without_a_verdict(self):
        for args, filas in ((("--n", "1e300", "--media", "1", "--sigma", "1"), None),
                            (("--n", "5", "--media", "1", "--sigma", "0"), None),
                            (("--n", "5", "--sigma", "1"), None),
                            (("--n", "0", "--media", "1", "--sigma", "1"), None),
                            (("--sigma", "1"), None),
                            (("--sigma", "1", "--media", "3"), [1, 2, 3]),
                            (("--sigma", "1"), ["a", "b"])):
            with self.subTest(args=args, filas=filas):
                p = correr("prueba-z", "--objetivo", "10", *args, filas=filas)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("Error", p.stderr)
                self.assertEqual(p.stdout, "")


class PruebaVarianza(unittest.TestCase):
    # n=11 (gl=10), s=2, sigma0=1: chi2 = 40
    BASE = ("prueba-varianza", "--n", "11", "--desv", "2", "--objetivo", "1", "--escala", "desv")

    def test_statistic_p_and_interval_by_hand(self):
        r = ok(*self.BASE)
        self.assertAlmostEqual(r["estadistico_chi2"], 40.0, places=4)
        self.assertAlmostEqual(r["p"] / (2 * chi2_sf(40, 10)), 1, places=3)
        ic = r["intervalo_confianza_varianza"]
        self.assertAlmostEqual(ic["inferior"], 40 / chi2_cuantil_superior(0.025, 10), places=4)
        self.assertAlmostEqual(ic["superior"], 40 / chi2_cuantil_superior(0.975, 10), places=3)
        self.assertAlmostEqual(r["intervalo_confianza_desv"]["inferior"], math.sqrt(ic["inferior"]), places=4)
        self.assertTrue(r["advertencias"])  # summarized data: normality cannot be checked

    def test_one_sided(self):
        mayor = ok(*self.BASE, "--alternativa", "mayor")
        menor = ok(*self.BASE, "--alternativa", "menor")
        self.assertAlmostEqual(mayor["p"] / chi2_sf(40, 10), 1, places=3)
        self.assertAlmostEqual(menor["p"], 1 - chi2_sf(40, 10), places=4)
        self.assertIsNone(mayor["intervalo_confianza_desv"]["superior"])
        self.assertIsNone(menor["intervalo_confianza_desv"]["inferior"])
        # one bound leaves all of alpha in one tail: 40 / chi2 with 0.05 above (mayor) or 0.95 above (menor)
        self.assertAlmostEqual(mayor["intervalo_confianza_varianza"]["inferior"],
                               40 / chi2_cuantil_superior(0.05, 10), places=5)
        self.assertAlmostEqual(menor["intervalo_confianza_varianza"]["superior"],
                               40 / chi2_cuantil_superior(0.95, 10), places=4)

    def test_variance_scale_and_variance_input_give_the_same_test(self):
        a = ok("prueba-varianza", "--n", "11", "--varianza", "4", "--objetivo", "9", "--escala", "varianza")
        b = ok("prueba-varianza", "--n", "11", "--desv", "2", "--objetivo", "3", "--escala", "desv")
        self.assertEqual((a["estadistico_chi2"], a["p"]), (b["estadistico_chi2"], b["p"]))
        self.assertAlmostEqual(a["estadistico_chi2"], 40 / 9, places=4)

    def test_a_file_checks_normality(self):
        r = ok("prueba-varianza", "--objetivo", "1", "--escala", "desv", filas=[1, 2, 3, 4, 5, ""])
        self.assertAlmostEqual(r["estadistico_chi2"], 10.0, places=4)  # (n-1) s2 = 10
        self.assertIn("veredicto", r["normalidad"])
        skew = ok("prueba-varianza", "--objetivo", "1", "--escala", "desv", filas=[1] * 9 + [2] * 3 + [30, 60])
        self.assertTrue(skew["advertencias"])

    def test_bad_input_stops_without_a_verdict(self):
        for args, filas in ((("--n", "1", "--desv", "1"), None),
                            (("--n", "5", "--desv", "1e-200"), None),
                            (("--n", "1e300", "--desv", "1"), None),
                            ((), ["1e-200", "2e-200", "3e-200"]),
                            (("--n", "5", "--desv", "0"), None),
                            (("--n", "5",), None),
                            (("--n", "5", "--desv", "1", "--varianza", "1"), None),
                            ((), [7, 7, 7]),
                            ((), [7])):
            with self.subTest(args=args, filas=filas):
                p = correr("prueba-varianza", "--objetivo", "1", "--escala", "desv", *args, filas=filas)
                self.assertNotEqual(p.returncode, 0)
                self.assertNotIn("Traceback", p.stderr)
                self.assertEqual(p.stdout, "")

    def test_an_alpha_that_underflows_the_quantile_is_a_message(self):
        for alfa in ("1e-200", "1e-161"):
            with self.subTest(alfa=alfa):
                p = correr("prueba-varianza", "--n", "2", "--desv", "1", "--objetivo", "1", "--escala", "desv",
                           "--alfa", alfa)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("--alfa es demasiado pequeño", p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_the_scale_of_the_target_is_required(self):
        p = correr("prueba-varianza", "--n", "5", "--desv", "1", "--objetivo", "1")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("--escala", p.stderr)


class PruebaSigno(unittest.TestCase):
    # 9 above, 1 below, 2 equal to 10
    DATOS = [11] * 9 + [9] + [10, 10]

    def cola(self, desde, n):
        return sum(math.comb(n, k) for k in range(desde, n + 1)) / 2 ** n

    def test_exact_binomial_by_hand(self):
        r = ok("prueba-signo", "--objetivo", "10", filas=self.DATOS)
        self.assertEqual(r["conteos"], {"debajo": 1, "iguales": 2, "arriba": 9})
        self.assertEqual((r["n"], r["n_efectivo"], r["mediana"]), (12, 10, 11.0))
        self.assertAlmostEqual(r["p"], 2 * 11 / 1024, places=5)
        for alternativa, p in (("mayor", self.cola(9, 10)), ("menor", 1 - self.cola(10, 10))):
            with self.subTest(alternativa=alternativa):
                got = ok("prueba-signo", "--objetivo", "10", "--alternativa", alternativa, filas=self.DATOS)
                self.assertAlmostEqual(got["p"], p, places=4)

    def test_too_few_values_cannot_conclude(self):
        r = ok("prueba-signo", "--objetivo", "0", filas=[1, 2, 3, 4, 5])
        self.assertAlmostEqual(r["p"], 2 / 32, places=6)
        self.assertIn("No se puede concluir", r["interpretacion"])
        self.assertNotIn("no se rechaza H0 (sin evidencia suficiente)", r["decision"])
        one_sided = ok("prueba-signo", "--objetivo", "0", "--alternativa", "mayor", filas=[1, 2, 3, 4, 5])
        self.assertAlmostEqual(one_sided["p"], 1 / 32, places=6)  # 5 values are enough for one tail

    def test_the_median_keeps_its_figures(self):
        r = ok("prueba-signo", "--objetivo", "1000000", filas=[1000000.3, 1000000.4, 1000000.5])
        self.assertEqual(r["mediana"], 1000000.4)

    def test_nothing_left_stops_and_ignored_rows_are_reported(self):
        p = correr("prueba-signo", "--objetivo", "3", filas=[3, 3, 3])
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")
        r = ok("prueba-signo", "--objetivo", "0", filas=[1, "x", 2])
        self.assertEqual(r["filas_ignoradas"]["cantidad"], 1)


if __name__ == "__main__":
    unittest.main()
