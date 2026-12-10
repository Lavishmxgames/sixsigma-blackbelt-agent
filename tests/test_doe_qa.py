"""Independent QA checks for the 2^k factorial DOE commands (issue #18, PR #54).

Every expected value comes from a source that does not use herramientas/sixsigma_stats.py:
* NIST/SEMATECH e-Handbook sec. 5.4.7.1: the complete published ANOVA table of the ceramic 2^5
  (25 terms, third order model), https://www.itl.nist.gov/div898/handbook/pri/section4/pri471.htm
* Montgomery, Design and Analysis of Experiments, Example 6.1 / Table 6.4 (plasma etch), data as in
  the MontgomeryDAE R package (Hassler), file data/Table6.4.R, rows in the layout of that file
* Lenth, unrepx package vignette "Analysis of unreplicated experiments" (CRAN): effects of the
  pilot plant example (Box, Hunter and Hunter, 2nd ed., p. 177) and Lenth_PSE = 2.25
* Contrast formulas of Montgomery sec. 6.2 to 6.4 and statsmodels, written here from scratch
  on seeded random data
"""
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_doe import SCRIPT, ConCsv, ceramica, efectos, resortes  # noqa: E402
import sixsigma_stats as ss  # noqa: E402

# NIST 5.4.7.1, ANOVA of the model up to third order: term -> (sum of squares, F ratio, Prob > F).
# Prob > F is None where NIST prints "<.0001".
NIST_CERAMICA = {
    "X1": (894.33, 2.8175, 0.1442), "X2": (3497.20, 11.0175, 0.0160), "X1*X2": (4872.57, 15.3505, 0.0078),
    "X3": (12663.96, 39.8964, 0.0007), "X1*X3": (1838.76, 5.7928, 0.0528), "X2*X3": (307.46, 0.9686, 0.3630),
    "X1*X2*X3": (357.05, 1.1248, 0.3297), "X4": (315132.65, 992.7901, None), "X1*X4": (1637.21, 5.1578, 0.0636),
    "X2*X4": (1972.71, 6.2148, 0.0470), "X1*X2*X4": (5895.62, 18.5735, 0.0050), "X3*X4": (3158.34, 9.9500, 0.0197),
    "X1*X3*X4": (2.12, 0.0067, 0.9376), "X2*X3*X4": (44.49, 0.1401, 0.7210), "X5": (33653.91, 106.0229, None),
    "X1*X5": (465.05, 1.4651, 0.2716), "X2*X5": (199.15, 0.6274, 0.4585), "X1*X2*X5": (144.71, 0.4559, 0.5247),
    "X3*X5": (29.36, 0.0925, 0.7713), "X1*X3*X5": (30.36, 0.0957, 0.7676), "X2*X3*X5": (25.58, 0.0806, 0.7860),
    "X4*X5": (1328.83, 4.1863, 0.0867), "X1*X4*X5": (544.58, 1.7156, 0.2382), "X2*X4*X5": (167.31, 0.5271, 0.4952),
    "X3*X4*X5": (32.46, 0.1023, 0.7600),
}


def montgomery_table_6_4() -> pd.DataFrame:
    # MontgomeryDAE, data/Table6.4.R: runs are listed by Power block, not in standard order.
    return pd.DataFrame({
        "Gap": [-1, -1, 1, 1, -1, -1, 1, 1, -1, -1, 1, 1, -1, -1, 1, 1],
        "Flow": [-1, -1, -1, -1, 1, 1, 1, 1, -1, -1, -1, -1, 1, 1, 1, 1],
        "Power": [-1] * 8 + [1] * 8,
        "EtchRate": [550, 604, 669, 650, 633, 601, 642, 635, 1037, 1052, 749, 868, 1075, 1063, 729, 860]})


