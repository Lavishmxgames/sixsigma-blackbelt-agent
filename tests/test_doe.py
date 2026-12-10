"""Tests for the 2^k factorial DOE commands (doe-diseno and doe) of herramientas/sixsigma_stats.py.

Expected values come from published worked examples or are computed by hand in the comments:
* Montgomery, Design and Analysis of Experiments, 8th ed., Example 6.1 (plasma etch 2^3, 2 replicates)
* NIST/SEMATECH e-Handbook, sec. 5.5.9, defective springs 2^3 (Box and Bisgaard 1987)
  https://www.itl.nist.gov/div898/handbook/pri/section5/pri59.htm
* NIST/SEMATECH e-Handbook, sec. 5.4.7.1, ceramic strength 2^5
  https://www.itl.nist.gov/div898/handbook/pri/section4/pri471.htm
"""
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

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


def etch() -> pd.DataFrame:
    # Montgomery Table 6.4: etch rate (A/min), A gap, B C2F6 flow, C power, two replicates.
    celdas = {"(1)": (550, 604), "a": (669, 650), "b": (633, 601), "ab": (642, 635),
              "c": (1037, 1052), "ac": (749, 868), "bc": (1075, 1063), "abc": (729, 860)}
    filas = []
    for nombre, ys in celdas.items():
        for y in ys:
            filas.append({"A": 1 if "a" in nombre else -1, "B": 1 if "b" in nombre else -1,
                          "C": 1 if "c" in nombre else -1, "Etch": y})
    return pd.DataFrame(filas)


def resortes() -> pd.DataFrame:
    # NIST 5.5.9: percent acceptable springs in standard order.
    return pd.DataFrame({"Y": [67, 79, 61, 75, 59, 90, 52, 87],
                         "X1": [-1, 1, -1, 1, -1, 1, -1, 1],
                         "X2": [-1, -1, 1, 1, -1, -1, 1, 1],
                         "X3": [-1, -1, -1, -1, 1, 1, 1, 1]})


def ceramica() -> pd.DataFrame:
    # NIST 5.4.7.1: ceramic strength, factors in standard order (X1 alternates fastest).
    y = [680.45, 722.48, 702.14, 666.93, 703.67, 642.14, 692.98, 669.26,
         491.58, 475.52, 478.76, 568.23, 444.72, 410.37, 428.51, 491.47,
         607.34, 620.80, 610.55, 638.04, 585.19, 586.17, 601.67, 608.31,
         442.90, 434.41, 417.66, 510.84, 392.11, 343.22, 385.52, 446.73]
    df = pd.DataFrame({f"X{j + 1}": [1 if (i >> j) & 1 else -1 for i in range(32)] for j in range(5)})
    df["Y"] = y
    return df


def efectos(res: dict) -> dict:
    return {f["termino"]: f for f in res["efectos"]}


class ConCsv(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, df: pd.DataFrame, nombre="doe.csv") -> str:
        ruta = Path(self.dir.name) / nombre
        df.to_csv(ruta, index=False)
        return str(ruta)

    def doe(self, df, factores, y="Y", orden=None, graficas=None):
        a = Namespace(archivo=self.csv(df), y=y, factores=factores, orden=orden, graficas=graficas)
        with contextlib.redirect_stderr(io.StringIO()):
            return ss.cmd_doe(a)

    def falla(self, df, factores, y="Y", texto="", orden=None):
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()):
            ss.cmd_doe(Namespace(archivo=self.csv(df), y=y, factores=factores, orden=orden, graficas=None))
        self.assertIn(texto, str(cm.exception))


