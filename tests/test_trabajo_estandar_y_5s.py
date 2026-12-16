"""Tests for the standard work sheet and the 5S audit templates and their examples (issue #179, part 3).

Invented data only. The sums and percentages of the examples are repeated by hand.
"""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = RAIZ / "plantillas"
ENTREGABLES = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables"
TRABAJO = ENTREGABLES / "i2-trabajo-estandar.md"
S5 = ENTREGABLES / "i3-auditoria-5s.md"
LAS_5S = ("Clasificar", "Ordenar", "Limpiar", "Estandarizar", "Disciplina")


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def filas(texto: str, desde: str, hasta: str) -> list[list[str]]:
    seccion = texto.split(desde)[1].split(hasta)[0]
    todas = [[c.strip() for c in l.strip("|").split("|")] for l in seccion.splitlines()
             if l.startswith("|") and not l.startswith("|---")]
    return todas[1:]


class TrabajoEstandarPlantilla(unittest.TestCase):
    def test_it_has_the_four_sections_in_order(self):
        t = leer(PLANTILLAS / "trabajo-estandar.md")
        pos = [t.index(s) for s in ("## 1. Qué se estandariza", "## 2. Secuencia del trabajo",
                                    "## 3. Resumen de tiempos", "## 4. Cómo se sostiene")]
        self.assertEqual(pos, sorted(pos))

    def test_every_step_has_a_key_point_and_the_reason_for_it(self):
        t = leer(PLANTILLAS / "trabajo-estandar.md")
        self.assertIn("| # | Paso | Punto clave (cómo) | Razón del punto clave (por qué) | Tiempo manual |", t)

    def test_it_gives_the_occupation_formula_and_asks_for_measured_times(self):
        t = leer(PLANTILLAS / "trabajo-estandar.md")
        self.assertIn("Ocupación (tiempo manual total ÷ tiempo disponible)", t)
        self.assertIn("Todos los tiempos se miden, no se estiman", t)


class Auditoria5sPlantilla(unittest.TestCase):
    def test_it_has_three_questions_for_each_of_the_five_s(self):
        t = leer(PLANTILLAS / "auditoria-5s.md")
        filas_s = filas(t, "## 1. Calificación", "## 2.")
        self.assertEqual(len(filas_s), 15)
        for s in LAS_5S:
            with self.subTest(s=s):
                self.assertEqual(sum(1 for f in filas_s if f[0] == s), 3)

    def test_it_explains_the_scale_and_leaves_the_goal_to_the_organization(self):
        t = leer(PLANTILLAS / "auditoria-5s.md")
        self.assertIn("0 no se cumple", t)
        self.assertIn("4 se cumple y hay evidencia", t)
        self.assertIn("La meta la define la organización", t)

    def test_the_result_table_has_the_maximums(self):
        t = leer(PLANTILLAS / "auditoria-5s.md").split("## 2. Resultado")[1]
        self.assertIn("| Total (máximo 60) |", t)
        self.assertIn("(total ÷ 60)", t)
        self.assertEqual(t.count("(máximo 12)"), 1)


class PlantillasEnGeneral(unittest.TestCase):
    def test_neither_template_links_to_another_template(self):
        for nombre in ("trabajo-estandar.md", "auditoria-5s.md"):
            self.assertIsNone(re.search(r"\]\([^)]*\.md\)", leer(PLANTILLAS / nombre)), nombre)

    def test_the_skill_and_the_naming_table_point_to_both(self):
        skill = leer(RAIZ / ".claude" / "skills" / "hacer-y-explicar" / "SKILL.md")
        self.assertIn("plantillas/trabajo-estandar.md", skill)
        self.assertIn("plantillas/auditoria-5s.md", skill)
        readme = leer(RAIZ / "proyectos" / "README.md")
        self.assertIn("| `trabajo-estandar.md` | `i2-trabajo-estandar.md` |", readme)
        self.assertIn("| `auditoria-5s.md` | `i3-auditoria-5s.md` |", readme)