def contraste(df: pd.DataFrame, factores: list[str], y: str) -> dict:
    """Effect and SS of every term from the sign contrast, with no model fitting."""
    fact = df[(df[factores] != 0).all(axis=1)]
    n = len(fact)
    out = {}
    for orden in range(1, len(factores) + 1):
        for comb in itertools.combinations(factores, orden):
            signo = np.prod([fact[f].to_numpy() for f in comb], axis=0)
            c = float((signo * fact[y].to_numpy()).sum())
            out["*".join(comb)] = (c / (n / 2), c ** 2 / n)
    return out


class TestNistCeramicaCompleta(ConCsv):
    def test_the_whole_published_table_is_reproduced(self):
        res = self.doe(ceramica(), ["X1", "X2", "X3", "X4", "X5"], orden=3)
        e = efectos(res)
        self.assertEqual(len(e), 25)
        for termino, (ss_nist, f_nist, p_nist) in NIST_CERAMICA.items():
            self.assertAlmostEqual(e[termino]["SS"], ss_nist, delta=0.01, msg=termino)
            self.assertAlmostEqual(e[termino]["F"], f_nist, delta=0.0006 * max(1, f_nist), msg=termino)
            if p_nist is None:
                self.assertLess(e[termino]["p"], 0.0001, termino)
            else:
                self.assertAlmostEqual(e[termino]["p"], p_nist, delta=0.00006, msg=termino)

    def test_real_levels_of_the_ceramic_experiment_give_the_same_table(self):
        # Table speed .025 and .125 m/s, down feed .05 and .125 mm; direction and batch as 1 and 2.
        df = ceramica()
        df["X1"] = df["X1"].map({-1: 0.025, 1: 0.125})
        df["X2"] = df["X2"].map({-1: 0.05, 1: 0.125})
        df["X4"] = df["X4"].map({-1: 1, 1: 2})
        df["X5"] = df["X5"].map({-1: 1, 1: 2})
        res = self.doe(df, ["X1", "X2", "X3", "X4", "X5"], orden=3)
        self.assertEqual(set(res["codificacion"]), {"X1", "X2", "X4", "X5"})
        e = efectos(res)
        for termino, (ss_nist, f_nist, _) in NIST_CERAMICA.items():
            self.assertAlmostEqual(e[termino]["SS"], ss_nist, delta=0.01, msg=termino)


class TestMontgomeryTable64(ConCsv):
    """Data in the layout of the MontgomeryDAE file, which is not the standard order."""

    def test_effects_match_the_textbook_and_the_contrast_formula(self):
        df = montgomery_table_6_4()
        res = self.doe(df, ["Gap", "Flow", "Power"], y="EtchRate")
        e = efectos(res)
        # Montgomery Example 6.1 effects: A = -101.625, C = 306.125, AC = -153.625
        self.assertAlmostEqual(e["Gap"]["efecto"], -101.625)
        self.assertAlmostEqual(e["Power"]["efecto"], 306.125)
        self.assertAlmostEqual(e["Gap*Power"]["efecto"], -153.625)
        for termino, (efecto, ss_term) in contraste(df, ["Gap", "Flow", "Power"], "EtchRate").items():
            self.assertAlmostEqual(e[termino]["efecto"], efecto, places=3, msg=termino)
            self.assertAlmostEqual(e[termino]["SS"], ss_term, places=3, msg=termino)
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 18020.5)

    def test_row_order_does_not_matter(self):
        df = montgomery_table_6_4().sample(frac=1, random_state=3).reset_index(drop=True)
        res = self.doe(df, ["Gap", "Flow", "Power"], y="EtchRate")
        self.assertAlmostEqual(efectos(res)["Gap*Power"]["efecto"], -153.625)
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 18020.5)