class TestMontgomeryEtch(ConCsv):
    """Replicated 2^3: effects, sums of squares and ANOVA of Montgomery Example 6.1."""

    def setUp(self):
        super().setUp()
        self.res = self.doe(etch(), ["A", "B", "C"], y="Etch")
        self.e = efectos(self.res)

    def test_effects_from_treatment_totals(self):
        # Totals: (1)=1154, a=1319, b=1234, ab=1277, c=2089, ac=1617, bc=2138, abc=1589; n = 2.
        # A = (1319 + 1277 + 1617 + 1589 - 1154 - 1234 - 2089 - 2138) / 8 = -813 / 8
        self.assertAlmostEqual(self.e["A"]["efecto"], -101.625)
        self.assertAlmostEqual(self.e["B"]["efecto"], 7.375)
        self.assertAlmostEqual(self.e["C"]["efecto"], 306.125)  # 2449 / 8
        self.assertAlmostEqual(self.e["A*B"]["efecto"], -24.875)
        self.assertAlmostEqual(self.e["A*C"]["efecto"], -153.625)
        self.assertAlmostEqual(self.e["B*C"]["efecto"], -2.125)
        self.assertAlmostEqual(self.e["A*B*C"]["efecto"], 5.625)
        self.assertAlmostEqual(self.e["A"]["coef"], -50.8125)  # coefficient = effect / 2

    def test_anova_matches_textbook(self):
        # Montgomery Table 6.6: SS_A = 813^2 / 16, SS_C = 2449^2 / 16, SS_E = 18020.50 with 8 df.
        self.assertAlmostEqual(self.e["A"]["SS"], 813 ** 2 / 16)
        self.assertAlmostEqual(self.e["C"]["SS"], 2449 ** 2 / 16)
        self.assertAlmostEqual(self.e["A*C"]["SS"], 94402.5625)
        # SS_E by hand: sum over cells of (y1 - y2)^2 / 2 = 1458 + 180.5 + 512 + 24.5 + 112.5 + 7080.5 + 72 + 8580.5
        self.assertAlmostEqual(self.res["anova"]["error"]["SS"], 18020.5)
        self.assertEqual(self.res["anova"]["error"]["gl"], 8)
        self.assertAlmostEqual(self.res["anova"]["total"]["SS"], 531420.9375)
        self.assertAlmostEqual(self.e["A"]["F"], 41310.5625 / 2252.5625, places=3)  # 18.34
        self.assertEqual(self.res["terminos_significativos"], ["A", "C", "A*C"])
        self.assertAlmostEqual(self.res["R2"], 1 - 18020.5 / 531420.9375, places=4)

    def test_cross_check_with_statsmodels_formula_anova(self):
        import statsmodels.formula.api as smf
        from statsmodels.stats.anova import anova_lm
        tabla = anova_lm(smf.ols("Etch ~ A * B * C", data=etch()).fit())
        for termino, fila in (("A", "A"), ("A*C", "A:C"), ("A*B*C", "A:B:C")):
            self.assertAlmostEqual(self.e[termino]["SS"], tabla.loc[fila, "sum_sq"], places=3)
            self.assertAlmostEqual(self.e[termino]["p"], tabla.loc[fila, "PR(>F)"], delta=6e-5)


class TestNistCeramica(ConCsv):
    def test_third_order_model_matches_nist_anova(self):
        # NIST 5.4.7.1 fits terms up to 3rd order and pools the 4th and 5th order terms as error (6 df).
        res = self.doe(ceramica(), ["X1", "X2", "X3", "X4", "X5"], orden=3)
        e = efectos(res)
        self.assertEqual(res["anova"]["error"]["gl"], 6)
        esperado = {"X1": (894.33, 2.8175, 0.1442), "X2": (3497.20, 11.0175, 0.0160),
                    "X1*X2": (4872.57, 15.3505, 0.0078), "X4": (315132.65, 992.7901, None),
                    "X1*X2*X4": (5895.62, 18.5735, 0.0050), "X3*X4": (3158.34, 9.9500, 0.0197),
                    "X1*X3*X4": (2.12, 0.0067, 0.9376), "X4*X5": (1328.83, 4.1863, 0.0867)}
        for termino, (ss_nist, f_nist, p_nist) in esperado.items():
            self.assertAlmostEqual(e[termino]["SS"], ss_nist, delta=0.01)
            self.assertAlmostEqual(e[termino]["F"], f_nist, delta=0.001)
            if p_nist is not None:
                self.assertAlmostEqual(e[termino]["p"], p_nist, delta=0.0001)
        self.assertAlmostEqual(res["R2"], 0.995127, places=4)
        self.assertAlmostEqual(res["R2_ajustado"], 0.974821, places=4)
        self.assertAlmostEqual(res["S"], 17.81632, places=3)


