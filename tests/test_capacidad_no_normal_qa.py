"""QA tests for capability with non-normal data (PR for issue #17).

References that do not depend on the code under test:
* NIST/SEMATECH e-Handbook of Statistical Methods, case study 1.4.2.9, fatigue life of aluminum
  alloy specimens (Birnbaum and Saunders 1958). Data in 1.4.2.9.1, maximum likelihood estimates
  in 1.4.2.9.2: Gaussian mean 1401, standard deviation 389; gamma shape 11.85, rate 0.00846.
  https://www.itl.nist.gov/div898/handbook/eda/section4/eda4291.htm and eda4292.htm
  The R code of the same case study gives xbar = 1400.91 and sdx = 391.32 (divisor n - 1).
* scipy.stats.boxcox, an independent implementation of the Box and Cox (1964) estimate and interval.
* Closed form quantiles of the Weibull distribution.
Every other data set is invented, with a fixed seed.
"""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402

# NIST e-Handbook 1.4.2.9.1: fatigue life in thousands of cycles, n = 101 (public data, not company data).
FATIGA_NIST = [
    370, 1016, 1235, 1419, 1567, 1820, 706, 1018, 1238, 1420, 1578, 1868, 716, 1020, 1252, 1420, 1594,
    1881, 746, 1055, 1258, 1450, 1602, 1890, 785, 1085, 1262, 1452, 1604, 1893, 797, 1102, 1269, 1475,
    1608, 1895, 844, 1102, 1270, 1478, 1630, 1910, 855, 1108, 1290, 1481, 1642, 1923, 858, 1115, 1293,
    1485, 1674, 1940, 886, 1120, 1300, 1502, 1730, 1945, 886, 1134, 1310, 1505, 1750, 2023, 930, 1140,
    1313, 1513, 1750, 2100, 960, 1199, 1315, 1522, 1763, 2130, 988, 1200, 1330, 1522, 1768, 2215, 990,
    1200, 1355, 1530, 1781, 2268, 1000, 1203, 1390, 1540, 1782, 2440, 1010, 1222, 1416, 1560, 1792,
]
P_BAJO, P_ALTO = 0.00135, 0.99865  # ISO 22514-2 tail points, Φ(-3) and Φ(3) rounded as published


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, valores, nombre="datos.csv", **extra) -> str:
        ruta = Path(self.dir.name) / nombre
        pd.DataFrame({"Y": valores, **extra}).to_csv(ruta, index=False)
        return str(ruta)

    def capacidad(self, ruta, **kw):
        base = dict(archivo=ruta, col="Y", lie=None, lse=None, subgrupo=None,
                    transformacion=None, percentiles=None, lambda_=None)
        base.update(kw)
        with contextlib.redirect_stderr(io.StringIO()):
            return ss.cmd_capacidad(Namespace(**base))


class TestNistFatigueLife(Base):
    """Published maximum likelihood fits of NIST case study 1.4.2.9."""

    def test_data_set_matches_the_published_summary(self):
        self.assertEqual(len(FATIGA_NIST), 101)
        self.assertAlmostEqual(np.mean(FATIGA_NIST), 1400.91, places=2)
        self.assertAlmostEqual(np.std(FATIGA_NIST, ddof=1), 391.32, places=2)

    def test_gamma_fit_matches_nist(self):
        res = self.capacidad(self.csv(FATIGA_NIST), lie=500, lse=2600, percentiles="gamma")
        ajuste = res["ajustes"][0]
        self.assertEqual(ajuste["distribucion"], "gamma")
        # Published to 4 digits; the exact maximum likelihood value is 11.8551, solved from
        # ln k - ψ(k) = ln(mean) - mean(ln x), so the tolerance covers the rounding of the table.
        self.assertAlmostEqual(ajuste["forma"], 11.85, delta=0.01)
        self.assertAlmostEqual(1 / ajuste["escala"], 0.00846, delta=0.000005)  # rate = 1 / scale

    def test_gamma_percentiles_and_indices_from_the_published_parameters(self):
        # Percentiles of the published gamma, not of the fit under test. The published parameters
        # have 4 and 3 significant digits, so the tolerance is 0.5 %.
        g = stats.gamma(11.85, scale=1 / 0.00846)
        p_bajo, p50, p_alto = g.ppf(P_BAJO), g.ppf(0.5), g.ppf(P_ALTO)
        lie, lse = 500.0, 2600.0
        res = self.capacidad(self.csv(FATIGA_NIST), lie=lie, lse=lse, percentiles="gamma")
        pct = res["percentiles"]
        for obtenido, esperado in ((pct["P0.135"], p_bajo), (pct["P50 (mediana)"], p50), (pct["P99.865"], p_alto)):
            self.assertAlmostEqual(obtenido / esperado, 1, delta=0.005)
        ppu, ppl = (lse - p50) / (p_alto - p50), (p50 - lie) / (p50 - p_bajo)
        self.assertAlmostEqual(res["largo_plazo"]["PPU"], ppu, delta=0.01)
        self.assertAlmostEqual(res["largo_plazo"]["PPL"], ppl, delta=0.01)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], min(ppu, ppl), delta=0.01)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], (lse - lie) / (p_alto - p_bajo), delta=0.01)

    def test_normal_percentiles_give_the_published_mean_and_sd(self):
        res = self.capacidad(self.csv(FATIGA_NIST), lie=500, lse=2600, percentiles="normal")
        m, s = 1400.91, 391.32  # NIST R code of the case study
        self.assertAlmostEqual(res["largo_plazo"]["PPU"], (2600 - m) / (3 * s), places=3)
        self.assertAlmostEqual(res["largo_plazo"]["PPL"], (m - 500) / (3 * s), places=3)