class TestAleatorioContraFormulas(ConCsv):
    """Seeded random responses: effects, curvature, pure error and lack of fit from scratch."""

    def datos(self, k, replicas, centros, semilla):
        rng = np.random.default_rng(semilla)
        fac = [f"F{i}" for i in range(k)]
        base = pd.DataFrame([[1 if (i >> j) & 1 else -1 for j in range(k)] for i in range(2 ** k)], columns=fac)
        centro = pd.DataFrame([[0] * k] * centros, columns=fac)
        d = pd.concat([base] * replicas + [centro], ignore_index=True)
        es_centro = (d[fac] == 0).all(axis=1)
        d["Y"] = 10 + 3 * d[fac[0]] - 2 * d[fac[0]] * d[fac[1]] + 1.5 * es_centro + rng.normal(0, 1, len(d))
        return d, fac

    def test_effects_and_curvature_with_replicates_and_center_points(self):
        import statsmodels.formula.api as smf
        from statsmodels.stats.anova import anova_lm
        for k, replicas, centros, semilla in ((3, 2, 4, 5), (4, 2, 3, 6), (2, 3, 5, 7)):
            d, fac = self.datos(k, replicas, centros, semilla)
            res = self.doe(d, fac)
            e = efectos(res)
            for termino, (efecto, ss_term) in contraste(d, fac, "Y").items():
                self.assertAlmostEqual(e[termino]["efecto"], efecto, places=3, msg=(k, termino))
                self.assertAlmostEqual(e[termino]["SS"], ss_term, places=3, msg=(k, termino))
            fact = d[(d[fac] != 0).all(axis=1)]
            c = d[(d[fac] == 0).all(axis=1)]
            nf, nc = len(fact), len(c)
            ss_curv = nf * nc * (fact["Y"].mean() - c["Y"].mean()) ** 2 / (nf + nc)
            self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], ss_curv, places=3)
            d2 = d.assign(centro=(d[fac] == 0).all(axis=1).astype(int))
            tabla = anova_lm(smf.ols("Y ~ " + "*".join(fac) + " + centro", data=d2).fit())
            self.assertAlmostEqual(res["anova"]["curvatura"]["p"], tabla.loc["centro", "PR(>F)"], delta=6e-5)
            self.assertAlmostEqual(res["anova"]["error"]["SS"], tabla.loc["Residual", "sum_sq"], places=3)

    def test_pure_error_and_lack_of_fit_of_reduced_models(self):
        import statsmodels.formula.api as smf
        d, fac = self.datos(3, 3, 3, 8)
        d2 = d.assign(centro=(d[fac] == 0).all(axis=1).astype(int))
        puro = d2.groupby(fac)["Y"]
        ss_pe = sum(((g - g.mean()) ** 2).sum() for _, g in puro)
        gl_pe = sum(len(g) - 1 for _, g in puro)
        for orden in (1, 2):
            terminos = [":".join(c) for o in range(1, orden + 1) for c in itertools.combinations(fac, o)]
            m = smf.ols("Y ~ " + " + ".join(terminos) + " + centro", data=d2).fit()
            ss_lof, gl_lof = m.ssr - ss_pe, m.df_resid - gl_pe
            p_lof = stats.f.sf((ss_lof / gl_lof) / (ss_pe / gl_pe), gl_lof, gl_pe)
            a = self.doe(d, fac, orden=orden)["anova"]
            self.assertAlmostEqual(a["error_puro"]["SS"], ss_pe, places=3)
            self.assertEqual(a["error_puro"]["gl"], gl_pe)
            self.assertEqual(a["falta_de_ajuste"]["gl"], gl_lof)
            self.assertAlmostEqual(a["falta_de_ajuste"]["SS"], ss_lof, places=3)
            self.assertAlmostEqual(a["falta_de_ajuste"]["p"], p_lof, delta=6e-5)