class TestNistResortesLenth(ConCsv):
    """Unreplicated 2^3: no error df, so significance comes from Lenth's PSE."""

    def setUp(self):
        super().setUp()
        self.res = self.doe(resortes(), ["X1", "X2", "X3"])
        self.e = efectos(self.res)

    def test_effects_by_hand(self):
        # X1 = (79 + 75 + 90 + 87 - 67 - 61 - 59 - 52) / 4 = 23
        # X1*X3 = (67 - 79 + 61 - 75 - 59 + 90 - 52 + 87) / 4 = 10
        esperado = {"X1": 23, "X2": -5, "X3": 1.5, "X1*X2": 1.5, "X1*X3": 10, "X2*X3": 0, "X1*X2*X3": 0.5}
        for termino, valor in esperado.items():
            self.assertAlmostEqual(self.e[termino]["efecto"], valor)

    def test_lenth_pse_and_margin(self):
        # |c| = 23, 5, 1.5, 1.5, 10, 0, 0.5 -> s0 = 1.5 * 1.5 = 2.25; drop |c| >= 5.625 (23 and 10);
        # median of 5, 1.5, 1.5, 0, 0.5 is 1.5 -> PSE = 2.25; d = 7 / 3; ME = t(0.975, 7/3) * PSE.
        from scipy import stats
        self.assertNotIn("anova", self.res)
        self.assertAlmostEqual(self.res["lenth"]["PSE"], 2.25)
        self.assertAlmostEqual(self.res["lenth"]["ME"], stats.t.ppf(0.975, 7 / 3) * 2.25, places=3)
        sme = stats.t.ppf((1 + 0.95 ** (1 / 7)) / 2, 7 / 3) * 2.25
        self.assertAlmostEqual(self.res["lenth"]["SME"], sme, places=3)
        # NIST ranks X1 and X1*X3 first; Lenth keeps those two (|X2| = 5 < ME of about 8.47).
        self.assertEqual(self.res["terminos_significativos"], ["X1", "X1*X3"])

    def test_reduced_model_gives_error_df(self):
        res = self.doe(resortes(), ["X1", "X2", "X3"], orden=2)
        # Only the ABC term (SS = 8 * 0.25^2 = 0.5) is pooled as error with 1 df.
        self.assertEqual(res["anova"]["error"]["gl"], 1)
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 0.5)

    def test_charts_are_saved(self):
        carpeta = Path(self.dir.name) / "graficas"
        res = self.doe(resortes(), ["X1", "X2", "X3"], graficas=str(carpeta))
        for ruta in res["graficas"].values():
            self.assertTrue(Path(ruta).stat().st_size > 1000, ruta)
        self.assertEqual(len(list(carpeta.glob("*.png"))), 4)


class TestPuntosCentrales(ConCsv):
    def test_curvature_and_pure_error_by_hand(self):
        centros = pd.DataFrame({"Y": [70, 72, 71, 73], "X1": 0, "X2": 0, "X3": 0})
        res = self.doe(pd.concat([resortes(), centros]), ["X1", "X2", "X3"])
        # ybar_F = 570 / 8 = 71.25, ybar_C = 71.5; SS_curv = 8 * 4 * 0.25^2 / 12 = 1/6
        # Error: only the center points, SS = 2.25 + 0.25 + 0.25 + 2.25 = 5 with 3 df.
        self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], 1 / 6, places=4)
        self.assertEqual(res["anova"]["error"]["gl"], 3)
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 5)
        self.assertAlmostEqual(res["anova"]["curvatura"]["F"], (1 / 6) / (5 / 3), places=4)
        e = efectos(res)
        self.assertAlmostEqual(e["X1"]["efecto"], 23)  # center points do not change the effects
        self.assertAlmostEqual(e["X1"]["F"], 1058 / (5 / 3), places=2)
        self.assertNotIn("falta_de_ajuste", res["anova"])  # full model: no df left for lack of fit

    def test_lack_of_fit_with_reduced_model(self):
        res = self.doe(etch(), ["A", "B", "C"], y="Etch", orden=2)
        # Pure error = the 8 replicate pairs (18020.5, 8 df); lack of fit = SS_ABC = 126.5625 with 1 df.
        self.assertAlmostEqual(res["anova"]["error_puro"]["SS"], 18020.5)
        self.assertEqual(res["anova"]["falta_de_ajuste"]["gl"], 1)
        self.assertAlmostEqual(res["anova"]["falta_de_ajuste"]["SS"], 126.5625)


