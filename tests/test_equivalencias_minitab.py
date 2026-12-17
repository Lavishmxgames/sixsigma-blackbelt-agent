"""Tests for conocimiento/equivalencias-minitab.md (issue #180). Invented data only.

* Every command of the script is in the table, and every command and option in the table exists
* The checklist ids and the templates named in the course map exist
* The numbers quoted to read the outputs are the ones the script gives on the data of the example project
"""
import functools
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
GUIA = RAIZ / "conocimiento" / "equivalencias-minitab.md"
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
CHECKLIST = RAIZ / "conocimiento" / "dmaic-checklist.md"
DATOS = RAIZ / "proyectos" / "ejemplo-dmaic" / "datos"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


@functools.lru_cache(maxsize=None)
def ayuda_de(*comando: str) -> str:
    """--help of the script or of a command, asked once: each call starts Python and imports scipy."""
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *comando, "--help"], capture_output=True,
                          encoding="utf-8").stdout


def comandos_del_script() -> set[str]:
    """The commands the script itself lists in its help, so none is missed."""
    ayuda = ayuda_de()
    return set(re.search(r"\{([a-z0-9,-]+)\}", ayuda).group(1).split(","))


def filas_de(seccion: str, texto: str) -> list[list[str]]:
    cuerpo = texto.split(seccion)[1].split("\n## ")[0]
    todas = [[c.strip() for c in l.strip("|").split("|")] for l in cuerpo.splitlines()
             if l.startswith("|") and not l.startswith("|---")]
    return todas[1:]


def script(*args: str) -> dict:
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args, "--json"], capture_output=True,
                       encoding="utf-8", cwd=RAIZ)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class Tabla(unittest.TestCase):
    def setUp(self):
        self.filas = filas_de("## Equivalencias", leer(GUIA))

    def test_every_row_has_four_cells_and_a_command_in_code_format(self):
        self.assertGreaterEqual(len(self.filas), 30)
        for f in self.filas:
            with self.subTest(fila=f[0]):
                self.assertEqual(len(f), 4)
                self.assertRegex(f[0], r"^`[a-z0-9-]+`$")
                self.assertTrue(all(f[1:]))

    def test_the_table_has_every_command_of_the_script_exactly_once(self):
        en_tabla = [f[0].strip("`") for f in self.filas]
        self.assertEqual(sorted(en_tabla), sorted(comandos_del_script()))
        self.assertEqual(len(en_tabla), len(set(en_tabla)))

    def test_every_option_in_the_table_exists_in_that_command(self):
        for f in self.filas:
            comando = f[0].strip("`")
            ayuda = ayuda_de(comando)
            for opcion in re.findall(r"`(--[a-z0-9-]+)`", f[2]):
                with self.subTest(comando=comando, opcion=opcion):
                    self.assertIn(opcion, ayuda)

    def test_menus_that_the_course_does_not_show_are_marked_to_verify(self):
        con_verificar = [f for f in self.filas if "(verificar)" in f[1]]
        sin_verificar = [f[0].strip("`") for f in self.filas if "(verificar)" not in f[1]]
        self.assertGreater(len(con_verificar), 15)
        self.assertEqual(sorted(sin_verificar), sorted([
            "normalidad", "prueba-t", "pareada", "mann-whitney", "kruskal", "wilcoxon", "tamano-muestra",
            "chi2", "prueba-proporciones"]))


