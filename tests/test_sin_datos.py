"""No result without data (issues #147 and #148). All data is invented.

With no number in the column, `carta-imr` said the process was stable and `prueba-t` printed
"p=nan ≥ 0.05: no se rechaza H0". With constant data the same text read like a conclusion.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto, comando, *args):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), comando, str(ruta), *args],
                              capture_output=True, encoding="utf-8")

    def assert_error(self, proceso, mensaje):
        self.assertNotEqual(proceso.returncode, 0)
        self.assertIn(mensaje, proceso.stderr)
        self.assertNotIn("Traceback", proceso.stderr)
        self.assertNotIn("Warning", proceso.stderr)
        self.assertEqual(proceso.stdout.strip(), "")


class SinDatos(Base):
    COMANDOS = (("capacidad", "--lie", "1", "--lse", "9"), ("carta-imr",),
                ("prueba-t", "--objetivo", "5"))

    def test_no_number_or_only_one(self):
        for texto, n in (("x\nn/d\n0:05\nn/d\n", 0), ("x\n5\nn/d\n", 1)):
            for comando, *args in self.COMANDOS:
                with self.subTest(comando=comando, numeros=n):
                    self.assert_error(self.correr(texto, comando, "--col", "x", *args), f"tiene {n} número(s)")

    def test_description_and_normality_without_numbers(self):
        for comando in ("resumen", "normalidad"):
            with self.subTest(comando):
                self.assert_error(self.correr("x\nn/d\nn/d\n", comando, "--col", "x"), "tiene 0 número(s)")

    def test_paired_without_two_pairs(self):
        for texto, n in (("a,b\nn/d,1\n2,n/d\n", 0), ("a,b\n1,2\n3,n/d\n", 1)):
            with self.subTest(pares=n):
                p = self.correr(texto, "pareada", "--antes", "a", "--despues", "b")
                self.assert_error(p, f"hay {n} par(es)")


class SinVariacion(Base):
    def test_one_sample_with_constant_data(self):
        p = self.correr("x\n" + "5\n" * 8, "prueba-t", "--col", "x", "--objetivo", "5")
        self.assert_error(p, "no hay variación")

    def test_paired_with_constant_differences(self):
        casos = {"cero": [(i, i) for i in range(1, 9)],
                 "constante": [(i, i + 4) for i in range(1, 9)],
                 "constante con decimales": [(f"{i}.0", f"{i}.1") for i in range(1, 9)]}
        for nombre, pares in casos.items():
            with self.subTest(nombre):
                texto = "a,b\n" + "".join(f"{x},{y}\n" for x, y in pares)
                self.assert_error(self.correr(texto, "pareada", "--antes", "a", "--despues", "b"), "no hay variación")

    def test_constant_data_gives_no_capability_and_no_chart(self):
        for valor in ("5", "10.1", "0.1"):
            texto = "x\n" + f"{valor}\n" * 30
            for comando, *args in (("capacidad", "--lie", "1", "--lse", "19"), ("carta-imr",)):
                with self.subTest(valor=valor, comando=comando):
                    self.assert_error(self.correr(texto, comando, "--col", "x", *args), "no hay variación en 'x'")

    def test_subgroups_that_do_not_vary_inside(self):
        texto = "x,g\n" + "".join(f"10.{s},{s}\n" * 3 for s in range(1, 8))
        p = self.correr(texto, "capacidad", "--col", "x", "--lie", "9", "--lse", "11", "--subgrupo", "g")
        self.assert_error(p, "dentro de los subgrupos")

    def test_box_cox_with_subgroups_that_do_not_vary_inside(self):
        # With 6 repeats the mean of identical values is not exact and the within sigma is rounding noise
        texto = "x,g\n" + "".join(f"{v},{i}\n" * 6 for i, v in enumerate((10.1, 10.2, 10.3, 10.7, 9.9, 10.4)))
        for extra in ((), ("--lambda", "0"), ("--lambda", "2"), ("--lambda-metodo", "minitab")):
            with self.subTest(extra=extra):
                p = self.correr(texto, "capacidad", "--col", "x", "--lie", "9", "--lse", "11", "--subgrupo", "g",
                                "--transformacion", "box-cox", *extra)
                self.assertNotEqual(p.returncode, 0, p.stdout)
                self.assertIn("subgrupos", p.stderr)
                self.assertNotIn("Traceback", p.stderr)
                self.assertEqual(p.stdout.strip(), "")

    def test_group_values_that_differ_only_by_rounding(self):
        # Trials that differ by the smallest step a float can hold at this size, as whole numbers so every
        # pandas version reads them exactly
        texto = "x,g\n" + "9000000000000000,a\n" * 5 + "9000000000000002,b\n" * 5
        for comando in ("prueba-t", "anova"):
            with self.subTest(comando):
                self.assert_error(self.correr(texto, comando, "--col", "x", "--grupo", "g"), "son iguales")

    def test_small_differences_on_a_large_offset_still_calculate(self):
        texto = "x\n" + "".join(f"{1000000000000 + v}\n" for v in (1, 2, 3, 1, 2, 3))
        self.assertEqual(self.correr(texto, "carta-imr", "--col", "x").returncode, 0)

    def test_two_different_values_are_enough(self):
        p = self.correr("x\n5\n6\n", "prueba-t", "--col", "x", "--objetivo", "5")
        self.assertEqual(p.returncode, 0, p.stderr)


if __name__ == "__main__":
    unittest.main()
