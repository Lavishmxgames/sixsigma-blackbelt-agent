"""Tests for the ignored rows in the output of every command, and the thousands separator warning (issue #45).

Row numbers are file rows: row 1 is the header, the first data row is row 2. All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class FilasIgnoradas(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, comando: str, texto: str, *args: str) -> tuple[dict, str]:
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), comando, str(ruta), *args, "--json"],
                           capture_output=True, text=True, check=True)
        return json.loads(p.stdout), p.stderr

    def test_sin_filas_ignoradas_dice_cero(self):
        res, _ = self.correr("resumen", "x\n1\n2\n3\n", "--col", "x")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 0)
        self.assertEqual(res["filas_ignoradas"]["detalle"], [])
        self.assertNotIn("avisos_lectura", res)

    def test_resumen_lista_fila_y_valor(self):
        # Rows: 1 header, 2 = "10", 3 = "50 pzas", 4 = "inf", 5 = blank, 6 = "12". The mean of 10 and 12 is 11.
        res, _ = self.correr("resumen", "x,y\n10,1\n50 pzas,2\ninf,3\n,4\n12,5\n", "--col", "x")
        self.assertEqual(res["n"], 2)
        self.assertAlmostEqual(res["media"], 11.0)
        f = res["filas_ignoradas"]
        self.assertEqual(f["cantidad"], 3)
        self.assertEqual([(d["fila"], d["valor"]) for d in f["detalle"]], [(3, "50 pzas"), (4, "inf"), (5, None)])
        self.assertTrue(all(d["columna"] == "x" for d in f["detalle"]))

    def test_capacidad_con_subgrupos(self):
        res, _ = self.correr("capacidad", "g,x\nA,10.0\nA,10.2\nA,n/d\nB,9.8\nB,9.9\nB,10.1\n",
                             "--col", "x", "--lie", "9", "--lse", "11", "--subgrupo", "g")
        self.assertEqual([(d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]], [(4, "n/d")])

    def test_anova_y_prueba_t_no_repiten_la_fila(self):
        texto = "g,x\nA,1\nA,2\nA,3\nB,4\nB,x\nB,5\nB,6\n"
        for comando, extra in (("anova", ["--col", "x", "--grupo", "g"]), ("prueba-t", ["--col", "x", "--grupo", "g"])):
            res, _ = self.correr(comando, texto, *extra)
            self.assertEqual([(d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]], [(6, "x")], comando)

    def test_regresion_y_pareada(self):
        res, _ = self.correr("regresion", "x,y\n1,2\n2,4.1\n3,n/d\n4,7.9\n5,10.2\n", "--y", "y", "--x", "x")
        self.assertEqual([(d["columna"], d["fila"]) for d in res["filas_ignoradas"]["detalle"]], [("y", 4)])
        res, _ = self.correr("pareada", "a,b\n1,2\n2,3.5\n3,4\n4,x\n5,7\n6,8\n7,8.5\n", "--antes", "a", "--despues", "b")
        self.assertEqual([(d["columna"], d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]],
                         [("b", 5, "x")])

    def test_el_detalle_se_limita_y_la_cantidad_no(self):
        filas = "".join(f"n/d,{i}\n" for i in range(60)) + "1,0\n2,0\n3,0\n"
        res, _ = self.correr("resumen", "x,y\n" + filas, "--col", "x")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 60)
        self.assertEqual(len(res["filas_ignoradas"]["detalle"]), 50)
        self.assertIn("detalle_truncado", res["filas_ignoradas"])

    def test_separador_de_miles_con_punto_y_coma(self):
        # "1.200" is read as 1.2: it is warned about, with the file rows (3) and no values.
        res, err = self.correr("resumen", "x;y\n10,1;1\n1.200;2\n9,8;3\n10,2;4\n", "--col", "x")
        self.assertAlmostEqual(res["minimo"], 1.2)
        self.assertEqual(len(res["avisos_lectura"]), 1)
        self.assertIn("separador de miles", res["avisos_lectura"][0])
        self.assertIn("filas 3", res["avisos_lectura"][0])
        self.assertIn("separador de miles", err)

    def test_miles_con_decimal_queda_como_texto_ignorado(self):
        res, _ = self.correr("resumen", "x;y\n10,1;1\n1.234,5;2\n9,8;3\n10,2;4\n", "--col", "x")
        self.assertEqual(res["n"], 3)
        self.assertEqual([(d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]], [(3, "1.234,5")])
        self.assertEqual(len(res["avisos_lectura"]), 1)

    def test_decimales_normales_con_punto_y_coma_no_avisan(self):
        res, _ = self.correr("resumen", "x;y\n10,1;1\n12,25;2\n9,8;3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)


if __name__ == "__main__":
    unittest.main()
