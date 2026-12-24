"""Tests for herramientas/cobertura_pruebas.py and the hypothesis test log template (issue #173).

Every file here is invented and lives in a temporary folder or in the repository.
"""
import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "cobertura_pruebas.py"
PLANTILLA = RAIZ / "plantillas" / "registro-pruebas-hipotesis.csv"
GUIA = RAIZ / "plantillas" / "registro-pruebas-hipotesis.md"
CARPETA = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"
ENTREGABLES = CARPETA / "entregables"
spec = importlib.util.spec_from_file_location("cobertura_pruebas", SCRIPT)
cob = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cob)

COLUMNAS = ["Número", "Causa del AMEF (X)", "Y", "H0", "H1", "Alfa", "Prueba elegida", "Por qué esta prueba",
            "Comando", "n", "Supuestos revisados", "Valor p", "Conclusión", "Acción en el AMEF"]


def prueba(causa, p="0.01", conclusion="Se rechaza H0", accion="Controlar la causa", numero="1"):
    f = dict.fromkeys(COLUMNAS, "")
    f.update({"Número": numero, "Causa del AMEF (X)": causa, "Valor p": p, "Conclusión": conclusion,
              "Acción en el AMEF": accion})
    return f


class Casos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def amef(self, causas, columna="Causa"):
        ruta = self.dir / "amef.csv"
        with ruta.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Paso", columna])
            for c in causas:
                w.writerow(["1", c])
        return str(ruta)

    def registro(self, filas, columnas=COLUMNAS):
        ruta = self.dir / "registro.csv"
        with ruta.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=columnas, extrasaction="ignore")
            w.writeheader()
            w.writerows(filas)
        return str(ruta)

    def calcular(self, causas, filas, minimo=50.0):
        return cob.calcular(self.amef(causas), self.registro(filas), minimo)


class Cobertura(Casos):
    def test_exactly_the_minimum_passes_and_below_it_fails(self):
        r = self.calcular(["A", "B", "C", "D"], [prueba("A"), prueba("B", numero="2")])
        self.assertEqual((r["causas_con_prueba"], r["cobertura_pct"], r["veredicto"]), (2, 50.0, "CUMPLE"))
        r = self.calcular(["A", "B", "C", "D"], [prueba("A")])
        self.assertEqual(r["cobertura_pct"], 25.0)
        self.assertTrue(r["veredicto"].startswith("NO CUMPLE: faltan 1 causas"))

    def test_an_odd_number_of_causes_rounds_the_requirement_up(self):
        r = self.calcular(["A", "B", "C"], [prueba("A")])
        self.assertEqual(r["causas_requeridas"], 2)
        self.assertTrue(r["veredicto"].startswith("NO CUMPLE"))
        r = self.calcular(["A", "B", "C"], [prueba("A"), prueba("B", numero="2")])
        self.assertEqual(r["veredicto"], "CUMPLE")

    def test_several_tests_of_one_cause_count_once(self):
        r = self.calcular(["A", "B"], [prueba("A"), prueba("A", numero="2"), prueba("A", numero="3")])
        self.assertEqual(r["causas_con_prueba"], 1)
        self.assertEqual(r["pruebas_por_causa"], {"A": ["1", "2", "3"]})

    def test_the_same_cause_written_differently_matches(self):
        r = self.calcular(["Temperatura del molde"], [prueba("  temperatura   DEL molde ")])
        self.assertEqual(r["causas_con_prueba"], 1)

    def test_a_cause_repeated_in_the_amef_counts_once(self):
        r = self.calcular(["A", "A", "B"], [prueba("A")])
        self.assertEqual(r["causas_en_el_amef"], 2)

    def test_a_blank_cause_cell_in_the_amef_is_not_a_cause(self):
        r = self.calcular(["A", "", "B"], [prueba("A")])
        self.assertEqual(r["causas_en_el_amef"], 2)

    def test_a_test_without_the_action_does_not_count_and_is_listed(self):
        r = self.calcular(["A", "B"], [prueba("A", accion=""), prueba("B", numero="2")])
        self.assertEqual(r["causas_con_prueba"], 1)
        self.assertEqual(r["pruebas_incompletas"], [{"prueba": "1", "causa": "A", "falta": "Acción en el AMEF"}])

    def test_a_p_value_that_is_not_a_probability_does_not_count(self):
        for p in ("", "abc", "1.5", "-0.1", "nan", "inf", "<0", "<", "<1.5", "<abc"):
            with self.subTest(p=p):
                r = self.calcular(["A"], [prueba("A", p=p)])
                self.assertEqual(r["causas_con_prueba"], 0)
                self.assertIn("Valor p entre 0 y 1", r["pruebas_incompletas"][0]["falta"])

    def test_p_values_in_scientific_notation_and_with_a_decimal_comma_count(self):
        r = self.calcular(["A", "B"], [prueba("A", p="4.065e-28"), prueba("B", p="0,0123", numero="2")])
        self.assertEqual(r["causas_con_prueba"], 2)

    def test_a_bound_such_as_less_than_0_001_counts(self):
        for p in ("<0.001", "< 0.001", "<0,001", "<1"):
            with self.subTest(p=p):
                r = self.calcular(["A"], [prueba("A", p=p)])
                self.assertEqual(r["causas_con_prueba"], 1)

    def test_a_p_value_of_zero_or_one_counts(self):
        r = self.calcular(["A", "B"], [prueba("A", p="0"), prueba("B", p="1", numero="2")])
        self.assertEqual(r["causas_con_prueba"], 2)

    def test_a_test_of_a_cause_outside_the_amef_does_not_count_and_is_listed(self):
        r = self.calcular(["A", "B"], [prueba("Z")])
        self.assertEqual(r["causas_con_prueba"], 0)
        self.assertEqual(r["pruebas_con_causa_fuera_del_amef"], [{"prueba": "1", "causa": "Z"}])

    def test_a_row_without_a_cause_is_listed_and_a_blank_row_is_skipped(self):
        r = self.calcular(["A"], [prueba(""), dict.fromkeys(COLUMNAS, "")])
        self.assertEqual(r["causas_con_prueba"], 0)
        self.assertEqual(len(r["pruebas_incompletas"]), 1)

    def test_causes_without_a_test_are_listed_in_the_amef_order(self):
        r = self.calcular(["C", "A", "B"], [prueba("A")])
        self.assertEqual(r["causas_sin_prueba"], ["C", "B"])

    def test_a_different_minimum_changes_the_verdict(self):
        filas = [prueba("A")]
        self.assertTrue(self.calcular(["A", "B", "C", "D"], filas, 25.0)["veredicto"] == "CUMPLE")
        self.assertTrue(self.calcular(["A", "B", "C", "D"], filas, 30.0)["veredicto"].startswith("NO CUMPLE"))