class Mapa(unittest.TestCase):
    def setUp(self):
        self.texto = leer(GUIA)
        self.filas = filas_de("## Mapa del curso", self.texto)

    def test_the_map_covers_every_phase(self):
        fases = {f for fila in self.filas for f in re.findall(r"\b[DMAIC]\b", fila[2])}
        self.assertEqual(fases, {"D", "M", "A", "I", "C"})

    def test_every_criterion_id_exists_in_the_checklist(self):
        ids = set(re.findall(r"^\| ([DMAIC]\d+)", leer(CHECKLIST), flags=re.MULTILINE))
        citados = set()
        for fila in self.filas:
            for rango in re.findall(r"([DMAIC])(\d+) a \1(\d+)", fila[3]):
                citados |= {f"{rango[0]}{n}" for n in range(int(rango[1]), int(rango[2]) + 1)}
            citados |= set(re.findall(r"\b[DMAIC]\d+\b", fila[3]))
        self.assertGreater(len(citados), 15)
        self.assertEqual(citados - ids, set())

    def test_every_template_named_exists(self):
        for fila in self.filas:
            for archivo in re.findall(r"`([a-z0-9-]+\.(?:md|csv))`", fila[4]):
                with self.subTest(archivo=archivo):
                    self.assertTrue((RAIZ / "plantillas" / archivo).is_file())

    def test_every_command_named_exists(self):
        for fila in self.filas:
            for nombre in re.findall(r"`([a-z0-9-]+)`", fila[4]):
                if "." in nombre:
                    continue
                with self.subTest(comando=nombre):
                    self.assertIn(nombre, comandos_del_script())

    def test_the_missing_course_material_and_the_open_issues_are_named(self):
        for frase in ("#179", "Faltan por recibir", "no se suben al repositorio"):
            with self.subTest(frase=frase):
                self.assertIn(frase, self.texto)

    def test_a_command_that_exists_is_not_listed_as_missing(self):
        faltan = self.texto.split("## Pruebas del curso que el script no tiene")[1].split("\n## ")[0]
        for nombre in comandos_del_script():
            with self.subTest(comando=nombre):
                self.assertNotIn(f"`{nombre}`", faltan)
        self.assertNotIn("Mood", faltan)


class Cifras(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = leer(GUIA).split("## Cómo se leen las salidas que cambian de nombre")[1].split("\n## ")[0]
        cls.cap = script("capacidad", str(DATOS / "linea-base.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.t = script("prueba-t", str(DATOS / "estratificado.csv"), "--col", "Peso_g", "--grupo", "Turno")
        cls.anova = script("anova", str(DATOS / "estratificado.csv"), "--col", "Peso_g", "--grupo", "Maquina")

    def test_capacity_numbers_are_the_ones_the_script_gives(self):
        c, l = self.cap["corto_plazo"], self.cap["largo_plazo"]
        for cifra in (f"Cp {c['Cp']}", f"Cpk {c['Cpk']}", f"Pp {l['Pp']}", f"Ppk {l['Ppk']}"):
            with self.subTest(cifra=cifra):
                self.assertIn(cifra, self.texto)
        self.assertIn("`corto_plazo`", self.texto)
        self.assertIn("`largo_plazo`", self.texto)
        self.assertIn("corto_plazo", self.cap)
        self.assertEqual(self.cap["n"], 50)

    def test_t_test_and_anova_numbers_are_the_ones_the_script_gives(self):
        self.assertIn(f"p {self.t['p']}", self.texto)
        self.assertIn(f"F {self.anova['F']}", self.texto)
        self.assertIn(f"p {self.anova['p']:.3e}".replace("e-0", "e-"), self.texto)
        self.assertIn("Welch", self.t["tipo"])


class Enlaces(unittest.TestCase):
    def test_the_tools_guide_and_the_statistics_skill_point_to_it(self):
        self.assertIn("conocimiento/equivalencias-minitab.md",
                      leer(RAIZ / "conocimiento" / "guia-herramientas-estadisticas.md"))
        self.assertIn("conocimiento/equivalencias-minitab.md",
                      leer(RAIZ / ".claude" / "skills" / "analisis-estadistico" / "SKILL.md"))

    def test_it_says_the_numbers_come_from_the_script_and_mpx_files_cannot_be_read(self):
        t = leer(GUIA)
        self.assertIn("Todo número que se reporte sale del script", t)
        self.assertIn("`.mpx`", t)
        self.assertIn("no escojas una ni las promedies", t)


if __name__ == "__main__":
    unittest.main()
