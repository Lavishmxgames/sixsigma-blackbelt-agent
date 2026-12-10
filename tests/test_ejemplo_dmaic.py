"""Checks for the DMAIC example project in proyectos/ejemplo-dmaic.

* The generator must rebuild the committed CSV files byte for byte
* Key numbers quoted in the deliverables are recomputed by hand with numpy and scipy,
  independently of herramientas/sixsigma_stats.py, and then compared with the script
* Files of the example other than LEEME.md and the generator use neutral wording
* LEEME.md documents how to export a copy of the repository for a practice review
"""
import contextlib
import io
import re
import runpy
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLO = RAIZ / "proyectos" / "ejemplo-dmaic"
DATOS = EJEMPLO / "datos"
ENTREGABLES = EJEMPLO / "entregables"
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402

LIE, LSE = 11.60, 12.40
D2, D4, E2 = 1.128, 3.267, 2.66  # I-MR constants for n = 2 (AIAG SPC manual)


def peso(nombre: str) -> np.ndarray:
    return pd.read_csv(DATOS / nombre)["Peso_g"].to_numpy(float)


def imr_a_mano(x: np.ndarray) -> dict:
    mr = np.abs(np.diff(x))
    lc, mr_bar = x.mean(), mr.mean()
    lcs, lci = lc + E2 * mr_bar, lc - E2 * mr_bar
    return {
        "LC": lc, "LCS": lcs, "LCI": lci, "MR": mr_bar, "LCS_MR": D4 * mr_bar,
        "fuera": [i + 1 for i, v in enumerate(x) if v > lcs or v < lci],
        "mr_fuera": [i + 2 for i, v in enumerate(mr) if v > D4 * mr_bar],
    }


def ppk_a_mano(x: np.ndarray) -> float:
    m, s = x.mean(), x.std(ddof=1)
    return min(LSE - m, m - LIE) / (3 * s)


def texto(nombre: str) -> str:
    return (ENTREGABLES / nombre).read_text(encoding="utf-8")


class TestGenerador(unittest.TestCase):
    def test_regenerated_csv_files_match_the_committed_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "generar_datos.py"
            shutil.copy(DATOS / "generar_datos.py", copia)
            with contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(copia), run_name="__main__")
            generados = sorted(p.name for p in Path(tmp).glob("*.csv"))
            self.assertEqual(generados, sorted(p.name for p in DATOS.glob("*.csv")))
            for nombre in generados:
                with self.subTest(archivo=nombre):
                    self.assertEqual((Path(tmp) / nombre).read_bytes(), (DATOS / nombre).read_bytes())

    def test_files_have_no_missing_values_and_expected_sizes(self):
        tamanos = {"linea-base.csv": 50, "gage-rr.csv": 90, "estratificado.csv": 120,
                   "piloto-antes-despues.csv": 60, "piloto-despues.csv": 30, "control.csv": 30}
        for nombre, n in tamanos.items():
            with self.subTest(archivo=nombre):
                df = pd.read_csv(DATOS / nombre)
                self.assertEqual(len(df), n)
                self.assertEqual(int(df.isna().sum().sum()), 0)

    def test_stratified_design_is_balanced(self):
        df = pd.read_csv(DATOS / "estratificado.csv")
        self.assertEqual(set(df.groupby(["Maquina", "Turno"]).size()), {20})


class TestLineaBase(unittest.TestCase):
    """Measure: baseline I-MR chart, capability, sigma level and MSA."""

    def test_imr_limits_by_hand_match_script_and_deliverable(self):
        x = peso("linea-base.csv")
        mano = imr_a_mano(x)
        res = ss.cmd_carta_imr(Namespace(archivo=str(DATOS / "linea-base.csv"), col="Peso_g", grafica=None))
        self.assertAlmostEqual(res["carta_I"]["LCS"], mano["LCS"], places=4)
        self.assertAlmostEqual(res["carta_I"]["LCI"], mano["LCI"], places=4)
        self.assertEqual(mano["fuera"], [17])
        self.assertEqual(mano["mr_fuera"], [39])
        self.assertIn("INESTABLE", res["conclusion"])
        doc = texto("m2-analisis-measure.md")
        for valor in (mano["LC"], mano["LCS"], mano["LCI"], mano["MR"], mano["LCS_MR"]):
            self.assertIn(f"{valor:.4f}", doc)

    def test_ppk_by_hand_matches_deliverable_and_charter_v2(self):
        ppk = ppk_a_mano(peso("linea-base.csv"))
        self.assertAlmostEqual(ppk, 0.5882, places=4)
        self.assertIn("0.5882", texto("m2-analisis-measure.md"))
        self.assertIn("0.5882", texto("m3-charter-v2.md"))

    def test_scrap_sigma_level(self):
        # 5 520 of 138 000 is 4.0 %, Z long term = 1.75, short term 3.25
        z = stats.norm.isf(5520 / 138000)
        self.assertAlmostEqual(z + 1.5, 3.25, places=2)
        res = ss.cmd_sigma(Namespace(defectos=5520, unidades=138000, oportunidades=1))
        self.assertEqual(res["nivel_sigma_corto_plazo (Z+1.5)"], 3.25)

    def test_msa_numbers_match_script_and_deliverable(self):
        res = ss.cmd_gage_rr(Namespace(archivo=str(DATOS / "gage-rr.csv"), parte="Parte", operador="Operador",
                                       medicion="Peso_g", tolerancia=0.8))
        self.assertEqual(res["pct_variacion_estudio"]["Gage_RR_total"], 2.33)
        self.assertEqual(res["ndc"], 60)
        self.assertEqual(res["pct_tolerancia_Gage_RR (6σ/tol)"], 4.63)
        doc = texto("m2-analisis-measure.md")
        for cita in ("| 2.33 % |", "| ndc | 60 |", "| 4.63 % |"):
            self.assertIn(cita, doc)