class TestLenthPublicado(ConCsv):
    def test_pilot_plant_effects_and_pse_from_the_unrepx_vignette(self):
        # Box, Hunter and Hunter pilot plant, responses in standard order (T alternates fastest).
        y = [60, 72, 54, 68, 52, 83, 45, 80]
        df = pd.DataFrame({"T": [-1, 1] * 4, "C": [-1, -1, 1, 1] * 2, "K": [-1] * 4 + [1] * 4, "Y": y})
        res = self.doe(df, ["T", "C", "K"])
        e = efectos(res)
        # Published by Lenth: T 23.0, C -5.0, TC 1.5, K 1.5, TK 10.0, CK 0.0, TCK 0.5 and Lenth_PSE 2.25
        for termino, valor in {"T": 23, "C": -5, "T*C": 1.5, "K": 1.5, "T*K": 10, "C*K": 0, "T*C*K": 0.5}.items():
            self.assertAlmostEqual(e[termino]["efecto"], valor, msg=termino)
        self.assertEqual(res["lenth"]["PSE"], 2.25)

    def test_margins_use_lenth_1989_degrees_of_freedom_and_quantiles(self):
        # 2^4 unreplicated: m = 15 effects, d = m / 3 = 5, ME = t(0.975, 5) PSE, SME = t(gamma, 5) PSE
        d, fac = TestAleatorioContraFormulas.datos(self, 4, 1, 0, 11)
        res = self.doe(d, fac)
        c = np.abs([v[0] for v in contraste(d, fac, "Y").values()])
        s0 = 1.5 * np.median(c)
        pse = 1.5 * np.median(c[c < 2.5 * s0])
        gamma = (1 + 0.95 ** (1 / 15)) / 2
        self.assertAlmostEqual(res["lenth"]["PSE"], pse, places=4)
        self.assertEqual(res["lenth"]["gl"], 5.0)
        self.assertAlmostEqual(res["lenth"]["ME"], stats.t.ppf(0.975, 5) * pse, places=3)
        self.assertAlmostEqual(res["lenth"]["SME"], stats.t.ppf(gamma, 5) * pse, places=3)
        # Multipliers 2.57 and 5.22 for m = 15 as in Lenth's table.
        self.assertAlmostEqual(res["lenth"]["ME"] / res["lenth"]["PSE"], 2.57, places=2)
        self.assertAlmostEqual(res["lenth"]["SME"] / res["lenth"]["PSE"], 5.22, places=2)

    def test_reduced_model_by_hand(self):
        # Springs with --orden 1: the 2 factor and 3 factor terms (1.5, 10, 0, 0.5) become error.
        # SS = N_f (effect / 2)^2 = 2 effect^2: 4.5 + 200 + 0 + 0.5 = 205 with 4 df, MS_E = 51.25.
        res = self.doe(resortes(), ["X1", "X2", "X3"], orden=1)
        self.assertEqual(res["anova"]["error"]["gl"], 4)
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 205)
        self.assertAlmostEqual(efectos(res)["X1"]["F"], 2 * 23 ** 2 / 51.25, places=3)


class TestEntradaDesordenada(ConCsv):
    def test_zero_one_coding_gives_the_same_effects(self):
        df = resortes()
        df[["X1", "X2", "X3"]] = (df[["X1", "X2", "X3"]] + 1) // 2
        res = self.doe(df, ["X1", "X2", "X3"])
        self.assertAlmostEqual(efectos(res)["X1"]["efecto"], 23)
        self.assertEqual(res["codificacion"]["X1"], {"-1": 0.0, "+1": 1.0})

    def test_semicolon_csv_with_decimal_comma_levels(self):
        df = resortes()
        df["X1"] = df["X1"].map({-1: 150.5, 1: 200.5})
        df["X2"] = df["X2"].map({-1: 0.5, 1: 0.7})
        ruta = Path(self.dir.name) / "europeo.csv"
        df.to_csv(ruta, index=False, sep=";", decimal=",")
        res = ss.cmd_doe(Namespace(archivo=str(ruta), y="Y", factores=["X1", "X2", "X3"], orden=None, graficas=None))
        self.assertAlmostEqual(efectos(res)["X1"]["efecto"], 23)
        self.assertEqual(res["codificacion"]["X1"], {"-1": 150.5, "+1": 200.5})

    def test_a_factor_typo_that_moves_the_midpoint_is_rejected(self):
        df = resortes().astype(float)
        df.loc[0, "X1"] = -3.0  # 3 levels -3, -1, 1: the low level -1 would silently become a center point
        self.falla(df, ["X1", "X2", "X3"], texto="unos factores en 0")

    def test_extra_run_makes_the_design_unbalanced(self):
        self.falla(pd.concat([resortes(), resortes().iloc[[0]]]), ["X1", "X2", "X3"], texto="no está balanceado")

    def test_blank_factor_cell_is_named(self):
        df = resortes().astype(float)
        df.loc[2, "X2"] = None
        self.falla(df, ["X1", "X2", "X3"], texto="'X2' tiene celdas vacías")


