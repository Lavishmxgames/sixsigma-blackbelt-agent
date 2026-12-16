"""Tests for the VSM template and its filled example (issue #179, part 2). Invented data only."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "vsm.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "m2-vsm.md"
MAPA = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "m1-mapa-de-proceso.md"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def tabla(texto: str, desde: str, hasta: str) -> list[list[str]]:
    seccion = texto.split(desde)[1].split(hasta)[0]
    filas = [[c.strip() for c in l.strip("|").split("|")] for l in seccion.splitlines()
             if l.startswith("|") and not l.startswith("|---")]
    return filas[1:]


class Plantilla(unittest.TestCase):
    def test_it_has_the_five_sections_in_order(self):
        t = leer(PLANTILLA)
        pos = [t.index(s) for s in ("## 1. Demanda y takt time", "## 2. VSM actual", "## 3. Desperdicios",
                                    "## 4. VSM futuro", "## 5. Actual contra futuro")]
        self.assertEqual(pos, sorted(pos))

    def test_it_gives_the_formulas_of_takt_time_and_cycle_efficiency(self):
        t = leer(PLANTILLA)
        self.assertIn("Takt time (tiempo disponible ÷ demanda)", t)
        self.assertIn("Eficiencia del ciclo (valor agregado ÷ tiempo de entrega)", t)
        self.assertIn("inventario antes del paso ÷ demanda por unidad de tiempo", t)

    def test_the_future_state_is_marked_as_a_proposal(self):
        self.assertIn("Es una propuesta", leer(PLANTILLA).split("## 4.")[1])

    def test_it_carries_the_link_note_and_links_to_the_map_template(self):
        t = leer(PLANTILLA)
        self.assertIn("Los enlaces a otras plantillas valen dentro de `plantillas/`", t)
        self.assertIn("](mapa-de-proceso.md)", t)
        self.assertTrue((RAIZ / "plantillas" / "mapa-de-proceso.md").is_file())

    def test_the_checklist_skill_and_naming_table_point_to_it(self):
        fila = next(l for l in leer(RAIZ / "conocimiento" / "dmaic-checklist.md").splitlines() if l.startswith("| M6"))
        self.assertIn("`vsm.md`", fila)
        self.assertIn("plantillas/vsm.md", leer(RAIZ / ".claude" / "skills" / "hacer-y-explicar" / "SKILL.md"))
        self.assertIn("| `vsm.md` | `m2-vsm.md` |", leer(RAIZ / "proyectos" / "README.md"))


@unittest.skipUnless(EJEMPLO.is_file(), "the practice export removes the example")
class Ejemplo(unittest.TestCase):
    def test_it_says_it_is_invented_and_the_future_state_is_a_proposal(self):
        t = leer(EJEMPLO)
        self.assertIn("inventado", t.lower())
        self.assertIn("[SUPUESTO", t.split("## 4.")[1])

    def test_takt_time_is_repeated_by_hand(self):
        demanda_dia = 550000 / 250
        cajas = demanda_dia / 2000
        takt = 840 / cajas
        self.assertAlmostEqual(takt, 763.6, places=1)
        t = leer(EJEMPLO).split("## 1.")[1].split("## 2.")[0]
        self.assertIn(f"{takt:.1f} min por caja", t)
        self.assertIn("1.1 cajas por día", t)
        paso_mas_lento = max(int(f[3]) for f in tabla(leer(EJEMPLO), "## 2. VSM actual", "| Resumen"))
        self.assertEqual(paso_mas_lento, 400)
        self.assertLess(paso_mas_lento, takt)
        self.assertIn("| ¿El paso más lento cabe en el takt time? | Sí |", t)

    def test_the_current_state_has_the_times_of_the_process_map(self):
        mapa = [(f[1], f[3], f[4], f[5]) for f in tabla(leer(MAPA), "## Nivel 3", "### Resumen")]
        vsm = [(f[1], f[2], f[3], f[4]) for f in tabla(leer(EJEMPLO), "## 2. VSM actual", "| Resumen")]
        self.assertEqual(vsm, mapa)

    def test_the_totals_of_the_current_and_future_states_are_repeated_by_hand(self):
        actual = tabla(leer(EJEMPLO), "## 2. VSM actual", "| Resumen")
        futuro = tabla(leer(EJEMPLO), "## 4. VSM futuro", "## 5.")
        total = lambda filas: sum(int(f[2]) + int(f[3]) for f in filas)
        va = lambda filas: sum(int(f[3]) for f in filas if f[4] == "VA")
        self.assertEqual((total(actual), va(actual), total(futuro), va(futuro)), (1150, 480, 1070, 480))
        eficiencia0, eficiencia1 = 100 * 480 / 1150, 100 * 480 / 1070
        t = leer(EJEMPLO)
        self.assertIn("| Tiempo de entrega (suma de esperas más suma de procesos) | 1 150 min |", t)
        self.assertIn(f"| {eficiencia0:.1f} % |", t)
        comparacion = t.split("## 5.")[1]
        self.assertIn(f"| Eficiencia del ciclo | {eficiencia0:.1f} % | {eficiencia1:.1f} % |", comparacion)
        # The table shows the rounded percentages, so the difference is taken from them
        self.assertIn(f"Más {round(eficiencia1, 1) - round(eficiencia0, 1):.1f} puntos", comparacion)
        self.assertIn(f"Menos {total(actual) - total(futuro)} min ({100 * (total(actual) - total(futuro)) / total(actual):.1f} %)",
                      comparacion)

    def test_the_future_state_keeps_the_same_six_steps_and_never_adds_value_added_time(self):
        actual = tabla(leer(EJEMPLO), "## 2. VSM actual", "| Resumen")
        futuro = tabla(leer(EJEMPLO), "## 4. VSM futuro", "## 5.")
        self.assertEqual([f[1] for f in actual], [f[1] for f in futuro])

    def test_it_is_listed_and_its_links_resolve(self):
        self.assertIn("`entregables/m2-vsm.md`", leer(EJEMPLO.parent.parent / "estado.md"))
        for destino in re.findall(r"\]\(([^)#\s]+)", leer(EJEMPLO)):
            self.assertTrue((EJEMPLO.parent / destino).resolve().exists(), destino)


if __name__ == "__main__":
    unittest.main()
