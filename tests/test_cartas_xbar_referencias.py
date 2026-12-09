"""QA tests for carta-xbar-r and carta-xbar-s against references that do not depend on the code.

References:
* Piston ring data: Montgomery, Introduction to Statistical Quality Control, inside diameter,
  25 preliminary samples of 5. Taken from the R package qcc 2.7 (CRAN), data set `pistonrings`.
  Expected values are the outputs printed in the qcc 2.7 vignette "A quick tour of qcc".
* NIST/SEMATECH e-Handbook of Statistical Methods, section 6.3.2.1, table of A2, D3 and D4.
* Closed forms for n = 3: d2 = 3 / sqrt(pi) and E[R^2] = 2 + 3 sqrt(3) / pi.
* Unequal sizes: an implementation of Minitab's Sbar formula written separately from the code
  under test (the same formula is qcc's "MVLUE-SD"). Its numbers are written below as constants.
"""
import math
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402

PISTONES = (
    (74.030, 74.002, 74.019, 73.992, 74.008),
    (73.995, 73.992, 74.001, 74.011, 74.004),
    (73.988, 74.024, 74.021, 74.005, 74.002),
    (74.002, 73.996, 73.993, 74.015, 74.009),
    (73.992, 74.007, 74.015, 73.989, 74.014),
    (74.009, 73.994, 73.997, 73.985, 73.993),
    (73.995, 74.006, 73.994, 74.000, 74.005),
    (73.985, 74.003, 73.993, 74.015, 73.988),
    (74.008, 73.995, 74.009, 74.005, 74.004),
    (73.998, 74.000, 73.990, 74.007, 73.995),
    (73.994, 73.998, 73.994, 73.995, 73.990),
    (74.004, 74.000, 74.007, 74.000, 73.996),
    (73.983, 74.002, 73.998, 73.997, 74.012),
    (74.006, 73.967, 73.994, 74.000, 73.984),
    (74.012, 74.014, 73.998, 73.999, 74.007),
    (74.000, 73.984, 74.005, 73.998, 73.996),
    (73.994, 74.012, 73.986, 74.005, 74.007),
    (74.006, 74.010, 74.018, 74.003, 74.000),
    (73.984, 74.002, 74.003, 74.005, 73.997),
    (74.000, 74.010, 74.013, 74.020, 74.003),
    (73.988, 74.001, 74.009, 74.005, 73.996),
    (74.004, 73.999, 73.990, 74.006, 74.009),
    (74.010, 73.989, 73.990, 74.009, 74.014),
    (74.015, 74.008, 73.993, 74.000, 74.010),
    (73.982, 73.984, 73.995, 74.017, 74.013),
)


def filas_pistones(quitar=()):
    """Rows (sample, diameter) in file order. `quitar` holds 1 based row positions to drop."""
    filas = [(i, y) for i, fila in enumerate(PISTONES, start=1) for y in fila]
    return [f for k, f in enumerate(filas, start=1) if k not in quitar]


class ConArchivo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, tipo, filas=None, texto=None, col="Y", subgrupo="Lote"):
        ruta = Path(self.dir.name) / "datos.csv"
        if texto is not None:
            ruta.write_text(texto, encoding="utf-8")
        else:
            pd.DataFrame(filas, columns=[subgrupo, col]).to_csv(ruta, index=False)
        fn = ss.cmd_carta_xbar_r if tipo == "R" else ss.cmd_carta_xbar_s
        return fn(Namespace(archivo=str(ruta), col=col, subgrupo=subgrupo, grafica=None))