class TestDisenoQa(ConCsv):
    def generar(self, nombre, **kw):
        args = dict(factores=["A", "B"], replicas=1, centros=0, semilla=1, y="Y")
        args.update(kw)
        ruta = Path(self.dir.name) / nombre
        return ss.cmd_doe_diseno(Namespace(salida=str(ruta), **args)), ruta

    def test_seven_factors_is_the_limit(self):
        res, ruta = self.generar("k7.csv", factores=[f"F{i}" for i in range(7)])
        df = pd.read_csv(ruta)
        self.assertEqual(res["corridas"], 128)
        self.assertEqual(len(df.drop_duplicates(subset=[f"F{i}" for i in range(7)])), 128)

    def test_different_seeds_give_different_run_orders(self):
        _, r1 = self.generar("s1.csv", semilla=1, factores=["A", "B", "C"], replicas=2)
        _, r2 = self.generar("s2.csv", semilla=2, factores=["A", "B", "C"], replicas=2)
        self.assertFalse(list(pd.read_csv(r1)["OrdenEstandar"]) == list(pd.read_csv(r2)["OrdenEstandar"]))

    def test_standard_order_is_yates(self):
        _, ruta = self.generar("y.csv", factores=["A", "B", "C"])
        df = pd.read_csv(ruta).sort_values("OrdenEstandar")
        self.assertEqual(list(df["A"]), [-1, 1] * 4)
        self.assertEqual(list(df["B"]), [-1, -1, 1, 1] * 2)
        self.assertEqual(list(df["C"]), [-1] * 4 + [1] * 4)

    def test_overwrite_keeps_the_captured_data(self):
        _, ruta = self.generar("capturado.csv")
        ruta.write_text("OrdenCorrida,A,B,Y\n1,1,1,42\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.generar("capturado.csv")
        self.assertIn("42", ruta.read_text(encoding="utf-8"))

    def test_zero_replicas_and_negative_centers_fail(self):
        for kw in ({"replicas": 0}, {"centros": -1}):
            with self.assertRaises(SystemExit):
                self.generar("malo.csv", **kw)


class TestSalidaYAdvertencias(unittest.TestCase):
    def test_no_future_warning_and_png_charts(self):
        with tempfile.TemporaryDirectory() as d:
            csv = Path(d) / "etch.csv"
            montgomery_table_6_4().to_csv(csv, index=False)
            p = subprocess.run([sys.executable, "-W", "error::FutureWarning", str(SCRIPT), "doe", str(csv),
                                "--y", "EtchRate", "--factores", "Gap", "Flow", "Power", "--json",
                                "--graficas", str(Path(d) / "g")], capture_output=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertNotIn("Warning", p.stderr)
            res = json.loads(p.stdout)
            self.assertEqual(res["terminos_significativos"], ["Gap", "Power", "Gap*Power"])
            for ruta in res["graficas"].values():
                cabecera = Path(ruta).read_bytes()[:8]
                self.assertEqual(cabecera, b"\x89PNG\r\n\x1a\n", ruta)


if __name__ == "__main__":
    unittest.main()
