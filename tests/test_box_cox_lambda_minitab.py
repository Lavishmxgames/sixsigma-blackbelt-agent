"""Tests for --lambda-metodo minitab (Box-Cox lambda chosen as Minitab documents).

The expected values come from an independent implementation written here from the Minitab page
"Methods and formulas for Box-Cox Transformation": Z = (Y^l - 1) / (l G^(l-1)), Z = G ln Y for l = 0,
sigma = pooled standard deviation (subgroups) or average moving range / 1.128 (individuals), a plain
grid search over [-5, 5], and a rounded value from {2, 0.5, 0, -0.5, -1} when it falls inside the
interval ln sigma <= ln sigma_min + chi2(0.95, 1) / (2 n). It does not import the functions under test.
All data are invented.
"""
import math
import subprocess
import sys
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sixsigma_stats as ss  # noqa: E402
from test_capacidad_no_normal import ConCsv  # noqa: E402

CHI2_95_1GL = 3.841458820694124  # published table: 3.841
COMUNES = (2.0, 0.5, 0.0, -0.5, -1.0)


def z_minitab(y, lam):
    g = math.exp(sum(math.log(v) for v in y) / len(y))
    if lam == 0:
        return [g * math.log(v) for v in y]
    return [(v ** lam - 1) / (lam * g ** (lam - 1)) for v in y]


def sigma_agrupada(z, grupos):
    por = {}
    for v, k in zip(z, grupos):
        por.setdefault(k, []).append(v)
    ss_ = sum(sum((t - sum(g) / len(g)) ** 2 for t in g) for g in por.values())
    gl = sum(len(g) - 1 for g in por.values())
    return math.sqrt(ss_ / gl)


def sigma_individuales(z):
    return sum(abs(b - a) for a, b in zip(z, z[1:])) / (len(z) - 1) / 1.128


def metodo_minitab(y, grupos=None):
    """Optimal lambda by grid search (step 0.005), the CI limits and the rounded value."""
    sig = (lambda z: sigma_agrupada(z, grupos)) if grupos is not None else sigma_individuales
    rejilla = [round(-5 + i * 0.005, 4) for i in range(2001)]
    ln_s = [math.log(sig(z_minitab(y, l))) for l in rejilla]
    k = min(range(len(rejilla)), key=ln_s.__getitem__)
    corte = ln_s[k] + CHI2_95_1GL / (2 * len(y))
    dentro = [l for l, v in zip(rejilla, ln_s) if v <= corte]
    bajo, alto = min(dentro), max(dentro)
    cand = [c for c in COMUNES if bajo - 1e-9 <= c <= alto + 1e-9]
    red = min(cand, key=lambda c: abs(c - rejilla[k])) if cand else None
    return rejilla[k], bajo, alto, red


def indices(y, lam, lie, lse, grupos=None):
    """Cp, Cpk, Pp, Ppk from Y^lam as Minitab does (limits swap when lam < 0)."""
    f = (lambda v: v ** lam) if lam != 0 else math.log
    w = [f(v) for v in y]
    lo, hi = f(lie), f(lse)
    if lam < 0:
        lo, hi = hi, lo
    m = sum(w) / len(w)
    s_tot = math.sqrt(sum((v - m) ** 2 for v in w) / (len(w) - 1))
    s_in = sigma_agrupada(w, grupos) if grupos is not None else sigma_individuales(w)
    return ((hi - lo) / (6 * s_in), min(hi - m, m - lo) / (3 * s_in),
            (hi - lo) / (6 * s_tot), min(hi - m, m - lo) / (3 * s_tot))


def datos_con_subgrupos(mu, sigma, tam=5, k=40, semilla=5):
    rng = np.random.default_rng(semilla)
    y = np.round(rng.lognormal(mu, sigma, tam * k), 4)
    return y, np.repeat(np.arange(k), tam)


def capacidad(ruta, **kw):
    base = dict(archivo=ruta, col="Y", lie=None, lse=None, subgrupo=None, transformacion="box-cox",
                percentiles=None, lambda_=None, lambda_metodo="minitab")
    base.update(kw)
    return ss.cmd_capacidad(Namespace(**base))