ENC = ",".join(COLUMNAS) + "\n"


class Errores(Casos):
    def escribir(self, nombre, texto):
        ruta = self.dir / nombre
        ruta.write_text(texto, encoding="utf-8")
        return str(ruta)

    def test_an_unquoted_comma_in_a_text_names_the_row_and_gives_no_traceback(self):
        registro = self.escribir("coma.csv", ENC + "1,A,Y,H0,H1,0.05,t,porque,cmd,10,ok,0.01,Se rechaza H0, hay efecto,Controlar\n")
        with self.assertRaises(SystemExit) as e:
            cob.calcular(self.amef(["A"]), registro, 50)
        mensaje = str(e.exception)
        self.assertIn("más campos que el encabezado", mensaje)
        self.assertIn("línea 2", mensaje)
        self.assertIn("comillas", mensaje)

    def test_the_same_text_with_quotes_is_read_and_counts(self):
        registro = self.escribir("comillas.csv", ENC + '1,A,Y,H0,H1,0.05,t,porque,cmd,10,ok,0.01,"Se rechaza H0, hay efecto",Controlar\n')
        r = cob.calcular(self.amef(["A"]), registro, 50)
        self.assertEqual(r["causas_con_prueba"], 1)

    def test_a_quoted_text_with_a_line_break_is_one_row(self):
        registro = self.escribir("salto.csv", ENC + '1,A,Y,H0,H1,0.05,t,"porque\nsegunda línea",cmd,10,ok,0.01,Se rechaza H0,Controlar\n')
        r = cob.calcular(self.amef(["A"]), registro, 50)
        self.assertEqual(r["causas_con_prueba"], 1)

    def test_a_row_with_fewer_fields_than_the_header_is_incomplete_and_not_a_crash(self):
        registro = self.escribir("corta.csv", ENC + "1,A,Y\n")
        r = cob.calcular(self.amef(["A"]), registro, 50)
        self.assertEqual(r["causas_con_prueba"], 0)

    def test_the_command_line_shows_the_error_for_an_unquoted_comma_and_no_traceback(self):
        registro = self.escribir("coma.csv", ENC + "1,A,Y,H0,H1,0.05,t,x,c,10,ok,0.01,a, b,c\n")
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), self.amef(["A"]), registro], capture_output=True,
                           encoding="utf-8")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("más campos que el encabezado", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_an_amef_without_causes_gives_no_verdict(self):
        with self.assertRaises(SystemExit) as e:
            self.calcular([], [prueba("A")])
        self.assertIn("no tiene causas", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            self.calcular(["", " "], [prueba("A")])
        self.assertIn("no tiene causas", str(e.exception))

    def test_a_missing_column_names_the_column(self):
        with self.assertRaises(SystemExit) as e:
            cob.calcular(self.amef(["A"], columna="Otra"), self.registro([prueba("A")]), 50)
        self.assertIn("'Causa'", str(e.exception))
        with self.assertRaises(SystemExit) as e:
            cob.calcular(self.amef(["A"]), self.registro([prueba("A")], columnas=COLUMNAS[:11]), 50)
        self.assertIn("Valor p", str(e.exception))

    def test_a_missing_or_empty_file_is_a_clear_error(self):
        with self.assertRaises(SystemExit) as e:
            cob.calcular(str(self.dir / "no-existe.csv"), self.registro([]), 50)
        self.assertIn("no existe el archivo", str(e.exception))
        vacio = self.dir / "vacio.csv"
        vacio.write_text("", encoding="utf-8")
        with self.assertRaises(SystemExit) as e:
            cob.calcular(self.amef(["A"]), str(vacio), 50)
        self.assertIn("está vacío", str(e.exception))

    def test_a_file_that_is_not_utf8_is_a_clear_error(self):
        malo = self.dir / "latin.csv"
        malo.write_bytes("Causa\nTemperatura mínima\n".encode("latin-1"))
        with self.assertRaises(SystemExit) as e:
            cob.calcular(str(malo), self.registro([]), 50)
        self.assertIn("UTF-8", str(e.exception))

    def test_a_minimum_out_of_range_is_rejected(self):
        for m in (0, -5, 101):
            with self.subTest(minimo=m):
                with self.assertRaises(SystemExit):
                    self.calcular(["A"], [prueba("A")], m)

    def test_an_amef_saved_with_a_bom_is_read(self):
        ruta = self.dir / "bom.csv"
        ruta.write_text("Causa\nA\n", encoding="utf-8-sig")
        r = cob.calcular(str(ruta), self.registro([prueba("A")]), 50)
        self.assertEqual(r["causas_con_prueba"], 1)


class Linea(Casos):
    def correr(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, encoding="utf-8")

    def test_the_command_line_prints_the_verdict_and_json(self):
        a, r = self.amef(["A", "B"]), self.registro([prueba("A")])
        texto = self.correr(a, r)
        self.assertEqual(texto.returncode, 0, texto.stderr)
        self.assertIn("Veredicto: CUMPLE", texto.stdout)
        self.assertIn("Causas sin prueba: B", texto.stdout)
        datos = json.loads(self.correr(a, r, "--json").stdout)
        self.assertEqual(datos["cobertura_pct"], 50.0)

    def test_an_error_exits_with_a_message_and_a_nonzero_code(self):
        p = self.correr(str(self.dir / "no-existe.csv"), str(self.dir / "x.csv"))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Error:", p.stderr)


class Plantilla(unittest.TestCase):
    def test_the_template_has_the_columns_the_script_reads(self):
        with PLANTILLA.open(encoding="utf-8-sig") as fh:
            columnas = next(csv.reader(fh))
        self.assertEqual(columnas, COLUMNAS)

    def test_the_template_and_the_example_log_carry_the_bom_so_spanish_excel_shows_the_accents(self):
        for ruta in (PLANTILLA, ENTREGABLES / "a2-registro-pruebas-hipotesis.csv"):
            if ruta.is_file():
                with self.subTest(archivo=ruta.name):
                    self.assertTrue(ruta.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_the_naming_table_lists_the_amef_and_the_log(self):
        t = (RAIZ / "proyectos" / "README.md").read_text(encoding="utf-8")
        self.assertIn("| `fmea.csv` | `a1-amef.csv` |", t)
        self.assertIn("| `registro-pruebas-hipotesis.csv` | `a2-registro-pruebas-hipotesis.csv` |", t)

    def test_the_empty_template_gives_zero_coverage_with_an_example_amef(self):
        amef = ENTREGABLES / "a1-amef.csv"
        if not amef.is_file():
            self.skipTest("the practice export removes the example")
        r = cob.calcular(str(amef), str(PLANTILLA), 50)
        self.assertEqual(r["causas_con_prueba"], 0)
        self.assertTrue(r["veredicto"].startswith("NO CUMPLE"))

    def test_the_guide_explains_the_command_and_what_counts(self):
        t = GUIA.read_text(encoding="utf-8")
        self.assertIn("python herramientas/cobertura_pruebas.py", t)
        self.assertIn("al menos el 50 %", t)
        self.assertIn("Una prueba sin acción no cuenta", t)

    def test_the_50_percent_rule_is_marked_to_confirm_until_the_program_confirms_it(self):
        # Remove this test in the same change that confirms P2 with the official document
        for ruta in (GUIA, RAIZ / "plantillas" / "lista-entregables.md"):
            with self.subTest(archivo=ruta.name):
                self.assertIn("por confirmar", ruta.read_text(encoding="utf-8"))

    def test_the_tollgate_skill_and_the_guide_mention_the_check(self):
        skill = (RAIZ / ".claude" / "skills" / "revision-tollgate" / "SKILL.md").read_text(encoding="utf-8")
        guia = (RAIZ / "conocimiento" / "guia-herramientas-estadisticas.md").read_text(encoding="utf-8")
        self.assertIn("herramientas/cobertura_pruebas.py", skill)
        self.assertIn("herramientas/cobertura_pruebas.py", guia)


@unittest.skipUnless((ENTREGABLES / "a1-amef.csv").is_file(), "the practice export removes the example")
class Ejemplo(unittest.TestCase):
    def test_the_example_covers_two_of_four_causes_and_passes_at_exactly_the_minimum(self):
        r = cob.calcular(str(ENTREGABLES / "a1-amef.csv"), str(ENTREGABLES / "a2-registro-pruebas-hipotesis.csv"), 50)
        self.assertEqual((r["causas_en_el_amef"], r["causas_con_prueba"], r["veredicto"]), (4, 2, "CUMPLE"))
        self.assertEqual(r["causas_sin_prueba"], ["Índice de fluidez del lote de resina",
                                                  "Arranques después de paro sin purga"])
        self.assertEqual(r["pruebas_incompletas"] + r["pruebas_con_causa_fuera_del_amef"], [])

    def test_the_rpn_of_the_amef_is_severity_times_occurrence_times_detection(self):
        with (ENTREGABLES / "a1-amef.csv").open(encoding="utf-8") as fh:
            for f in csv.DictReader(fh):
                with self.subTest(causa=f["Causa"]):
                    self.assertEqual(int(f["RPN"]), int(f["Severidad (1-10)"]) * int(f["Ocurrencia (1-10)"])
                                     * int(f["Detección (1-10)"]))
                    self.assertEqual(int(f["RPN nuevo"]), int(f["S nueva"]) * int(f["O nueva"]) * int(f["D nueva"]))
                    self.assertLess(int(f["RPN nuevo"]), int(f["RPN"]))

    def test_the_p_values_of_the_log_are_the_ones_the_script_gives(self):
        datos = str(CARPETA / "datos" / "estratificado.csv")
        stats = RAIZ / "herramientas" / "sixsigma_stats.py"
        run = lambda *a: json.loads(subprocess.run([sys.executable, "-I", str(stats), *a, "--json"],
                                                   capture_output=True, encoding="utf-8", cwd=RAIZ).stdout)
        regresion = run("regresion", datos, "--y", "Peso_g", "--x", "TempMolde_C")
        mw = run("mann-whitney", datos, "--col", "Peso_g", "--grupo", "Turno")
        with (ENTREGABLES / "a2-registro-pruebas-hipotesis.csv").open(encoding="utf-8") as fh:
            filas = list(csv.DictReader(fh))
        self.assertAlmostEqual(float(filas[0]["Valor p"]), regresion["coeficientes"][1]["p"], delta=1e-37)
        self.assertEqual(float(filas[1]["Valor p"]), mw["p"] if "p" in mw else mw["estadistico"]["p"])

    def test_the_example_matches_the_verified_causes_of_the_final_report(self):
        reporte = (ENTREGABLES / "c3-reporte-final.md").read_text(encoding="utf-8")
        with (ENTREGABLES / "a1-amef.csv").open(encoding="utf-8") as fh:
            for f in csv.DictReader(fh):
                with self.subTest(causa=f["Causa"]):
                    self.assertIn(f["Causa"], reporte)


if __name__ == "__main__":
    unittest.main()
