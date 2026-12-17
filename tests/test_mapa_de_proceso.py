"""Tests for the process map template by level and its filled example (issue #179, part 1). Invented data only."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "mapa-de-proceso.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "m1-mapa-de-proceso.md"
SIPOC = RAIZ / "proyectos" / "ejemplo-dmaic" / "entregables" / "d2-sipoc.md"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def filas_nivel3(texto: str) -> list[list[str]]:
    seccion = texto.split("## Nivel 3")[1].split("### Resumen")[0]
    filas = [[c.strip() for c in l.strip("|").split("|")] for l in seccion.splitlines()
             if l.startswith("|") and not l.startswith("|---")]
    return filas[1:]


class Plantilla(unittest.TestCase):
    def test_it_has_the_three_levels_in_order(self):
        t = leer(PLANTILLA)
        pos = [t.index(s) for s in ("## Nivel 1", "## Nivel 2", "## Nivel 3", "### Resumen de tiempos",
                                    "## Posibles X identificadas")]
        self.assertEqual(pos, sorted(pos))

    def test_level_three_has_wait_process_time_and_the_value_type(self):
        t = leer(PLANTILLA).split("## Nivel 3")[1]
        self.assertIn("| # | Actividad | Responsable | Espera antes | Tiempo de proceso | Tipo | Posibles X | Cómo se mide |", t)
        for tipo in ("VA", "NVA necesario", "NVA"):
            self.assertIn(f"* {tipo}:", t)

    def test_the_summary_has_the_value_added_percentage_formula(self):
        self.assertIn("(valor agregado ÷ tiempo total)", leer(PLANTILLA))

    def test_it_links_to_no_other_template(self):
        self.assertIsNone(re.search(r"\]\([^)]*\.md\)", leer(PLANTILLA)))

    def test_the_checklist_and_the_skill_point_to_it(self):
        fila = next(l for l in leer(RAIZ / "conocimiento" / "dmaic-checklist.md").splitlines() if l.startswith("| M6"))
        self.assertIn("`mapa-de-proceso.md`", fila)
        self.assertIn("plantillas/mapa-de-proceso.md",
                      leer(RAIZ / ".claude" / "skills" / "hacer-y-explicar" / "SKILL.md"))

    def test_the_naming_table_lists_it(self):
        self.assertIn("| `mapa-de-proceso.md` | `m1-mapa-de-proceso.md` |", leer(RAIZ / "proyectos" / "README.md"))


@unittest.skipUnless(EJEMPLO.is_file(), "the practice export removes the example")
class Ejemplo(unittest.TestCase):
    def test_it_says_it_is_invented(self):
        self.assertIn("inventado", leer(EJEMPLO).lower())

    def test_the_time_totals_are_repeated_by_hand(self):
        filas = filas_nivel3(leer(EJEMPLO))
        self.assertEqual(len(filas), 6)
        espera = sum(int(f[3]) for f in filas)
        proceso = sum(int(f[4]) for f in filas)
        va = sum(int(f[4]) for f in filas if f[5] == "VA")
        self.assertEqual((espera, proceso, va), (270, 880, 480))
        resumen = leer(EJEMPLO).split("### Resumen de tiempos")[1].split("##", 1)[0]
        self.assertIn("| Suma de las esperas | 270 min |", resumen)
        self.assertIn("| Suma de los tiempos de proceso | 880 min |", resumen)
        self.assertIn("| Tiempo total (esperas más proceso) | 1 150 min |", resumen)
        self.assertIn("| Tiempo de valor agregado | 480 min |", resumen)
        self.assertEqual(espera + proceso, 1150)
        self.assertIn(f"| {100 * va / (espera + proceso):.1f} % |", resumen)

    def test_every_activity_has_a_valid_type(self):
        for f in filas_nivel3(leer(EJEMPLO)):
            with self.subTest(actividad=f[1]):
                self.assertIn(f[5], ("VA", "NVA necesario", "NVA"))

    def test_the_six_steps_of_level_three_are_the_steps_of_level_one_and_of_the_sipoc(self):
        nivel1 = leer(EJEMPLO).split("## Nivel 1")[1].split("## Nivel 2")[0]
        sipoc = leer(SIPOC)
        filas = filas_nivel3(leer(EJEMPLO))
        self.assertEqual(len(filas), 6)
        for f in filas:
            with self.subTest(actividad=f[1]):
                self.assertIn(f"{f[0]}. {f[1]}", nivel1)
        # The map may shorten a step of the SIPOC, never change it: every word of its name is in the SIPOC step
        del_sipoc = {n: set(paso.lower().split()) for n, paso in re.findall(r"\| (\d)\. ([^|]+?) \|", sipoc)}
        self.assertEqual(sorted(del_sipoc), [f[0] for f in filas])
        for f in filas:
            with self.subTest(paso=f[1]):
                self.assertEqual(set(f[1].lower().split()) - del_sipoc[f[0]], set())

    def test_the_x_of_the_map_are_causes_of_the_matrix_of_the_example(self):
        matriz = leer(RAIZ / "proyectos" / "ejemplo-dmaic" / "entregables" / "a1-matriz-causa-efecto.csv")
        x = leer(EJEMPLO).split("## Posibles X identificadas")[1]
        for causa in ("Índice de fluidez del lote de resina", "Arranques después de paro sin purga"):
            self.assertIn(causa, x)
        self.assertIn("Índice de fluidez del lote de resina", matriz)
        self.assertIn("Arranques después de paro sin purga", matriz)

    def test_it_is_listed_in_the_state_and_links_resolve(self):
        self.assertIn("`entregables/m1-mapa-de-proceso.md`", leer(EJEMPLO.parent.parent / "estado.md"))
        for destino in re.findall(r"\]\(([^)#\s]+)", leer(EJEMPLO)):
            self.assertTrue((EJEMPLO.parent / destino).resolve().exists(), destino)


if __name__ == "__main__":
    unittest.main()