class TestPistonesQcc(ConArchivo):
    # qcc 2.7 vignette, x-bar chart with 2 sigma warning limits: 73.99242 and 74.00993.
    # So the center is their midpoint and the 3 sigma half width is 1.5 times their half width.
    CENTRO = (73.99242 + 74.00993) / 2
    SEMI_3S_R = 1.5 * (74.00993 - 73.99242) / 2

    def test_xbar_r_matches_qcc(self):
        res = self.correr("R", filas_pistones())
        # qcc R chart: center 0.02276, standard deviation 0.009785039, UCL 0.04812533, LCL 0.
        self.assertAlmostEqual(res["carta_R"]["LC"], 0.02276, delta=1e-9)
        self.assertAlmostEqual(res["sigma_dentro"], 0.009785039, delta=2e-6)
        self.assertAlmostEqual(res["carta_R"]["LCS"], 0.04812533, delta=5e-6)
        self.assertEqual(res["carta_R"]["LCI"], 0.0)
        self.assertAlmostEqual(res["carta_Xbar"]["LC"], self.CENTRO, delta=1e-5)
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"] - res["carta_Xbar"]["LC"], self.SEMI_3S_R, delta=1e-5)
        self.assertAlmostEqual(res["carta_Xbar"]["LC"] - res["carta_Xbar"]["LCI"], self.SEMI_3S_R, delta=1e-5)
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertEqual(res["regla1_R_fuera_de_limites"], "ninguno")

    def test_xbar_s_matches_qcc(self):
        res = self.correr("S", filas_pistones())
        # qcc S chart: center 0.009240037, standard deviation 0.009829977, UCL 0.01930242, LCL 0.
        self.assertAlmostEqual(res["carta_S"]["LC"], 0.009240037, delta=2e-6)
        self.assertAlmostEqual(res["sigma_dentro"], 0.009829977, delta=2e-6)
        self.assertAlmostEqual(res["carta_S"]["LCS"], 0.01930242, delta=2e-6)
        self.assertEqual(res["carta_S"]["LCI"], 0.0)
        # Xbar limits: center +- 3 * 0.009829977 / sqrt(5) = center +- 0.013188.
        semi = 3 * 0.009829977 / math.sqrt(5)
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], self.CENTRO + semi, delta=1e-5)
        self.assertAlmostEqual(res["carta_Xbar"]["LCI"], self.CENTRO - semi, delta=1e-5)

    def test_unequal_sizes_center_matches_qcc_and_sigma_matches_minitab_formula(self):
        # qcc 2.7 vignette, "Variable control limits": these 12 rows are removed, leaving
        # 4 samples of 3, 4 of 4 and 17 of 5 (113 values). qcc prints the center 74.00075.
        quitar = {9, 10, 30, 35, 45, 64, 65, 74, 75, 85, 99, 100}
        res = self.correr("S", filas_pistones(quitar))
        self.assertEqual(res["n_total"], 113)
        self.assertEqual(res["tamano_subgrupo"], "variable (3 a 5)")
        self.assertAlmostEqual(res["carta_Xbar"]["LC"], 74.00075, delta=1e-5)
        # Separate implementation of Minitab's unbiased Sbar method:
        # sigma = sum(h_i s_i / c4_i) / sum(h_i), h_i = c4_i^2 / (1 - c4_i^2) -> 0.01010858.
        self.assertAlmostEqual(res["sigma_dentro"], 0.01010858, delta=2e-6)
        esperado_xbar = {3: (74.018261, 73.983244), 4: (74.015915, 73.985589), 5: (74.014314, 73.987190)}
        esperado_s = {3: (0.008958, 0.023007), 4: (0.009313, 0.021104), 5: (0.009502, 0.019849)}
        for d in res["carta_Xbar"]["limites_por_tamano"]:
            with self.subTest(carta="Xbar", n=d["n"]):
                self.assertAlmostEqual(d["LCS"], esperado_xbar[d["n"]][0], delta=2e-6)
                self.assertAlmostEqual(d["LCI"], esperado_xbar[d["n"]][1], delta=2e-6)
        for d in res["carta_S"]["limites_por_tamano"]:
            with self.subTest(carta="S", n=d["n"]):
                self.assertAlmostEqual(d["LC"], esperado_s[d["n"]][0], delta=2e-6)
                self.assertAlmostEqual(d["LCS"], esperado_s[d["n"]][1], delta=2e-6)
                self.assertEqual(d["LCI"], 0.0)


class TestConstantesReferencia(unittest.TestCase):
    def test_nist_table_a2_d3_d4(self):
        # NIST/SEMATECH e-Handbook 6.3.2.1. The table rounds to 3 decimals and NIST prints
        # D4(3) = 2.575 and D4(5) = 2.115, so allow a little more than half a unit.
        nist = {2: (1.880, 0, 3.267), 3: (1.023, 0, 2.575), 4: (0.729, 0, 2.282), 5: (0.577, 0, 2.115),
                6: (0.483, 0, 2.004), 7: (0.419, 0.076, 1.924), 8: (0.373, 0.136, 1.864),
                9: (0.337, 0.184, 1.816), 10: (0.308, 0.223, 1.777)}
        for n, fila in nist.items():
            k = ss.constantes_carta(n)
            for nombre, publicado in zip(("A2", "D3", "D4"), fila):
                with self.subTest(n=n, constante=nombre):
                    self.assertAlmostEqual(k[nombre], publicado, delta=6e-4)

    def test_nist_c4_for_n_10(self):
        self.assertAlmostEqual(ss.constantes_carta(10)["c4"], 0.9727, delta=5e-5)

    def test_closed_forms_for_n_3(self):
        k = ss.constantes_carta(3)
        self.assertAlmostEqual(k["d2"], 3 / math.sqrt(math.pi), places=10)
        d3 = math.sqrt(2 + 3 * math.sqrt(3) / math.pi - 9 / math.pi)
        self.assertAlmostEqual(k["d3"], d3, places=8)

    def test_large_n_against_nested_quadrature(self):
        # Reference: scipy nested adaptive quadrature of P(R <= w), written apart from the code,
        # checked by a Monte Carlo run of 2 million subgroups for n = 5.
        referencia = {10: (3.077505462, 0.797050674), 25: (3.930629220, 0.708440766),
                      50: (4.498147259, 0.652142588), 200: (5.492084895, 0.565992403)}
        for n, (d2, d3) in referencia.items():
            k = ss.constantes_carta(n)
            with self.subTest(n=n):
                self.assertAlmostEqual(k["d2"], d2, places=8)
                self.assertAlmostEqual(k["d3"], d3, places=8)