@unittest.skipUnless(TRABAJO.is_file(), "the practice export removes the example")
class EjemploTrabajoEstandar(unittest.TestCase):
    def test_it_says_it_is_invented(self):
        self.assertIn("inventado", leer(TRABAJO).lower())

    def test_the_times_add_up_and_fit_in_the_window_of_the_vsm(self):
        t = leer(TRABAJO)
        tiempos = [int(f[4].split()[0]) for f in filas(t, "## 2. Secuencia del trabajo", "## 3.")]
        self.assertEqual(tiempos, [3, 5, 4, 10, 6, 2])
        total = sum(tiempos)
        self.assertEqual(total, 30)
        resumen = t.split("## 3. Resumen de tiempos")[1].split("## 4.")[0]
        self.assertIn(f"| Tiempo manual total (suma de la columna anterior) | {total} min |", resumen)
        self.assertIn(f"| {100 * total / 90:.1f} % |", resumen)
        self.assertIn("| ¿Cabe en el tiempo disponible? | Sí |", resumen)
        vsm = leer(ENTREGABLES / "m2-vsm.md") if (ENTREGABLES / "m2-vsm.md").is_file() else ""
        if vsm:
            paso2 = [f for f in filas(vsm, "## 2. VSM actual", "| Resumen") if f[0] == "2"][0]
            self.assertEqual(int(paso2[3]), 90)

    def test_every_step_has_a_key_point_and_a_reason(self):
        for f in filas(leer(TRABAJO), "## 2. Secuencia del trabajo", "## 3."):
            with self.subTest(paso=f[1]):
                self.assertTrue(f[2] and f[3])

    def test_the_hoja_covers_the_verified_cause_and_the_purge(self):
        t = leer(TRABAJO)
        self.assertIn("60 °C", t)
        self.assertIn("Purgar", t)


@unittest.skipUnless(S5.is_file(), "the practice export removes the example")
class Ejemplo5s(unittest.TestCase):
    def test_it_says_it_is_invented_and_the_goal_is_not_a_standard(self):
        t = leer(S5)
        self.assertIn("inventado", t.lower())
        self.assertIn("no es un estándar de ninguna organización", t)

    def test_the_scores_are_valid_and_the_subtotals_and_the_percentage_are_repeated_by_hand(self):
        t = leer(S5)
        calificaciones = filas(t, "## 1. Calificación", "## 2.")
        self.assertEqual(len(calificaciones), 15)
        puntos = {s: 0 for s in LAS_5S}
        for f in calificaciones:
            nota = int(f[2])
            self.assertIn(nota, range(5), f[1])
            puntos[f[0]] += nota
        self.assertEqual(puntos, {"Clasificar": 8, "Ordenar": 10, "Limpiar": 7, "Estandarizar": 7, "Disciplina": 6})
        resultado = t.split("## 2. Resultado")[1].split("## 3.")[0]
        for s, p in puntos.items():
            self.assertIn(f"| {s} | {p} |", resultado)
        total = sum(puntos.values())
        self.assertEqual(total, 38)
        self.assertIn(f"| Total (máximo 60) | {total} |", resultado)
        self.assertIn(f"| {100 * total / 60:.1f} % |", resultado)
        self.assertLess(100 * total / 60, 80)
        self.assertIn("por debajo de la meta de 80 %", resultado)

    def test_every_action_has_an_owner_and_a_date_after_the_audit(self):
        acciones = filas(leer(S5), "## 3. Plan de acción", "## Supuestos")
        self.assertGreaterEqual(len(acciones), 5)
        for f in acciones:
            with self.subTest(hallazgo=f[0]):
                self.assertTrue(f[3])
                self.assertRegex(f[4], r"^2026-\d\d-\d\d$")
                self.assertGreater(f[4], "2026-06-12")
                self.assertIn(f[1], LAS_5S)

    def test_the_two_examples_are_listed_in_the_state(self):
        estado = leer(ENTREGABLES.parent / "estado.md")
        self.assertIn("`entregables/i2-trabajo-estandar.md`", estado)
        self.assertIn("`entregables/i3-auditoria-5s.md`", estado)
        for ruta in (TRABAJO, S5):
            for destino in re.findall(r"\]\(([^)#\s]+)", leer(ruta)):
                self.assertTrue((ruta.parent / destino).resolve().exists(), destino)


if __name__ == "__main__":
    unittest.main()