class TestCodificacion(ConCsv):
    def test_uncoded_levels_are_coded(self):
        df = resortes()
        df["X1"] = df["X1"].map({-1: 1450, 1: 1600})  # oven temperature in F, as in NIST
        df["X2"] = df["X2"].map({-1: 0.5, 1: 0.7})
        res = self.doe(df, ["X1", "X2", "X3"])
        self.assertAlmostEqual(efectos(res)["X1"]["efecto"], 23)
        self.assertEqual(res["codificacion"]["X1"], {"-1": 1450.0, "+1": 1600.0})
        self.assertNotIn("X3", res["codificacion"])

    def test_uncoded_center_point_is_the_midpoint(self):
        df = pd.concat([resortes(), pd.DataFrame({"Y": [70, 72], "X1": 0, "X2": 0, "X3": 0})])
        df["X1"] = df["X1"].map({-1: 100, 0: 150, 1: 200})
        res = self.doe(df, ["X1", "X2", "X3"])
        self.assertEqual(res["diseno"]["puntos_centrales"], 2)

    def test_three_levels_that_are_not_low_mid_high_fail(self):
        df = resortes()
        df["X1"] = df["X1"].astype(float)
        df.loc[0, "X1"] = 0.5
        self.falla(df, ["X1", "X2", "X3"], texto="no son bajo, alto")

    def test_text_levels_fail(self):
        df = resortes()
        df["X1"] = df["X1"].map({-1: "frio", 1: "caliente"})
        self.falla(df, ["X1", "X2", "X3"], texto="no numéricas")

    def test_mixed_center_and_factorial_fails(self):
        df = pd.concat([resortes(), pd.DataFrame({"Y": [70], "X1": [0], "X2": [1], "X3": [0]})])
        self.falla(df, ["X1", "X2", "X3"], texto="unos factores en 0")


class TestCasosLimite(ConCsv):
    def test_missing_response_makes_it_unbalanced(self):
        df = etch()
        df["Etch"] = df["Etch"].astype(float)
        df.loc[0, "Etch"] = None
        self.falla(df, ["A", "B", "C"], y="Etch", texto="no está balanceado")

    def test_missing_combination(self):
        self.falla(resortes().iloc[:7], ["X1", "X2", "X3"], texto="faltan combinaciones")

    def test_too_many_and_too_few_factors(self):
        self.falla(resortes(), ["X1"], texto="al menos 2 factores")
        with self.assertRaises(SystemExit) as cm:
            ss.cmd_doe_diseno(Namespace(factores=[f"F{i}" for i in range(8)], salida="x.csv",
                                        replicas=1, centros=0, semilla=1, y="Y"))
        self.assertIn("diseño fraccionado", str(cm.exception))

    def test_constant_response(self):
        df = resortes()
        df["Y"] = 5.0
        self.falla(df, ["X1", "X2", "X3"], texto="no varía")

    def test_bad_order(self):
        self.falla(resortes(), ["X1", "X2", "X3"], texto="--orden", orden=4)


