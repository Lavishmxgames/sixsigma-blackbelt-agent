"""QA tests for the kappa command: a three-category hand example, messy input and references.

Every expected value is computed by hand in the comments, taken from a published Minitab output,
or computed with statsmodels, which does not share code with herramientas/sixsigma_stats.py.
All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


def filas(calificaciones: dict, estandar=None) -> pd.DataFrame:
    """calificaciones = {appraiser: [trial 1 ratings by part, trial 2 ratings by part, ...]}."""
    return pd.DataFrame([
        {"Parte": p + 1, "Evaluador": ev, "Resultado": v,
         **({"Estandar": estandar[p]} if estandar is not None else {})}
        for ev, ensayos in calificaciones.items() for ensayo in ensayos for p, v in enumerate(ensayo)])


class KappaCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, df: pd.DataFrame, estandar="Estandar"):
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        return ss.cmd_kappa(Namespace(archivo=str(ruta), parte="Parte", evaluador="Evaluador",
                                      resultado="Resultado", estandar=estandar))

    def correr_cli(self, texto: str, *extra: str) -> subprocess.CompletedProcess:
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), "kappa", str(ruta), "--parte", "Parte",
                               "--evaluador", "Evaluador", "--resultado", "Resultado", *extra],
                              capture_output=True, encoding="utf-8")


class TestThreeCategoryHandExample(KappaCase):
    # 4 parts, categories A, B and C, appraisers X and Y with 2 trials, standard A, B, C, C.
    #   X: trial 1 = A B C A, trial 2 = A B C B
    #   Y: trial 1 = A B B C, trial 2 = A C B C
    CAL = {"X": [list("ABCA"), list("ABCB")], "Y": [list("ABBC"), list("ACBC")]}
    STD = list("ABCC")

    def setUp(self):
        super().setUp()
        self.res = self.correr(filas(self.CAL, self.STD))

    def test_within_each_appraiser_fleiss(self):
        # X by part: AA, BB, CC, AB. P_o = 3/4. Shares A 3/8, B 3/8, C 2/8, P_e = 22/64.
        # kappa = (48 - 22) / (64 - 22) = 13/21. Y: AA, BC, BB, CC gives the same P_o and P_e.
        dentro = {d["evaluador"]: d for d in self.res["dentro_de_cada_evaluador"]}
        self.assertAlmostEqual(dentro["X"]["kappa_fleiss"], 13 / 21, places=4)
        self.assertAlmostEqual(dentro["Y"]["kappa_fleiss"], 13 / 21, places=4)
        self.assertEqual(dentro["X"]["partes_coinciden"], 3)

    def test_between_appraisers_fleiss(self):
        # Ratings by part: AAAA, BBBC, CCBB, ABCC. P_i = 1, 1/2, 1/3, 1/6, so P_o = 1/2.
        # Shares A 5/16, B 6/16, C 5/16, P_e = 86/256. kappa = (128 - 86) / (256 - 86) = 21/85.
        entre = self.res["entre_evaluadores"]
        self.assertAlmostEqual(entre["kappa_fleiss"], 21 / 85, places=4)
        self.assertEqual(entre["partes_coinciden"], 1)

    def test_each_appraiser_vs_standard_minitab_fleiss(self):
        # Minitab's default: Fleiss per trial with the standard as a second rating, then the mean.
        # X trial 1 vs ABCC: AA BB CC AC, P_o = 3/4, shares A 3/8, B 2/8, C 3/8, P_e = 22/64,
        # kappa = (48 - 22) / (64 - 22) = 13/21. X trial 2: AA BB CC BC, same P_o and P_e, 13/21.
        # X = 13/21. Pooled Cohen (AIAG cross tabulation) would give 7/11 = 0.636 here.
        # Y trial 1: AA BB BC CC, shares (2, 3, 3), kappa 13/21. Y trial 2: AA CB BC CC, P_o = 1/2,
        # shares (2, 2, 4), P_e = 24/64, kappa = (32 - 24) / (64 - 24) = 1/5. Y = (13/21 + 1/5) / 2 = 43/105.
        vs = {d["evaluador"]: d for d in self.res["cada_evaluador_vs_estandar"]}
        self.assertAlmostEqual(vs["X"]["kappa_fleiss"], 13 / 21, places=4)
        self.assertAlmostEqual(vs["Y"]["kappa_fleiss"], 43 / 105, places=4)
        self.assertEqual(vs["X"]["partes_coinciden"], 3)
        self.assertEqual(vs["Y"]["partes_coinciden"], 2)

    def test_all_vs_standard_and_conclusion(self):
        # Mean of the 4 trial kappas: (3 * 13/21 + 1/5) / 4 = 216/420 = 18/35 = 0.5143, not acceptable.
        # Pooled Cohen would give 23/43 = 0.5349.
        todos = self.res["todos_vs_estandar"]
        self.assertAlmostEqual(todos["kappa_fleiss"], 18 / 35, places=4)
        self.assertTrue(self.res["conclusion"].startswith("Sistema de medición NO ACEPTABLE"))

    def test_pairwise_cohen_needs_one_trial(self):
        # Trial by trial pairing gave 3/43 and changed with the row order. As in Minitab, pairwise
        # Cohen only applies with one trial per appraiser, and it feeds no alert.
        self.assertIn("no aplica", self.res["pares_de_evaluadores_cohen"])
        self.assertFalse(any(" vs " in al for al in self.res["alertas"]))

    def test_pairwise_cohen_with_one_trial(self):
        # One trial each, no standard. X = A B C A, Y = A B B C: pairs AA BB CB AC, P_o = 2/4.
        # Marginals X (2, 1, 1)/4, Y (1, 2, 1)/4, P_e = (2 + 2 + 1)/16 = 5/16.
        # kappa = (8 - 5) / (16 - 5) = 3/11.
        res = self.correr(filas({"X": [list("ABCA")], "Y": [list("ABBC")]}), estandar=None)
        par = res["pares_de_evaluadores_cohen"][0]
        self.assertEqual(par["par"], "X vs Y")
        self.assertAlmostEqual(par["kappa_cohen"], 3 / 11, places=4)
        self.assertIn("X vs Y: kappa 0.2727 < 0.7", res["alertas"])


class TestKappaReferences(KappaCase):
    def test_interval_matches_minitab_published_output(self):
        # Minitab help, "Example of Attribute Agreement Analysis" (TextilePrintQuality):
        # 37 of 50 gives (59.66, 85.37) and 41 of 50 gives (68.56, 91.42).
        self.assertEqual(ss.acuerdo(37, 50)["IC95_pct"], [59.66, 85.37])
        self.assertEqual(ss.acuerdo(41, 50)["IC95_pct"], [68.56, 91.42])

    def test_ten_categories_match_statsmodels(self):
        rng = np.random.default_rng(41)
        cats = [f"Defecto {i}" for i in range(10)]
        verdad = rng.choice(cats, size=40)
        cal = {ev: [[v if rng.random() < 0.75 else rng.choice(cats) for v in verdad] for _ in range(3)]
               for ev in ("Ana", "Luis")}
        res = self.correr(filas(cal), estandar=None)
        todas = np.array([e for ensayos in cal.values() for e in ensayos]).T
        self.assertAlmostEqual(res["entre_evaluadores"]["kappa_fleiss"],
                               fleiss_kappa(aggregate_raters(todas)[0]), places=4)
        ana = np.array(cal["Ana"]).T
        dentro = next(d for d in res["dentro_de_cada_evaluador"] if d["evaluador"] == "Ana")
        self.assertAlmostEqual(dentro["kappa_fleiss"], fleiss_kappa(aggregate_raters(ana)[0]), places=4)

    def test_one_trial_many_appraisers(self):
        rng = np.random.default_rng(3)
        verdad = rng.choice(["Pasa", "No pasa"], size=20)
        cal = {ev: [[v if rng.random() < 0.85 else rng.choice(["Pasa", "No pasa"]) for v in verdad]]
               for ev in ("A", "B", "C", "D")}
        res = self.correr(filas(cal), estandar=None)
        self.assertIn("no aplica", res["dentro_de_cada_evaluador"])
        todas = np.array([e[0] for e in cal.values()]).T
        k = fleiss_kappa(aggregate_raters(todas)[0])
        self.assertAlmostEqual(res["entre_evaluadores"]["kappa_fleiss"], k, places=4)
        self.assertIn(f"= {round(k, 4)}", res["conclusion"])
        self.assertEqual(len(res["pares_de_evaluadores_cohen"]), 6)

    def test_one_appraiser_with_standard_uses_that_appraiser(self):
        cal = {"Ana": [list("PPPFFF"), list("PPFFFF")]}
        res = self.correr(filas(cal, list("PPPFFF")))
        self.assertIn("no aplica", res["entre_evaluadores"])
        # Trial 1 equals the standard: kappa 1. Trial 2 misses one part: P_o = 5/6, shares P 5/12 and
        # F 7/12, P_e = 74/144, kappa = 46/70 = 23/35. Mean (1 + 23/35) / 2 = 29/35.
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 29 / 35, places=4)
        self.assertEqual(res["cada_evaluador_vs_estandar"][0]["kappa_fleiss"],
                         res["todos_vs_estandar"]["kappa_fleiss"])


class TestKappaMessyInput(KappaCase):
    def test_semicolon_csv_with_decimal_comma_labels_and_accents(self):
        # Excel in a European locale: ";" separator and "1,0" for 1. Accented names, one blank standard.
        texto = ("Parte;Evaluador;Resultado;Estandar\n"
                 "1;Ana;1;1\n1;Ana;1,0;1\n2;Ana;0;0\n2;Ana;0;0\n3;Ana;1;0\n3;Ana;0;0\n"
                 "1;Íñigo Pérez;1;1\n1;Íñigo Pérez;1;1\n2;Íñigo Pérez;0;0\n2;Íñigo Pérez;0;\n"
                 "3;Íñigo Pérez;0;0\n3;Íñigo Pérez;0;0\n")
        p = self.correr_cli(texto, "--estandar", "Estandar", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res["diseno"]["categorias"], ["0", "1"])
        dentro = {d["evaluador"]: d for d in res["dentro_de_cada_evaluador"]}
        # Ana by part: 11, 00, 10. P_o = 2/3, shares 1/2 and 1/2, kappa = (2/3 - 1/2) / (1/2) = 1/3.
        self.assertAlmostEqual(dentro["Ana"]["kappa_fleiss"], 1 / 3, places=4)
        self.assertEqual(dentro["Íñigo Pérez"]["kappa_fleiss"], 1.0)

    def test_text_labels_with_spaces_are_trimmed(self):
        cal = {"A": [["Pasa", " No pasa", "Pasa "], ["Pasa", "No pasa", "Pasa"]]}
        res = self.correr(filas(cal, ["Pasa", "No pasa", "Pasa"]))
        self.assertEqual(res["diseno"]["categorias"], ["No pasa", "Pasa"])
        self.assertEqual(res["todos_vs_estandar"]["kappa_fleiss"], 1.0)

    def test_labels_that_differ_only_in_case_are_flagged_not_merged(self):
        # A perfect system typed as "OK", "ok" and "Ok" must not be merged in silence (it could hide a real
        # difference), but the Green Belt must be told, because kappa comes out far below 0.7.
        cal = {"A": [["OK", "NOK", "OK"], ["ok", "NOK", "Ok"]]}
        res = self.correr(filas(cal, ["OK", "NOK", "OK"]))
        self.assertEqual(res["diseno"]["categorias"], ["NOK", "OK", "Ok", "ok"])
        self.assertIn("['OK', 'Ok', 'ok']", res["alertas"][0])
        self.assertIn("revisa las alertas", res["conclusion"])

    def test_numeric_text_and_accents_are_flagged(self):
        # In a text column "1" and "1.0" stay different labels; so do "Rayón" and "rayon ".
        texto = ("Parte,Evaluador,Resultado,Estandar\n"
                 "1,A,1,1\n1,A,1.0,1\n2,A,Rayón,Rayón\n2,A,rayon ,Rayón\n")
        p = self.correr_cli(texto, "--estandar", "Estandar", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("['1', '1.0']", p.stderr)
        self.assertIn("['Rayón', 'rayon']", p.stderr)

    def test_clean_labels_raise_no_warning(self):
        self.assertEqual(ss.etiquetas_parecidas(["Pasa", "No pasa", "1", "2"]), [])

    def test_appraiser_missing_a_whole_part_is_a_clear_error(self):
        df = filas({"A": [list("PF"), list("PF")], "B": [list("PF"), list("PF")]})
        df = df[~((df["Evaluador"] == "B") & (df["Parte"] == 2))]
        with self.assertRaises(SystemExit) as e:
            self.correr(df, estandar=None)
        self.assertIn("balanceado", str(e.exception))
        self.assertIn("en: parte 2, evaluador B: 0.", str(e.exception))

    def test_extra_rating_is_a_clear_error(self):
        df = filas({"A": [list("PF"), list("PF")], "B": [list("PF"), list("PF")]})
        df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
        with self.assertRaises(SystemExit) as e:
            self.correr(df, estandar=None)
        self.assertIn("balanceado", str(e.exception))
        self.assertIn("en: parte 1, evaluador A: 3.", str(e.exception))

    def test_many_unbalanced_cells_are_listed_up_to_ten(self):
        # 12 parts, appraiser B rated each part once instead of twice: 12 cells at fault, 10 listed.
        df = filas({"A": [["P"] * 12, ["F"] * 12], "B": [["P"] * 12]})
        with self.assertRaises(SystemExit) as e:
            self.correr(df, estandar=None)
        self.assertIn("parte 10, evaluador B: 1; y 2 más.", str(e.exception))

    def test_missing_column_is_a_clear_error(self):
        p = self.correr_cli("Parte,Evaluador,Resultado\n1,A,P\n1,A,P\n", "--estandar", "Referencia")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Referencia", p.stderr)


class TestWeakAppraiserRule(KappaCase):
    """Owner's rule (issue #55): any appraiser below 0.7 makes the system NO ACEPTABLE, whatever the global kappa."""
    EST = ["OK"] * 10 + ["NOK"] * 10

    def test_qa_example_one_appraiser_passes_4_of_10_bad_parts(self):
        # 20 parts, 10 OK and 10 NOK, 3 trials. A and B are perfect. C calls 4 bad parts OK in every trial.
        # C trial vs standard: P_o = 16/20, shares OK 24/40 and NOK 16/40, P_e = 0.36 + 0.16 = 0.52,
        # kappa = (0.8 - 0.52) / 0.48 = 7/12 = 0.5833 in the three trials, so C = 0.5833.
        # Global = (1 + 1 + 7/12) / 3 = 31/36 = 0.8611: acceptable, but C decides.
        c = ["OK"] * 14 + ["NOK"] * 6
        res = self.correr(filas({"A": [self.EST] * 3, "B": [self.EST] * 3, "C": [c] * 3}, self.EST))
        vs = {d["evaluador"]: d for d in res["cada_evaluador_vs_estandar"]}
        self.assertAlmostEqual(vs["C"]["kappa_fleiss"], 7 / 12, places=4)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 31 / 36, places=4)
        self.assertEqual(res["conclusion"],
                         "Sistema de medición NO ACEPTABLE: evaluadores con kappa < 0.7: "
                         "C (contra el estándar, kappa 0.5833). Kappa todos los evaluadores contra el "
                         "estándar = 0.8611 (aceptable); revisa las alertas")
        self.assertNotIn("A (", res["conclusion"])
        self.assertNotIn("B (", res["conclusion"])

    def test_repeatability_without_standard(self):
        # No standard. C is perfect in trial 2 and calls the same 6 bad parts OK in trials 1 and 3.
        # C within: those 6 parts agree 1/3 (2 of 3 pairs differ), the other 14 agree 1: P_o = (14 + 2) / 20 = 0.8.
        # OK share (10 * 3 + 6 * 2) / 60 = 0.7, P_e = 0.49 + 0.09 = 0.58, kappa = 0.22 / 0.42 = 11/21 = 0.5238.
        c1 = ["OK"] * 16 + ["NOK"] * 4
        res = self.correr(filas({"A": [self.EST] * 3, "B": [self.EST] * 3, "C": [c1, self.EST, c1]}), estandar=None)
        dentro = {d["evaluador"]: d for d in res["dentro_de_cada_evaluador"]}
        self.assertAlmostEqual(dentro["C"]["kappa_fleiss"], 11 / 21, places=4)
        self.assertTrue(res["conclusion"].startswith(
            "Sistema de medición NO ACEPTABLE: evaluadores con kappa < 0.7: C (repetibilidad, kappa 0.5238). "
            "Kappa entre evaluadores (sin estándar) = "))
        self.assertIn("Repetibilidad de C: kappa 0.5238 < 0.7", res["alertas"])

    def test_appraiser_exactly_at_the_boundary_is_not_weak(self):
        # nivel_kappa uses the unrounded value with a 1e-9 tolerance: 0.7 is acceptable, 0.7 - 1e-6 is not.
        self.assertFalse(ss.nivel_kappa(0.7).startswith("NO"))
        self.assertTrue(ss.nivel_kappa(0.7 - 1e-6).startswith("NO"))

    def test_uncalculable_appraiser_kappa_is_flagged_not_failed(self):
        # B rates every part OK in every trial: single category within B, kappa within B is None.
        # A is perfect with the standard 10 OK and 10 NOK. B vs standard is still calculable (the standard
        # has 2 categories), so only the repeatability of B is not calculable.
        res = self.correr(filas({"A": [self.EST] * 2, "B": [["OK"] * 20] * 2}, self.EST))
        dentro = {d["evaluador"]: d for d in res["dentro_de_cada_evaluador"]}
        self.assertIsNone(dentro["B"]["kappa_fleiss"])
        self.assertIn("B (repetibilidad)", res["conclusion"])
        self.assertIn("Kappa no calculable para B (repetibilidad)", res["alertas"])
        # B vs standard: each trial P_o = 1/2, shares OK 3/4, P_e = 0.625, kappa = -0.125/0.375 = -1/3: weak
        self.assertTrue(res["conclusion"].startswith("Sistema de medición NO ACEPTABLE: "
                                                     "evaluadores con kappa < 0.7: B (contra el estándar"))
        self.assertTrue(res["conclusion"].endswith("revisa las alertas"))
        # The None kappa is listed apart, not as a weak appraiser
        debiles = res["conclusion"].split(". Kappa ")[0]
        self.assertNotIn("repetibilidad", debiles)


if __name__ == "__main__":
    unittest.main()
