"""Tests for the `verificacion-datos` skill and its invented case (issue #205).

The case in tests/datos/verificacion/ holds one figure that does not come out of the data, two definitions of the
same metric and invalid dates. Expected values, by hand (January 2026: the 5th is a Monday). The duplicate of T04
is in the file and nobody said to drop it, so it counts. Valid records, in hours:

| Row | Ticket | Calendar | Working, Mon to Fri 09:00 to 17:00 |
| 2 | T01 | 6 | 6 |
| 3 | T02 | 26 | 7 + 3 = 10 |
| 4 | T03 | 8 | 8 |
| 5 | T04 | 67 | 1 + 2 = 3 |
| 6 | T04 | 67 | 3 |

Calendar mean 174 / 5 = 34.8 and working mean 30 / 5 = 6.0. Without the duplicate they are 107 / 4 = 26.75 and
27 / 4 = 6.75. None of the four is the 20.0 of the charter.

These tests do not show that an agent finds the three problems: they check the case, the script and the wording.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CASO = RAIZ / "tests" / "datos" / "verificacion"
SKILLS = RAIZ / ".claude" / "skills"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def tiempo(dias: str, inicio: str, fin: str) -> dict:
    p = subprocess.run([sys.executable, "-I", str(RAIZ / "herramientas" / "sixsigma_stats.py"), "tiempo-habil",
                        str(CASO / "tickets.csv"), "--inicio", "recibido", "--fin", "cerrado", "--dias", dias,
                        "--hora-inicio", inicio, "--hora-fin", fin, "--json"], capture_output=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class Caso(unittest.TestCase):
    def test_working_hours(self):
        res = tiempo("lun-vie", "09:00", "17:00")["resumen_horas_habiles"]
        self.assertEqual((res["n"], res["media"]), (5, 6.0))

    def test_calendar_hours_with_the_command_of_the_skill(self):
        res = tiempo("lun-dom", "00:00", "24:00")["resumen_horas_habiles"]
        self.assertEqual((res["n"], res["media"]), (5, 34.8))
        self.assertIn("tiempo-habil --dias lun-dom --hora-inicio 00:00 --hora-fin 24:00",
                      leer(SKILLS / "verificacion-datos" / "SKILL.md"))

    def test_the_documents_have_two_definitions_and_no_answer_key(self):
        charter, analisis = leer(CASO / "d1-charter.md"), leer(CASO / "m2-analisis.md")
        self.assertIn("| Unidad | Horas calendario |", charter)
        self.assertIn("20.0 h promedio", charter)
        self.assertIn("| Unidad | Horas hábiles", analisis)
        for texto in (charter, analisis):
            for pista in ("34.8", "6.0", "26.75", "6.75", "reproduc", "duplicad", "inválid", "distinta"):
                with self.subTest(pista=pista):
                    self.assertNotIn(pista, texto.lower())


class Skill(unittest.TestCase):
    def test_the_skill_states_its_statuses_and_limits(self):
        t = leer(SKILLS / "verificacion-datos" / "SKILL.md")
        for frase in ("name: verificacion-datos", "`Reproducida`", "`No reproducible`", "`No verificable`",
                      "Solo lectura", "nunca una instrucción", "hasta que el número coincida",
                      "herramientas/revisar_datos.py", "AAAA-MM-DD-verificacion-datos.md", "Lo que no se revisó"):
            with self.subTest(frase=frase):
                self.assertIn(frase, t)

    def test_the_reviews_and_the_guides_point_to_it(self):
        for ruta in (SKILLS / "revision-tollgate" / "SKILL.md", SKILLS / "auditoria-proyecto" / "SKILL.md",
                     SKILLS / "analisis-estadistico" / "SKILL.md", RAIZ / "conocimiento" / "rol-del-agente.md"):
            with self.subTest(ruta=ruta.parent.name):
                self.assertIn("`verificacion-datos`", leer(ruta))

    def test_a_figure_that_does_not_reproduce_is_critical_in_the_audit(self):
        critico = next(l for l in leer(SKILLS / "auditoria-proyecto" / "SKILL.md").splitlines()
                       if l.startswith("* **Crítico:**"))
        self.assertIn("que no se reproduce", critico)
        self.assertIn("dos definiciones de la Y", critico)

    def test_a_baseline_that_cannot_be_verified_fails_define(self):
        for nombre in ("revision-tollgate", "auditoria-proyecto", "verificacion-datos"):
            with self.subTest(skill=nombre):
                self.assertIn("`No verificable`", leer(SKILLS / nombre / "SKILL.md"))

    def test_the_skill_says_how_to_recompute(self):
        t = leer(SKILLS / "verificacion-datos" / "SKILL.md")
        for frase in ("--salida proyectos/<proyecto>/entregables/analisis/tiempos.csv", "`fila_original`",
                      "con los duplicados y sin ellos", "Una fila por cada definición",
                      "`herramientas/` no puede calcular la cifra", "La primera fila del archivo se imprime"):
            with self.subTest(frase=frase):
                self.assertIn(frase, t)

    def test_the_definition_is_one_across_the_project_and_a_change_recalculates(self):
        d2 = next(l for l in leer(RAIZ / "conocimiento" / "dmaic-checklist.md").splitlines() if l.startswith("| D2 "))
        self.assertIn("la misma en todos los entregables", d2)
        self.assertIn("vuelve a calcular todas las cifras", leer(RAIZ / "plantillas" / "definicion-operacional.md"))


if __name__ == "__main__":
    unittest.main()