class TestDiseno(ConCsv):
    def generar(self, nombre="plan.csv", **kw):
        args = dict(factores=["Temp", "Presion", "Tiempo"], replicas=2, centros=3, semilla=7, y="Y")
        args.update(kw)
        ruta = Path(self.dir.name) / nombre
        return ss.cmd_doe_diseno(Namespace(salida=str(ruta), **args)), ruta

    def test_run_sheet(self):
        res, ruta = self.generar()
        df = pd.read_csv(ruta)
        self.assertEqual(res["corridas"], 2 * 8 + 3)
        self.assertEqual(len(df), 19)
        self.assertEqual(sorted(df["OrdenCorrida"]), list(range(1, 20)))
        self.assertEqual(list(df["OrdenCorrida"]), sorted(df["OrdenCorrida"]))  # sheet sorted by run order
        self.assertEqual(int((df[["Temp", "Presion", "Tiempo"]] == 0).all(axis=1).sum()), 3)
        conteo = df[(df["Temp"] != 0)].groupby(["Temp", "Presion", "Tiempo"]).size()
        self.assertEqual(len(conteo), 8)
        self.assertTrue((conteo == 2).all())
        self.assertTrue(df["Y"].isna().all())

    def test_seed_is_reproducible(self):
        _, r1 = self.generar("a.csv")
        _, r2 = self.generar("b.csv")
        self.assertTrue(pd.read_csv(r1).equals(pd.read_csv(r2)))

    def test_does_not_overwrite(self):
        _, ruta = self.generar()
        with self.assertRaises(SystemExit) as cm:
            self.generar()
        self.assertIn("ya existe", str(cm.exception))

    def test_generated_sheet_can_be_analyzed(self):
        _, ruta = self.generar(centros=0)
        df = pd.read_csv(ruta)
        df["Y"] = 10 + 3 * df["Temp"] - 2 * df["Temp"] * df["Presion"] + df["OrdenEstandar"] % 2 * 0.1
        res = self.doe(df, ["Temp", "Presion", "Tiempo"])
        e = efectos(res)
        # Temp alternates fastest, so Temp = -1 rows have odd standard order and get the extra 0.1.
        self.assertAlmostEqual(e["Temp"]["efecto"], 6 - 0.1, places=6)
        self.assertAlmostEqual(e["Temp*Presion"]["efecto"], -4, places=6)


class TestRevisionQA(ConCsv):
    """Fixes from the QA report of PR #54."""

    def test_large_mean_and_small_spread_is_analyzed(self):
        # Lengths around 1000.07 mm: Y = 1000.0785 + 0.0115 A + 0.003 B + 0.001 (replicate 2 only).
        # Effect A = 2 * 0.0115 = 0.023 and B = 0.006, exact by orthogonality; the replicate offset
        # is balanced over the cells, so it only adds error. Range 1000.065 to 1000.092.
        df = etch()
        df["L"] = 1000.0785 + 0.0115 * df["A"] + 0.003 * df["B"] + [0.0, 0.001] * 8
        res = self.doe(df, ["A", "B", "C"], y="L")
        e = efectos(res)
        self.assertAlmostEqual(e["A"]["efecto"], 0.023, places=7)
        self.assertAlmostEqual(e["B"]["efecto"], 0.006, places=7)
        self.assertEqual(res["terminos_significativos"], ["A", "B"])

    def test_constant_large_response_still_fails(self):
        df = etch()
        df["L"] = 1000.07
        self.falla(df, ["A", "B", "C"], y="L", texto="no varía")

    def test_tiny_p_value_is_not_printed_as_zero(self):
        # Y = 100 + 50 A with +-0.5 replicate noise: F is about 1e5 with 8 df, p is about 1e-17.
        df = etch()
        df["Y"] = 100 + 50 * df["A"] + [-0.5, 0.5] * 8
        res = self.doe(df, ["A", "B", "C"])
        p = efectos(res)["A"]["p"]
        self.assertTrue(0 < p < 1e-6, p)

    def test_effects_on_a_tiny_scale_are_not_zero(self):
        df = etch()
        df["Etch"] = df["Etch"] * 1e-9
        e = efectos(self.doe(df, ["A", "B", "C"], y="Etch"))
        self.assertAlmostEqual(e["A"]["efecto"] / -101.625e-9, 1, places=3)  # same effect as Montgomery, scaled
        self.assertAlmostEqual(e["B"]["efecto"] / 7.375e-9, 1, places=3)

    def test_inf_in_response_is_treated_as_blank(self):
        df = etch()
        df["Etch"] = df["Etch"].astype(float)
        df.loc[3, "Etch"] = float("inf")
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()) as err:
            ss.cmd_doe(Namespace(archivo=self.csv(df), y="Etch", factores=["A", "B", "C"], orden=None, graficas=None))
        self.assertIn("no está balanceado", str(cm.exception))  # one run lost, as with a blank
        self.assertNotIn("no varía", str(cm.exception))
        self.assertIn("infinita", err.getvalue())

    def test_unbalanced_message_points_at_the_extra_run(self):
        df = pd.concat([etch(), etch().iloc[[14]]], ignore_index=True)  # abc gets a third run
        with self.assertRaises(SystemExit) as cm:
            ss.cmd_doe(Namespace(archivo=self.csv(df), y="Etch", factores=["A", "B", "C"], orden=None, graficas=None))
        msg = str(cm.exception)
        self.assertIn("{'A': 1, 'B': 1, 'C': 1} tiene 3", msg)
        self.assertIn("la mayoría de las combinaciones tiene 2", msg)
        self.assertNotIn("'A': -1", msg)  # the seven normal combinations are not listed

    def test_reserved_and_repeated_names(self):
        df = resortes()
        self.falla(df.rename(columns={"X1": "Constante"}), ["Constante", "X2", "X3"], texto="Constante")
        self.falla(df, ["X1", "X2", "X3"], y="X1", texto="no puede ser también un factor")
        self.falla(df, ["X1", "X1", "X3"], texto="repetidos")
        with self.assertRaises(SystemExit) as cm:
            ss.cmd_doe_diseno(Namespace(factores=["Constante", "B"], salida=str(Path(self.dir.name) / "x.csv"),
                                        replicas=1, centros=0, semilla=1, y="Y"))
        self.assertIn("Constante", str(cm.exception))

    def test_two_identical_center_points_message(self):
        # 2^2 with effects A = 10, B = 4, AB = 1 and two identical centers: no error df to test curvature.
        filas = [(-1, -1, 10.0), (1, -1, 20.0), (-1, 1, 14.0), (1, 1, 25.0), (0, 0, 17.0), (0, 0, 17.0)]
        df = pd.DataFrame(filas, columns=["A", "B", "Y"])
        res = self.doe(df, ["A", "B"])
        self.assertIn("2 puntos centrales", res["curvatura"])
        self.assertNotIn("un solo", res["curvatura"])

    def test_real_levels_in_charts_run(self):
        df = resortes()
        df["X1"] = df["X1"].map({-1: 150, 1: 200})
        res = self.doe(df, ["X1", "X2", "X3"], graficas=str(Path(self.dir.name) / "g"))
        self.assertEqual(res["codificacion"]["X1"], {"-1": 150.0, "+1": 200.0})
        self.assertEqual(len(res["graficas"]), 4)


