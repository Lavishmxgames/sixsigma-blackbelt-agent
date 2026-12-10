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
                           capture_output=True, encoding="utf-8", check=True)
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

    def test_lineas_vacias_no_desplazan_el_numero_de_fila(self):
        # File rows: 1 header, 2 = 10, 3 = 11, 4 = blank line, 5 = 12, 6 = "n/d", 7 = 13.
        for sep, texto in (("coma", "x\n10\n11\n\n12\nn/d\n13\n"), ("punto y coma", "x;y\n10;1\n11;2\n\n12;3\nn/d;4\n13;5\n")):
            res, _ = self.correr("resumen", texto, "--col", "x")
            self.assertEqual([(d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]], [(6, "n/d")], sep)
            self.assertEqual(res["n"], 4)

    def test_el_detalle_se_ordena_por_numero_de_fila(self):
        # Rows 4 and 12 are bad: numeric order is 4 then 12, text order would put 12 first.
        filas = ["x"] + [("n/d" if i in (4, 12) else str(i)) for i in range(2, 20)]
        res, _ = self.correr("resumen", "\n".join(filas) + "\n", "--col", "x")
        self.assertEqual([d["fila"] for d in res["filas_ignoradas"]["detalle"]], [4, 12])

    def test_kappa_chi2_y_pareto_cuentan_las_celdas_vacias(self):
        # chi2: row 4 has an empty cell. pareto: row 3 has an empty category. kappa always stops when a row is
        # ignored (the study is no longer balanced), so its error must name the file rows.
        ruta = Path(self.dir.name) / "k.csv"
        ruta.write_text("p,e,r\n1,A,ok\n1,B,ok\n2,A,\n2,B,mal\n3,A,ok\n3,B,ok\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "kappa", str(ruta), "--parte", "p", "--evaluador", "e",
                            "--resultado", "r", "--json"], capture_output=True, encoding="utf-8")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Se ignoraron 1 filas", p.stderr)
        self.assertIn("filas del archivo: 4", p.stderr)
        res, _ = self.correr("chi2", "a,b\nx,u\nx,v\ny,\ny,v\nx,u\ny,u\n", "--fila", "a", "--columna", "b")
        self.assertEqual([(d["columna"], d["fila"]) for d in res["filas_ignoradas"]["detalle"]], [("b", 4)])
        res, _ = self.correr("pareto", "c,q\nA,1\n,2\nB,3\n", "--categoria", "c")
        self.assertEqual([(d["columna"], d["fila"]) for d in res["filas_ignoradas"]["detalle"]], [("c", 3)])

    def test_aviso_de_miles_solo_de_columnas_usadas_y_sin_ceros(self):
        # "0.125" cannot be a thousands number, and the column y is not used by the command.
        res, _ = self.correr("resumen", "x;y\n0.125;1.200\n0,5;2.300\n0,7;3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)
        res, _ = self.correr("resumen", "x;y\n0,1;1.200\n0,5;2.300\n0,7;3\n", "--col", "y")
        self.assertIn("avisos_lectura", res)

    def test_valor_largo_se_recorta(self):
        res, _ = self.correr("resumen", "x,y\n" + "z" * 100 + ",1\n1,2\n2,3\n3,4\n", "--col", "x")
        valor = res["filas_ignoradas"]["detalle"][0]["valor"]
        self.assertEqual(valor, "z" * 40 + "...")

    def test_ceros_a_la_izquierda_de_una_columna_de_ids_no_cambian_los_numeros(self):
        # An id column "001", "002" is read, and the measurements next to it are not affected.
        res, _ = self.correr("resumen", "id;x\n001;1,5\n002;2,5\n003;3,5\n", "--col", "x")
        self.assertAlmostEqual(res["media"], 2.5)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 0)

    def test_decimales_normales_con_punto_y_coma_no_avisan(self):
        res, _ = self.correr("resumen", "x;y\n10,1;1\n12,25;2\n9,8;3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)

    def test_grupo_vacio_se_reporta_en_anova_y_prueba_t(self):
        # Rows 4 and 8 have no group: 5 values are used and both rows are listed.
        texto = "Y,G\n1,a\n2,a\n3,\n4,b\n5,b\n6,b\n7,\n"
        for comando, extra in (("anova", ()), ("prueba-t", ())):
            res, _ = self.correr(comando, texto, "--col", "Y", "--grupo", "G", *extra)
            filas = sorted(d["fila"] for d in res["filas_ignoradas"]["detalle"])
            self.assertEqual(filas, [4, 8], comando)
            self.assertEqual(res["filas_ignoradas"]["cantidad"], 2, comando)

    def test_subgrupo_vacio_se_reporta_en_capacidad(self):
        texto = "Y,S\n10,1\n11,1\n12,\n10,2\n11,2\n13,2\n"
        res, _ = self.correr("capacidad", texto, "--col", "Y", "--subgrupo", "S", "--lie", "5", "--lse", "20")
        self.assertEqual([d["fila"] for d in res["filas_ignoradas"]["detalle"]], [4])

    def test_na_y_null_literales_se_reportan_y_no_se_confunden_con_lineas_vacias(self):
        # Rows 3 (NA) and 5 (null) are ignored; row 4 is a real blank line and is not a row.
        res, _ = self.correr("resumen", "Y\n1\nNA\n\nnull\n3\n", "--col", "Y")
        self.assertEqual(res["n"], 2)
        self.assertEqual(sorted(d["fila"] for d in res["filas_ignoradas"]["detalle"]), [3, 5])

    def test_fila_na_na_en_archivo_de_varias_columnas_se_reporta(self):
        res, _ = self.correr("resumen", "Y,Z\n1,2\nNA,NA\n3,4\n", "--col", "Y")
        self.assertEqual(res["n"], 2)
        self.assertEqual([d["fila"] for d in res["filas_ignoradas"]["detalle"]], [3])


if __name__ == "__main__":
    unittest.main()