class TestCasosQA(ConArchivo):
    def test_rule_1_uses_the_limits_of_each_size(self):
        # 20 subgroups of 10 alternating 9 and 11, one of 10 alternating 11 and 13 (mean 12)
        # and one of 2 with 11 and 13 (mean 12). Grand mean 2144 / 212 = 10.11321.
        # Sbar method: sigma = 1.086982. UCL for n = 10: 10.11321 + 3 * 1.086982 / sqrt(10) = 11.14441,
        # so the subgroup of 10 is out. UCL for n = 2: 10.11321 + 3 * 1.086982 / sqrt(2) = 12.41905,
        # so the subgroup of 2 with the same mean is in.
        filas = [(f"D{i:02d}", y) for i in range(1, 21) for y in [9, 11] * 5]
        filas += [("X10", y) for y in [11, 13] * 5] + [("X2", 11), ("X2", 13)]
        res = self.correr("S", filas)
        self.assertAlmostEqual(res["sigma_dentro"], 1.086982, delta=2e-6)
        self.assertAlmostEqual(res["carta_Xbar"]["LC"], 10.113208, delta=2e-6)
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], [{"subgrupo": "X10", "media": 12.0}])

    def test_semicolon_and_decimal_comma_with_text_labels(self):
        # Means 10, 10.5 and 9.5, ranges 1: grand mean 10, Rbar 1, A2(2) = 1.880.
        texto = "Lote;Y\nL-01;9,5\nL-01;10,5\nL-02;10\nL-02;11\nL-03;9\nL-03;10\n"
        res = self.correr("R", texto=texto)
        self.assertEqual(res["subgrupos"], 3)
        self.assertAlmostEqual(res["carta_Xbar"]["LC"], 10.0, delta=1e-9)
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], 11.880, delta=1e-3)
        self.assertEqual(res["carta_R"]["LC"], 1.0)

    def test_text_in_number_column_is_skipped(self):
        texto = "Lote,Y\nA,9\nA,11\nA,n/a\nB,10\nB,12\nB,\n"
        res = self.correr("R", texto=texto)
        self.assertEqual(res["n_total"], 4)
        self.assertEqual(res["tamano_subgrupo"], 2)

    def test_lower_limit_of_r_above_zero_flags_a_tiny_range(self):
        # n = 7: D3 = 0.076. 20 subgroups with range 10 and one with range 0.1:
        # Rbar = 200.1 / 21 = 9.5286, LCL = 0.0757 * 9.5286 = 0.72, so the range 0.1 is out below.
        filas = [(i, y) for i in range(1, 21) for y in (0, 10, 5, 5, 5, 5, 5)]
        filas += [(21, y) for y in (5, 5.1, 5, 5, 5, 5, 5)]
        res = self.correr("R", filas)
        self.assertAlmostEqual(res["carta_R"]["LCI"], 0.0757 * 200.1 / 21, delta=2e-3)
        self.assertEqual(res["regla1_R_fuera_de_limites"], [{"subgrupo": 21, "rango": 0.1}])

    def test_rule_2_does_not_count_points_on_the_center(self):
        # Same behavior as carta-imr: a point on the center line breaks the run.
        # 8 above, one on the center, 8 above, then 8 below, one on the center, 8 below.
        # Means 11 (values 10, 12), 9.5 (values 9, 10) and 8 (values 7, 9).
        # Grand mean = (32 * 11 + 32 * 8 + 2 * 9.5) / 68 = 646 / 68 = 9.5, exact in binary.
        # If a point on the center joined either side, a run of 17 would appear.
        arriba, centro, abajo = (10, 12), (9, 10), (7, 9)
        bloques = [arriba] * 8 + [centro] + [arriba] * 8 + [abajo] * 8 + [centro] + [abajo] * 8
        filas = [(i, y) for i, valores in enumerate(bloques, start=1) for y in valores]
        res = self.correr("R", filas)
        self.assertEqual(res["carta_Xbar"]["LC"], 9.5)
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], "ninguno")


if __name__ == "__main__":
    unittest.main()