class TestAnalyze(unittest.TestCase):
    """Analyze: comparisons by machine and shift, regression and prioritization tables."""

    def setUp(self):
        self.df = pd.read_csv(DATOS / "estratificado.csv")

    def test_machine_effect_is_significant(self):
        grupos = [g["Peso_g"].to_numpy() for _, g in self.df.groupby("Maquina")]
        f, p = stats.f_oneway(*grupos)
        self.assertAlmostEqual(f, 113.4403, places=3)
        self.assertLess(p, 1e-20)
        self.assertIn("113.4403", texto("a2-analisis-analyze.md"))

    def test_shift_comparison_p_value(self):
        m = self.df[self.df.Turno == "Matutino"]["Peso_g"]
        v = self.df[self.df.Turno == "Vespertino"]["Peso_g"]
        p = stats.ttest_ind(m, v, equal_var=False).pvalue
        self.assertAlmostEqual(p, 0.905, places=3)
        self.assertNotIn("0.905", texto("a2-analisis-analyze.md"))

    def test_mold_temperature_anova_matches_script_and_deliverable(self):
        res = ss.cmd_anova(Namespace(archivo=str(DATOS / "estratificado.csv"), col="TempMolde_C", grupo="Maquina"))
        self.assertEqual(res["F"], 438.8937)
        doc = texto("a2-analisis-analyze.md")
        self.assertIn("F = 438.8937", doc)
        self.assertIn("4.185e-55", res["decision"])
        self.assertIn("p = 4.185e-55", doc)

    def test_regression_slope_and_r2(self):
        r = stats.linregress(self.df.TempMolde_C, self.df.Peso_g)
        self.assertAlmostEqual(r.rvalue ** 2, 0.7269, places=4)
        self.assertAlmostEqual(r.slope, 0.026, places=3)
        self.assertIn("0.7269", texto("a2-analisis-analyze.md"))

    def test_cause_effect_matrix_totals(self):
        m = pd.read_csv(ENTREGABLES / "a1-matriz-causa-efecto.csv").iloc[1:]
        calculado = m.iloc[:, 2].astype(int) * 10 + m.iloc[:, 3].astype(int) * 7 + m.iloc[:, 4].astype(int) * 7
        self.assertEqual(list(calculado), list(m.iloc[:, 5].astype(int)))

    def test_fmea_rpn(self):
        f = pd.read_csv(ENTREGABLES / "i2-fmea-solucion.csv")
        self.assertEqual(list(f["Severidad (1-10)"] * f["Ocurrencia (1-10)"] * f["Detección (1-10)"]), list(f["RPN"]))
        self.assertEqual(list(f["S nueva"] * f["O nueva"] * f["D nueva"]), list(f["RPN nuevo"]))