class TestBoxCoxAgainstScipy(Base):
    def test_lambda_and_interval_match_scipy_boxcox(self):
        rng = np.random.default_rng(1748)
        conjuntos = [np.round(rng.lognormal(1, 0.5, 150), 4), np.round(rng.gamma(2, 3, 120), 3),
                     np.round(rng.weibull(1.5, 100) * 10 + 0.01, 3), np.array(FATIGA_NIST, dtype=float)]
        for x in conjuntos:
            with self.subTest(n=len(x)):
                lam, (bajo, alto) = ss.lambda_box_cox(x)
                _, lam_sp, (bajo_sp, alto_sp) = stats.boxcox(x, alpha=0.05)
                self.assertAlmostEqual(lam, lam_sp, places=6)
                self.assertAlmostEqual(bajo, bajo_sp, places=6)
                self.assertAlmostEqual(alto, alto_sp, places=6)

    def test_negative_lambda_keeps_the_order_of_the_limits(self):
        x = np.round(np.random.default_rng(3).lognormal(1, 0.5, 120), 4)
        res = self.capacidad(self.csv(x), lie=0.8, lse=12.0, transformacion="box-cox", lambda_=-1.5)
        self.assertLess(res["LIE_transformado"], res["LSE_transformado"])
        # Data and limits are divided by the geometric mean G before the transformation (fix of the
        # low variation defect), so the limit is ((12 / G)^λ - 1) / λ.
        g = math.exp(np.log(x).mean())
        self.assertAlmostEqual(res["LSE_transformado"], ((12.0 / g) ** -1.5 - 1) / -1.5, places=5)

    def test_low_variation_data_do_not_collapse(self):
        # A dimension of 1000 mm with σ = 0.5 and limits 998 and 1002, normal data. The likelihood of λ
        # is flat, λ lands on -5 and (x^-5 - 1) / -5 rounds to the same number for every value. The
        # script then reports Ppk -0.33 and 1 000 000 PPM. Box-Cox indices do not change when x is
        # divided by a positive constant, so the expected Ppk is the one of x / G, close to the normal one.
        x = np.round(np.random.default_rng(9).normal(1000, 0.5, 100), 3)
        normal = self.capacidad(self.csv(x), lie=998, lse=1002)
        try:
            res = self.capacidad(self.csv(x), lie=998, lse=1002, transformacion="box-cox")
        except SystemExit:
            return  # a clear stop is also acceptable
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], normal["largo_plazo"]["Ppk"], delta=0.05)
        self.assertLess(res["ppm_esperado_largo_plazo"], 1000)


class TestPercentilesMessyInput(Base):
    def test_weibull_percentiles_with_the_closed_form_quantile(self):
        x = np.round(np.random.default_rng(21).weibull(1.8, 200) * 4, 3)
        res = self.capacidad(self.csv(x), lse=14.0, percentiles="weibull")
        k, esc = res["ajustes"][0]["forma"], res["ajustes"][0]["escala"]
        q = lambda p: esc * (-math.log(1 - p)) ** (1 / k)  # noqa: E731
        p50, p_alto = q(0.5), q(stats.norm.cdf(3))
        self.assertAlmostEqual(res["percentiles"]["P99.865"], p_alto, places=3)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], (14.0 - p50) / (p_alto - p50), places=3)
        self.assertIsNone(res["largo_plazo"]["Pp"])
        self.assertAlmostEqual(res["ppm_esperado_largo_plazo"], math.exp(-(14.0 / esc) ** k) * 1e6, delta=0.2)

    def test_semicolon_file_with_decimal_commas_and_an_empty_cell(self):
        x = np.round(np.random.default_rng(5).lognormal(1, 0.4, 60), 3)
        ruta = Path(self.dir.name) / "coma.csv"
        filas = [f"{v:.3f}".replace(".", ",") for v in x] + [""]
        ruta.write_text("Y;Lote\n" + "\n".join(f"{v};1" for v in filas) + "\n", encoding="utf-8")
        res = self.capacidad(str(ruta), lse=12.0, percentiles="lognormal")
        ln = np.log(x)
        self.assertEqual(res["n"], 60)
        self.assertAlmostEqual(res["ajustes"][0]["ubicacion (media de ln x)"], ln.mean(), places=5)
        self.assertAlmostEqual(res["ajustes"][0]["escala (desv. de ln x)"], ln.std(ddof=0), places=5)  # MLE, divisor n
        self.assertAlmostEqual(res["percentiles"]["P50 (mediana)"], math.exp(ln.mean()), places=4)

    def test_zeros_reduce_auto_to_the_classic_normal_indices(self):
        x = [0.0] + list(np.round(np.random.default_rng(8).gamma(2, 2, 80), 3))
        clasico = self.capacidad(self.csv(x), lse=20.0)
        res = self.capacidad(self.csv(x), lse=20.0, percentiles="auto")
        self.assertEqual(res["distribucion"], "normal")
        self.assertEqual(res["largo_plazo"]["Ppk"], clasico["largo_plazo"]["Ppk"])

    def test_lambda_with_percentiles_is_an_error(self):
        with self.assertRaises(SystemExit) as cm:
            self.capacidad(self.csv([1.0, 2.0, 3.0, 4.0]), lse=9.0, percentiles="auto", lambda_=0.5)
        self.assertIn("--lambda", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
