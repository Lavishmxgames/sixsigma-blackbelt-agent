"""Tests for the --ensayo (trial) column of the kappa command. All data is invented.

Hand example: 4 parts, one appraiser, 2 trials, standard G G B B (G = good, B = bad).
Trial 1 holds the right ratings (G G B B). Trial 2 is G B G B: wrong on parts 2 and 3.
Per trial kappa against the standard (Fleiss with the standard as a second rating, Minitab):
  * trial 1: all 4 parts agree, P_o = 1, P_e = 0.5 (G 4 of 8, B 4 of 8), kappa = (1 - 0.5) / 0.5 = 1
  * trial 2 = G B G B: parts 1 and 4 agree, P_o = 0.5, G 4 of 8, P_e = 0.5, kappa = 0
  * mean = 0.5
Without --ensayo the trial comes from the row order. If the file lists the wrong rating first for part 2
(B then G), the trials become G B B B and G G G B:
  * G B B B vs G G B B: P_o = 0.75, G 3 of 8, P_e = (9 + 25) / 64 = 0.53125, kappa = 0.21875 / 0.46875 = 0.4667
  * G G G B vs G G B B: P_o = 0.75, G 5 of 8, P_e = (25 + 9) / 64 = 0.53125, kappa = 0.4667
  * mean = 0.4667, which is not 0.5: the order of the rows changed the result
"""
import random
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

STD = ["G", "G", "B", "B"]
# (part, trial, rating): trial 1 is right everywhere, trial 2 fails on parts 2 and 3.
FILAS = [(1, 1, "G"), (2, 1, "G"), (3, 1, "B"), (4, 1, "B"),
         (1, 2, "G"), (2, 2, "B"), (3, 2, "G"), (4, 2, "B")]


def tabla(filas) -> pd.DataFrame:
    return pd.DataFrame([{"Parte": p, "Evaluador": "X", "Ensayo": t, "Resultado": v, "Estandar": STD[p - 1]}
                         for p, t, v in filas])


class TestEnsayo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ruta(self, df) -> str:
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        return str(ruta)

    def correr(self, df, ensayo="Ensayo"):
        return ss.cmd_kappa(Namespace(archivo=self.ruta(df), parte="Parte", evaluador="Evaluador",
                                      resultado="Resultado", estandar="Estandar", ensayo=ensayo))

    def cli(self, df, *extra):
        return subprocess.run([sys.executable, str(SCRIPT), "kappa", self.ruta(df), "--parte", "Parte",
                               "--evaluador", "Evaluador", "--resultado", "Resultado", "--estandar", "Estandar",
                               *extra], capture_output=True, text=True)

    def test_hand_value_with_trial_column(self):
        res = self.correr(tabla(FILAS))
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 0.5, places=4)

    def test_result_does_not_depend_on_row_order(self):
        for semilla in range(20):
            filas = FILAS[:]
            random.Random(semilla).shuffle(filas)
            res = self.correr(tabla(filas))
            self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 0.5, places=4, msg=semilla)

    def test_without_trial_column_order_changes_the_result(self):
        # Wrong rating first for part 2: hand value 0.4667 (see the docstring).
        orden = [(1, 1, "G"), (1, 2, "G"), (2, 2, "B"), (2, 1, "G"), (3, 1, "B"), (3, 2, "G"),
                 (4, 1, "B"), (4, 2, "B")]
        res = self.correr(tabla(orden), ensayo=None)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 0.4667, places=4)
        # The same ratings with their trial numbers give 0.5.
        self.assertAlmostEqual(self.correr(tabla(orden))["todos_vs_estandar"]["kappa_fleiss"], 0.5, places=4)

    def test_warning_only_without_trial_column(self):
        sin = self.cli(tabla(FILAS))
        self.assertIn("No se dio --ensayo", sin.stderr)
        self.assertIn("aviso_ensayo", sin.stdout)  # also in the output, not only in stderr
        con = self.cli(tabla(FILAS), "--ensayo", "Ensayo")
        self.assertEqual(con.returncode, 0, con.stderr)
        self.assertNotIn("No se dio --ensayo", con.stderr + con.stdout)
        self.assertNotIn("aviso_ensayo", con.stdout)

    def test_no_warning_with_one_trial_per_part(self):
        uno = tabla([f for f in FILAS if f[1] == 1])
        self.assertNotIn("No se dio --ensayo", self.cli(uno).stderr)

    def test_repeated_trial_is_an_error(self):
        df = tabla(FILAS)
        df.loc[5, "Ensayo"] = 1  # appraiser X now has trial 1 twice on part 2 (file rows 3 and 7)
        r = self.cli(df, "--ensayo", "Ensayo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("repite el mismo número de ensayo", r.stderr)
        self.assertIn("parte 2, evaluador X, ensayo 1", r.stderr)
        self.assertIn("filas del archivo: 3, 7", r.stderr)

    def test_different_trial_numbers_between_parts_is_an_error(self):
        df = tabla(FILAS)
        df.loc[7, "Ensayo"] = 3  # part 4 has trials 1 and 3, the rest 1 and 2
        r = self.cli(df, "--ensayo", "Ensayo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mismos números de ensayo", r.stderr)

    def test_blank_trial_is_ignored_and_reported(self):
        df = tabla(FILAS)
        df.loc[7, "Ensayo"] = None
        r = self.cli(df, "--ensayo", "Ensayo")
        self.assertNotEqual(r.returncode, 0)  # the study becomes unbalanced
        self.assertIn("balanceado", r.stderr)
        self.assertIn("vacío", r.stderr)

    def test_missing_column(self):
        r = self.cli(tabla(FILAS), "--ensayo", "NoExiste")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no existe la columna 'NoExiste'", r.stderr)

    def test_trial_labels_one_and_one_point_zero_are_the_same(self):
        df = tabla(FILAS)
        df["Ensayo"] = df["Ensayo"].astype(float)
        df.loc[0, "Ensayo"] = 1
        res = self.correr(df)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 0.5, places=4)


if __name__ == "__main__":
    unittest.main()