class LambdaMinitab(ConCsv):
    def csv_grupos(self, y, g):
        ruta = Path(self.dir.name) / "g.csv"
        pd.DataFrame({"Y": y, "Lote": g}).to_csv(ruta, index=False)
        return str(ruta)

    def test_subgroups_rounds_to_value_inside_interval(self):
        y, g = datos_con_subgrupos(1.0, 0.5)
        lam, bajo, alto, red = metodo_minitab(list(y), list(g))
        self.assertIsNotNone(red, "the invented data must have a rounded value inside the interval")
        res = capacidad(self.csv_grupos(y, g), lie=0.8, lse=14.0, subgrupo="Lote")
        self.assertAlmostEqual(res["lambda_optima"], lam, delta=6e-3)
        self.assertEqual(res["lambda_usada"], red)
        self.assertAlmostEqual(res["intervalo_95_lambda"][0], bajo, delta=6e-3)
        self.assertAlmostEqual(res["intervalo_95_lambda"][1], alto, delta=6e-3)
        cp, cpk, pp, ppk = indices(list(y), red, 0.8, 14.0, list(g))
        self.assertAlmostEqual(res["corto_plazo"]["Cp"], cp, delta=1e-3 * cp)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"], cpk, delta=1e-3 * cpk)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], pp, delta=1e-3 * pp)
        self.assertAlmostEqual(res["largo_plazo"]["Ppk"], ppk, delta=1e-3 * ppk)

    def test_output_says_which_method_was_used(self):
        y, g = datos_con_subgrupos(1.0, 0.5)
        ruta = self.csv_grupos(y, g)
        mini = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote")
        self.assertIn("minitab", mini["metodo_lambda"])
        self.assertIn("redondeado", mini["origen_lambda"])
        defecto = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote", lambda_metodo=None)
        self.assertIn("máxima verosimilitud", defecto["metodo_lambda"])
        fijo = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote", lambda_metodo=None, lambda_=0.0)
        self.assertIn("--lambda", fijo["metodo_lambda"])

    def test_default_keeps_maximum_likelihood(self):
        y, g = datos_con_subgrupos(1.0, 0.5)
        ruta = self.csv_grupos(y, g)
        a = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote", lambda_metodo=None)
        b = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote", lambda_metodo="max-verosimilitud")
        self.assertEqual(a["lambda_usada"], b["lambda_usada"])
        self.assertEqual(a["lambda_usada"], a["lambda_optima"])

    def test_individuals_uses_average_moving_range(self):
        y = np.round(np.random.default_rng(11).lognormal(1.0, 0.5, 120), 4)
        lam, bajo, alto, red = metodo_minitab(list(y))
        res = capacidad(self.csv(y), lie=0.8, lse=14.0)
        self.assertAlmostEqual(res["lambda_optima"], lam, delta=6e-3)
        self.assertEqual(res["lambda_usada"], red if red is not None else res["lambda_optima"])
        self.assertAlmostEqual(res["intervalo_95_lambda"][0], bajo, delta=6e-3)
        self.assertAlmostEqual(res["intervalo_95_lambda"][1], alto, delta=6e-3)

    def test_no_rounding_when_no_common_value_inside_interval(self):
        # Cubes of normal values: the optimal lambda is near 1/3, between the common values 0 and 0.5.
        y = np.round(np.random.default_rng(3).normal(5.0, 1.0, 3000) ** 3, 4)
        lam, bajo, alto, red = metodo_minitab(list(y))
        self.assertIsNone(red, f"expected no common value in [{bajo:.3f}, {alto:.3f}]")
        res = capacidad(self.csv(y), lie=float(y.min()) * 0.5, lse=float(y.max()) * 1.5)
        self.assertAlmostEqual(res["lambda_usada"], lam, delta=6e-3)
        self.assertIn("sin redondear", res["origen_lambda"])

    def test_minitab_lambda_differs_from_maximum_likelihood(self):
        # The reason for the option: the two methods give different lambdas on the same data.
        y, g = datos_con_subgrupos(1.0, 0.5)
        ruta = self.csv_grupos(y, g)
        mini = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote")
        ml = capacidad(ruta, lie=0.8, lse=14.0, subgrupo="Lote", lambda_metodo=None)
        self.assertNotEqual(mini["lambda_usada"], ml["lambda_usada"])

    def test_errors_are_clear(self):
        ruta = self.csv(np.round(np.random.default_rng(1).lognormal(1, 0.5, 50), 3))
        with self.assertRaises(SystemExit) as cm:
            capacidad(ruta, lse=15.0, lambda_=0.5)
        self.assertIn("no se combina", str(cm.exception.code))
        with self.assertRaises(SystemExit) as cm:
            capacidad(ruta, lse=15.0, transformacion=None)
        self.assertIn("solo se usa con --transformacion box-cox", str(cm.exception.code))

    def test_from_the_command_line(self):
        y, g = datos_con_subgrupos(1.0, 0.5)
        ruta = self.csv_grupos(y, g)
        sal = subprocess.run([sys.executable, str(SCRIPT), "capacidad", ruta, "--col", "Y", "--lie", "0.8",
                              "--lse", "14", "--subgrupo", "Lote", "--transformacion", "box-cox",
                              "--lambda-metodo", "minitab"], capture_output=True, encoding="utf-8")
        self.assertEqual(sal.returncode, 0, sal.stderr)
        self.assertIn("minitab", sal.stdout)
        mal = subprocess.run([sys.executable, str(SCRIPT), "capacidad", ruta, "--col", "Y", "--lse", "14",
                              "--transformacion", "box-cox", "--lambda-metodo", "otro"],
                             capture_output=True, encoding="utf-8")
        self.assertNotEqual(mal.returncode, 0)


if __name__ == "__main__":
    unittest.main()