class TestImproveControl(unittest.TestCase):
    def test_pilot_two_sample_welch(self):
        df = pd.read_csv(DATOS / "piloto-antes-despues.csv")
        a = df[df.Etapa == "Antes"]["Peso_g"]
        d = df[df.Etapa == "Despues"]["Peso_g"]
        t = stats.ttest_ind(a, d, equal_var=False)
        self.assertAlmostEqual(t.statistic, 9.9225, places=4)
        self.assertAlmostEqual(a.mean() - d.mean(), 0.1815, places=4)
        self.assertIn("9.9225", texto("i1-analisis-improve.md"))

    def test_pilot_after_file_repeats_the_after_rows(self):
        df = pd.read_csv(DATOS / "piloto-antes-despues.csv")
        despues = pd.read_csv(DATOS / "piloto-despues.csv")
        pd.testing.assert_frame_equal(df[df.Etapa == "Despues"].reset_index(drop=True), despues)

    def test_pilot_and_control_are_stable_and_capable(self):
        for nombre, ppk in (("piloto-despues.csv", 1.8683), ("control.csv", 1.7038)):
            with self.subTest(archivo=nombre):
                x = peso(nombre)
                mano = imr_a_mano(x)
                self.assertEqual(mano["fuera"], [])
                self.assertEqual(mano["mr_fuera"], [])
                self.assertAlmostEqual(ppk_a_mano(x), ppk, places=4)

    def test_control_limits_from_process_are_in_the_analysis(self):
        mano = imr_a_mano(peso("control.csv"))
        doc = texto("c2-analisis-control.md")
        for valor in (mano["LC"], mano["LCS"], mano["LCI"]):
            self.assertIn(f"{valor:.4f}", doc)
        self.assertIn("LCS 12.40 g, LCI 11.60 g", texto("c1-plan-de-control.md"))

    def test_capability_quoted_in_improve_and_control(self):
        for nombre, doc, ppk in (("piloto-despues.csv", "i1-analisis-improve.md", "1.8683"),
                                 ("control.csv", "c2-analisis-control.md", "1.7038")):
            with self.subTest(archivo=nombre):
                with contextlib.redirect_stderr(io.StringIO()):
                    res = ss.cmd_capacidad(Namespace(archivo=str(DATOS / nombre), col="Peso_g", lie=LIE, lse=LSE,
                                                     subgrupo=None))
                self.assertEqual(f"{res['largo_plazo']['Ppk']:.4f}", ppk)
                self.assertIn(ppk, texto(doc))

    def test_normality_quotes_match_the_script(self):
        # A² by hand (D'Agostino and Stephens 1986, case 3) and Shapiro-Wilk from scipy, then the
        # script verdict and the quoted line. Baseline: AD does not reject, SW does, so inconclusive.
        casos = (("linea-base.csv", "m2-analisis-measure.md", "no concluyente"),
                 ("piloto-despues.csv", "i1-analisis-improve.md", "normal"),
                 ("control.csv", "c2-analisis-control.md", "normal"))
        for nombre, doc, veredicto in casos:
            with self.subTest(archivo=nombre):
                x = np.sort(peso(nombre))
                n = len(x)
                f = stats.norm.cdf((x - x.mean()) / x.std(ddof=1))
                i = np.arange(1, n + 1)
                a2 = -n - np.sum((2 * i - 1) * (np.log(f) + np.log(1 - f[::-1]))) / n
                p_sw = stats.shapiro(x).pvalue
                res = ss.prueba_normalidad(x)
                self.assertAlmostEqual(res["anderson_darling_A2"], a2, places=4)
                self.assertEqual(res["normal_shapiro"], p_sw >= 0.05)
                self.assertEqual(res["veredicto"], veredicto)
                linea = next(l for l in texto(doc).splitlines() if "Shapiro-Wilk" in l)
                self.assertIn(f"A² = {a2:.4f}", linea)
                self.assertIn(f"p = {res['anderson_darling_p']}", linea)
                self.assertIn(f"p = {res['shapiro_p']}", linea)
                self.assertIn(f"veredicto del script: {veredicto}", linea)
                self.assertNotIn("crítico", linea)

    def test_sigma_level_after_the_change(self):
        res = ss.cmd_sigma(Namespace(defectos=23, unidades=46000, oportunidades=1))
        self.assertEqual(res["DPMO"], 500.0)
        self.assertEqual(res["nivel_sigma_corto_plazo (Z+1.5)"], 4.79)
        self.assertAlmostEqual(stats.norm.isf(23 / 46000) + 1.5, 4.79, places=2)
        self.assertIn("| 500 | 4.79 |", texto("c2-analisis-control.md"))

    def test_benefit_arithmetic(self):
        self.assertAlmostEqual((0.04 - 0.005) * 550_000 * 4.20, 80_850, places=6)
        self.assertAlmostEqual((0.04 - 23 / 46_000) * 550_000 * 4.20, 91_245, places=6)
        self.assertIn("80 850", texto("m3-charter-v2.md"))
        self.assertIn("91 245", texto("c2-analisis-control.md"))


class TestTextoNeutral(unittest.TestCase):
    """Wording of the example files and the documented export for practice reviews."""

    PATRON = re.compile(r"intencional|sembrad|a prop[oó]sito|LEEME|on purpose|planted", re.IGNORECASE)

    def test_example_files_use_neutral_wording(self):
        for ruta in sorted(EJEMPLO.rglob("*")):
            if ruta.is_dir() or ruta.suffix == ".png" or ruta.name in ("LEEME.md", "generar_datos.py"):
                continue
            with self.subTest(archivo=str(ruta.relative_to(EJEMPLO))):
                self.assertIsNone(self.PATRON.search(ruta.read_text(encoding="utf-8")))

    def test_practice_export_command_is_documented(self):
        leeme = (EJEMPLO / "LEEME.md").read_text(encoding="utf-8")
        self.assertIn('git archive HEAD | tar -x -C "$DESTINO"', leeme)
        for ruta in ("proyectos/ejemplo-dmaic/LEEME.md", "proyectos/ejemplo-dmaic/datos/generar_datos.py",
                     "tests/test_ejemplo_dmaic.py", "docs/work-batches.md", "docs/work-batches.es.md",
                     ".claude/agents/principal-qa.md", "proyectos/ejemplo-plantillas-nuevas",
                     "tests/test_ejemplo_plantillas_nuevas.py"):
            self.assertIn(f'"$DESTINO/{ruta}"', leeme)


if __name__ == "__main__":
    unittest.main()
