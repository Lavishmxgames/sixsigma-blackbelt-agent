"""Checks for proyectos/ejemplo-plantillas-nuevas (issue #95).

The folder fills the charter, RACI, pilot plan, control plan, savings and final report templates with
invented data, to prove that they chain. These tests keep it honest:

* every relative link in the folder points to a file that exists
* the numbers quoted in the deliverables are the ones the script gives on the data of the folder
* the savings arithmetic is repeated by hand
* every RACI row has exactly one A and at least one R, and nobody has R in every row
* the data files are the same as the ones of ejemplo-dmaic, and Git does not ignore the folder
All data is invented.
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"
ENTREGABLES = CARPETA / "entregables"
DATOS = CARPETA / "datos"
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
ENLACE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def texto(nombre: str) -> str:
    return (ENTREGABLES / nombre).read_text(encoding="utf-8")


def script(*args: str) -> dict:
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args, "--json"], capture_output=True,
                       encoding="utf-8", cwd=RAIZ)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class Estructura(unittest.TestCase):
    def test_the_seven_deliverables_exist(self):
        for nombre in ("d1-charter.md", "d2-raci-comunicacion.md", "i1-plan-de-piloto.md", "c1-plan-de-control.md",
                       "c2-calculo-ahorros.md", "c3-reporte-final.md", "c4-acta-cierre-entrega.md"):
            self.assertTrue((ENTREGABLES / nombre).is_file(), nombre)
        self.assertTrue((CARPETA / "estado.md").is_file())
        self.assertTrue((CARPETA / "NOTAS-DE-LLENADO.md").is_file())

    def test_every_deliverable_says_it_is_invented(self):
        for ruta in sorted(ENTREGABLES.glob("*.md")):
            with self.subTest(archivo=ruta.name):
                self.assertIn("inventado", ruta.read_text(encoding="utf-8").lower())

    def test_relative_links_point_to_existing_files(self):
        revisados = 0
        for ruta in sorted(CARPETA.rglob("*.md")):
            for destino in ENLACE.findall(ruta.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:", destino):
                    continue
                revisados += 1
                with self.subTest(archivo=ruta.name, enlace=destino):
                    self.assertTrue((ruta.parent / destino).resolve().exists())
        self.assertGreater(revisados, 15)

    def test_the_chain_links_the_templates_to_each_other(self):
        final = texto("c3-reporte-final.md")
        for nombre in ("d1-charter.md", "i1-plan-de-piloto.md", "c1-plan-de-control.md", "c2-calculo-ahorros.md"):
            self.assertIn(f"]({nombre})", final)
        self.assertIn("](d2-raci-comunicacion.md)", texto("d1-charter.md"))
        self.assertIn("](d2-raci-comunicacion.md)", texto("i1-plan-de-piloto.md"))
        self.assertIn("](i1-plan-de-piloto.md)", texto("c1-plan-de-control.md"))
        self.assertIn("](c2-calculo-ahorros.md)", texto("d1-charter.md"))

    def test_data_files_are_copies_of_the_example(self):
        for ruta in sorted(DATOS.glob("*.csv")):
            with self.subTest(archivo=ruta.name):
                original = RAIZ / "proyectos" / "ejemplo-dmaic" / "datos" / ruta.name
                self.assertEqual(ruta.read_bytes(), original.read_bytes())

    def test_git_does_not_ignore_the_folder(self):
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        for ruta in (CARPETA / "estado.md", ENTREGABLES / "c3-reporte-final.md", DATOS / "control.csv"):
            r = subprocess.run(["git", "check-ignore", "-q", str(ruta)], cwd=RAIZ)
            self.assertEqual(r.returncode, 1, f"{ruta.name} is ignored by .gitignore")

    def test_a_real_project_folder_stays_ignored(self):
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        r = subprocess.run(["git", "check-ignore", "-q", "proyectos/2026-proyecto-real/datos/x.csv"], cwd=RAIZ)
        self.assertEqual(r.returncode, 0)


class Raci(unittest.TestCase):
    def filas(self):
        seccion = texto("d2-raci-comunicacion.md").split("## Matriz RACI")[1].split("## Plan de comunicación")[0]
        tabla = [l for l in seccion.splitlines() if l.startswith("|")]
        encabezado, _, *cuerpo = tabla
        personas = [c.strip() for c in encabezado.strip("|").split("|")][1:]
        filas = []
        for l in cuerpo:
            celdas = [c.strip() for c in l.strip("|").split("|")]
            filas.append((celdas[0], [set(re.findall(r"[RACI]", c)) for c in celdas[1:]]))
        return personas, filas

    def test_each_row_has_one_a_and_at_least_one_r(self):
        personas, filas = self.filas()
        self.assertEqual(len(personas), 6)
        self.assertGreaterEqual(len(filas), 8)
        for actividad, celdas in filas:
            with self.subTest(actividad=actividad):
                self.assertEqual(sum("A" in c for c in celdas), 1)
                self.assertGreaterEqual(sum("R" in c for c in celdas), 1)

    def test_nobody_has_r_in_every_row(self):
        personas, filas = self.filas()
        for i, persona in enumerate(personas):
            with self.subTest(persona=persona):
                self.assertFalse(all("R" in celdas[i] for _, celdas in filas))

    def test_roles_match_the_charter_team(self):
        charter = texto("d1-charter.md")
        for nombre in ("Roberto Salas", "Jorge Ibarra", "Elena Ríos", "Marta Gil"):
            self.assertIn(nombre, charter)
            self.assertIn(nombre, texto("d2-raci-comunicacion.md"))


class Numeros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = lambda n: str(DATOS / n)
        cls.base = script("capacidad", d("linea-base.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.control = script("capacidad", d("control.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.despues = script("capacidad", d("piloto-despues.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.prueba = script("prueba-t", d("piloto-antes-despues.csv"), "--col", "Peso_g", "--grupo", "Etapa")
        cls.gage = script("gage-rr", d("gage-rr.csv"), "--parte", "Parte", "--operador", "Operador",
                          "--medicion", "Peso_g", "--tolerancia", "0.8")
        cls.muestra = script("tamano-muestra", "--prueba", "t2", "--diferencia", "0.1", "--sigma", "0.07")
        cls.sigma_base = script("sigma", "--defectos", "5520", "--unidades", "138000")
        cls.sigma_final = script("sigma", "--defectos", "23", "--unidades", "46000")
        cls.imr_control = script("carta-imr", d("control.csv"), "--col", "Peso_g")
        cls.imr_piloto = script("carta-imr", d("piloto-despues.csv"), "--col", "Peso_g")
        cls.anova_maquina = script("anova", d("estratificado.csv"), "--col", "Peso_g", "--grupo", "Maquina")
        cls.regresion = script("regresion", d("estratificado.csv"), "--y", "Peso_g", "--x", "TempMolde_C")

    def test_baseline_capability(self):
        self.assertEqual(self.base["largo_plazo"]["Ppk"], 0.5882)
        self.assertEqual(self.base["media"], 12.1086)
        for nombre in ("d1-charter.md", "i1-plan-de-piloto.md", "c3-reporte-final.md"):
            self.assertIn("0.5882", texto(nombre))

    def test_control_capability_and_chart(self):
        self.assertEqual(self.control["largo_plazo"]["Ppk"], 1.7038)
        self.assertEqual(self.control["corto_plazo"]["Cpk"], 1.7768)
        self.assertEqual(self.control["media"], 12.0185)
        final = texto("c3-reporte-final.md")
        for valor in ("1.7038", "1.7768", "12.0185", "0.0746"):
            self.assertIn(valor, final)
        self.assertEqual(self.control["sigma_total"], 0.0746)
        carta = self.imr_control["carta_I"]
        self.assertEqual((carta["LC"], carta["LCS"], carta["LCI"]), (12.0185, 12.2333, 11.8038))
        plan = texto("c1-plan-de-control.md")
        for valor in ("12.0185", "12.2333", "11.8038"):
            self.assertIn(valor, plan)
        self.assertTrue(self.imr_control["conclusion"].startswith("Proceso estable"))

    def test_pilot_result(self):
        self.assertEqual(self.prueba["diferencia_medias"], 0.1815)
        self.assertEqual(self.prueba["t"], 9.9225)
        self.assertIn("4.139e-14", self.prueba["decision"])
        self.assertEqual(self.despues["largo_plazo"]["Ppk"], 1.8683)
        self.assertTrue(self.imr_piloto["conclusion"].startswith("Proceso estable"))
        plan = texto("i1-plan-de-piloto.md")
        for valor in ("0.1815", "9.9225", "4.139e-14", "1.8683", "11.9969"):
            self.assertIn(valor, plan)

    def test_sample_size_of_the_pilot_plan(self):
        self.assertEqual(self.muestra["n_por_grupo_requerido"], 9)
        self.assertEqual(self.muestra["potencia_lograda_con_n_requerido"], 0.8118)
        self.assertIn("9 por grupo, potencia lograda 0.8118", texto("i1-plan-de-piloto.md"))

    def test_msa_numbers(self):
        self.assertEqual(self.gage["pct_variacion_estudio"]["Gage_RR_total"], 2.33)
        self.assertEqual(self.gage["pct_tolerancia_Gage_RR (6σ/tol)"], 4.63)
        self.assertEqual(self.gage["ndc"], 60)
        for nombre in ("i1-plan-de-piloto.md", "c3-reporte-final.md"):
            self.assertIn("2.33 %", texto(nombre))
            self.assertIn("ndc 60", texto(nombre))

    def test_scrap_sigma_levels(self):
        self.assertEqual(self.sigma_base["DPMO"], 40000.0)
        self.assertEqual(self.sigma_base["nivel_sigma_corto_plazo (Z+1.5)"], 3.25)
        self.assertEqual(self.sigma_final["DPMO"], 500.0)
        self.assertEqual(self.sigma_final["nivel_sigma_corto_plazo (Z+1.5)"], 4.79)
        self.assertIn("nivel sigma 4.79", texto("c3-reporte-final.md"))

    def test_causes_quoted_in_the_final_report(self):
        self.assertIn("4.065e-28", self.anova_maquina["decision"] + str(self.anova_maquina))
        self.assertEqual(self.regresion["R2"], 0.7269)
        final = texto("c3-reporte-final.md")
        for valor in ("4.065e-28", "4.185e-55", "0.7269", "0.026"):
            self.assertIn(valor, final)

    def tabla_causas(self):
        seccion = texto("c3-reporte-final.md").split("## 5.")[1].split("## 6.")[0]
        filas = [[c.strip() for c in l.strip("|").split("|")] for l in seccion.splitlines() if l.startswith("|")]
        return filas[0], filas[2:]

    def test_causes_table_follows_the_template(self):
        columnas, datos = self.tabla_causas()
        self.assertEqual(columnas, ["Causa", "Prueba y evidencia del proceso", "Valor p o R²",
                                    "Verificada (sí o no)", "Efecto práctico"])
        self.assertEqual(len(datos), 4)
        for fila in datos:
            with self.subTest(causa=fila[0]):
                self.assertEqual(len(fila), 5)
                self.assertTrue(all(fila))
                self.assertRegex(fila[3], r"^(Sí|No)\b")

    def test_only_the_temperature_is_verified_and_it_has_process_evidence(self):
        _, datos = self.tabla_causas()
        sies = [f for f in datos if f[3].startswith("Sí")]
        self.assertEqual([f[0] for f in sies], ["Temperatura del molde de M3"])
        self.assertIn("Evidencia del proceso", sies[0][1])
        self.assertIn("4.139e-14", sies[0][1])
        self.assertIn("4.139e-14", self.prueba["decision"])

    def test_not_verified_causes_say_why_and_do_not_justify_the_solution(self):
        _, datos = self.tabla_causas()
        no = {f[0]: f[3] for f in datos if f[3].startswith("No")}
        self.assertIn("opinión", no["Ajuste de presión del turno vespertino"])
        self.assertIn("(132)", no["Índice de fluidez del lote de resina"])
        self.assertIn("(114)", no["Arranques después de paro sin purga"])
        s6 = texto("c3-reporte-final.md").split("## 6.")[1].split("## 7.")[0]
        self.assertIn("no se le atribuye la mejora", s6)

    def test_shift_has_no_evidence_of_an_effect(self):
        turno = script("prueba-t", str(DATOS / "estratificado.csv"), "--col", "Peso_g", "--grupo", "Turno")
        self.assertEqual(turno["p"], 0.905)
        self.assertEqual(turno["mann_whitney_p (no paramétrica)"], 0.8051)
        final = texto("c3-reporte-final.md")
        for valor in ("p = 0.905", "p = 0.8051"):
            self.assertIn(valor, final)

    def test_temperatures_outside_the_window_are_declared(self):
        with open(DATOS / "control.csv", encoding="utf-8", newline="") as f:
            fuera = [float(r["TempMolde_C"]) for r in csv.DictReader(f)
                     if not 58 <= float(r["TempMolde_C"]) <= 62]
        self.assertEqual(sorted(fuera), [62.1, 62.2, 62.2])
        self.assertIn("3 lecturas de temperatura de molde sobre 62 °C", texto("c3-reporte-final.md"))

    def test_temperature_of_the_machines_that_were_also_changed(self):
        anova = script("anova", str(DATOS / "estratificado.csv"), "--col", "TempMolde_C", "--grupo", "Maquina")
        self.assertEqual((anova["grupos"]["M1"]["media"], anova["grupos"]["M2"]["media"]), (60.0225, 60.4525))
        self.assertIn("60.0225 y 60.4525 °C", texto("c3-reporte-final.md"))

    def test_baseline_is_not_called_stable(self):
        base = script("carta-imr", str(DATOS / "linea-base.csv"), "--col", "Peso_g")
        self.assertTrue(base["conclusion"].startswith("Proceso INESTABLE"))
        self.assertIn("inestable", texto("c3-reporte-final.md"))


class Ahorros(unittest.TestCase):
    def test_hard_saving_by_hand(self):
        scrap_antes, scrap_despues = 5520 / 138000, 23 / 46000
        self.assertAlmostEqual(scrap_antes, 0.04)
        self.assertAlmostEqual(scrap_despues, 0.0005)
        ahorro = (0.04 - 0.0005) * 550000 * 4.20
        self.assertAlmostEqual(ahorro, 91245.0, places=6)
        for nombre in ("c2-calculo-ahorros.md", "c3-reporte-final.md"):
            self.assertIn("91 245", texto(nombre))

    def test_first_year_net_and_payback(self):
        ahorro, inversion = 91245.0, 3 * 38000.0 + 6000.0
        self.assertEqual(ahorro - inversion, -28755.0)
        self.assertAlmostEqual(inversion / ahorro * 12, 15.8, places=1)
        c2 = texto("c2-calculo-ahorros.md")
        self.assertIn("menos 28 755 MXN", c2)
        self.assertIn("15.8 meses", c2)
        self.assertIn("menos 28 755 MXN", texto("c3-reporte-final.md"))

    def test_the_assumption_covers_the_whole_payback_period_and_is_not_confirmed(self):
        c2 = texto("c2-calculo-ahorros.md")
        fila = next(l for l in c2.splitlines() if "cubre los 15.8" in l)
        self.assertIn("al menos 16 meses", fila)
        self.assertTrue(fila.rstrip().split("|")[-2].strip().startswith("No"))
        self.assertGreaterEqual(16, 120000 / 91245 * 12)

    def test_section_7_shows_the_before_next_to_the_after(self):
        s7 = texto("c3-reporte-final.md").split("## 7.")[1].split("## 8.")[0]
        for valor in ("0.5882", "4.0 %", "5 520 de 138 000", "40 000", "1.7038", "0.05 %"):
            self.assertIn(valor, s7)
        self.assertEqual(round(5520 / 138000 * 1e6), 40000)

    def test_the_closing_record_has_a_second_savings_review_near_month_16_as_assumption(self):
        linea = next(l for l in texto("c4-acta-cierre-entrega.md").splitlines() if "Cuándo se revisa el ahorro" in l)
        self.assertIn("2027-01-15", linea)
        self.assertIn("mes 16", linea)
        self.assertEqual(linea.count("(supuesto"), 2)
        # Full months from July 2026 up to the second review must cover the payback period
        anio, mes = max(re.findall(r"(\d{4})-(\d{2})-\d{2}", linea))
        cerrados = (int(anio) - 2026) * 12 + int(mes) - 7
        self.assertGreaterEqual(cerrados, 120000 / 91245 * 12)

    def test_the_raci_says_the_roles_are_the_charter_ones(self):
        raci = texto("d2-raci-comunicacion.md")
        self.assertIn("Los roles son los del charter", raci)
        self.assertNotIn("tabla de equipo", raci.split("\n")[4])

    def test_charter_benefit_estimate(self):
        self.assertAlmostEqual((0.04 - 0.005) * 550000 * 4.20, 80850.0, places=6)
        self.assertIn("80 850 MXN", texto("d1-charter.md"))


if __name__ == "__main__":
    unittest.main()