class TestDisenoRevisionQA(ConCsv):
    def generar(self, nombre, **kw):
        args = dict(factores=["Temp", "Presion"], replicas=2, centros=1, semilla=None, y="Y")
        args.update(kw)
        ruta = Path(self.dir.name) / nombre
        return ss.cmd_doe_diseno(Namespace(salida=str(ruta), **args)), ruta

    def test_seed_is_reported_and_reproduces_the_order(self):
        res, ruta = self.generar("a.csv")
        self.assertIsInstance(res["semilla"], int)
        res2, ruta2 = self.generar("b.csv", semilla=res["semilla"])
        self.assertTrue(pd.read_csv(ruta).equals(pd.read_csv(ruta2)))

    def test_xlsx_is_a_real_excel_file_that_doe_reads(self):
        res, ruta = self.generar("plan.xlsx", centros=0)
        self.assertEqual(ruta.read_bytes()[:2], b"PK")  # xlsx is a zip file, not CSV text
        df = pd.read_excel(ruta)
        df["Y"] = 10 + 3 * df["Temp"] + 2 * df["Presion"] + df["OrdenEstandar"] % 2 * 0.01
        df.to_excel(ruta, index=False)
        out = ss.cmd_doe(Namespace(archivo=str(ruta), y="Y", factores=["Temp", "Presion"], orden=None, graficas=None))
        self.assertAlmostEqual(efectos(out)["Presion"]["efecto"], 4, places=6)

    def test_other_extensions_are_refused(self):
        with self.assertRaises(SystemExit) as cm:
            self.generar("plan.txt")
        self.assertIn(".csv o .xlsx", str(cm.exception))


class TestCliDoe(unittest.TestCase):
    def test_json_output(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "r.csv"
            resortes().to_csv(ruta, index=False)
            out = subprocess.run([sys.executable, str(SCRIPT), "doe", str(ruta), "--y", "Y",
                                  "--factores", "X1", "X2", "X3", "--json"],
                                 capture_output=True, encoding="utf-8", check=True).stdout
        res = json.loads(out)
        self.assertEqual(res["lenth"]["PSE"], 2.25)
        self.assertTrue(math.isclose(res["efectos"][0]["efecto"], 23))


if __name__ == "__main__":
    unittest.main()
