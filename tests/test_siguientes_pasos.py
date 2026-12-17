import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "siguientes_pasos.py"
PLANTILLA = RAIZ / "proyectos" / "_plantilla-proyecto" / "estado.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-dmaic" / "estado.md"

INVENTADO = """# Estado del proyecto

| Campo | Valor |
|---|---|
| Fase actual | Measure |

## Cronograma
| Fase | Fecha meta |
|---|---|
| Define | 2026-03-01 |
| Measure | 2026-04-01 |
| Analyze | 2026-05-01 |

## Entregables por fase
| Fase | Entregable | Estado | Fecha | Notas |
|---|---|---|---|---|
| Define | Charter | Listo | 2026-02-20 | |
| Define | SIPOC | En curso | | |
| Measure | Plan de datos | No aplica | | |
| Measure | MSA | Pendiente | | |
| Measure | Capacidad | Pendiente | | |
| Analyze | Ishikawa | Pendiente | | |

## Alertas abiertas
<!-- * [ ] ejemplo que no cuenta -->
* [ ] Falta la firma del Champion
* [x] Ya resuelta
"""


def correr_pasos(texto_o_ruta, *args):
    import tempfile
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = texto_o_ruta
        if isinstance(texto_o_ruta, str):
            ruta = Path(carpeta) / "estado.md"
            ruta.write_text(texto_o_ruta, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), str(ruta), *args],
                              capture_output=True, encoding="utf-8")


def pasos_en_json(texto_o_ruta, hoy):
    p = correr_pasos(texto_o_ruta, "--hoy", hoy, "--json")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class FormatosRaros(unittest.TestCase):
    def test_a_repeated_section_stops_instead_of_replacing_the_first(self):
        p = correr_pasos(INVENTADO + "\n## Cronograma\n| Fase | Fecha meta |\n|---|---|\n", "--hoy", "2026-03-10")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("está dos veces", p.stderr)

    def test_rules_and_subheadings_are_not_alerts(self):
        r = pasos_en_json(INVENTADO + "\n---\n### Calidad\n* * *\n* [ ] Otra alerta\n", "2026-03-10")
        self.assertEqual(r["alertas"], ["Falta la firma del Champion", "Otra alerta"])

    def test_an_alert_that_starts_with_a_number_sign_is_kept(self):
        r = pasos_en_json(INVENTADO + "#3 lote sin liberar\n#urgente falta firma\n", "2026-03-10")
        self.assertEqual(r["alertas"][1:], ["#3 lote sin liberar", "#urgente falta firma"])

    def test_subheadings_between_rows_and_a_double_closing_bar_still_work(self):
        texto = INVENTADO.replace("| Measure | MSA | Pendiente | | |", "### Measure\n| Measure | MSA | Pendiente | | ||")
        texto = texto.replace("| Define | 2026-03-01 |", "|| Define | 2026-03-01 ||")
        self.assertIn("Measure: MSA (Pendiente)", pasos_en_json(texto, "2026-03-10")["siguientes_pasos"])

    def test_an_escaped_bar_stays_inside_its_cell(self):
        texto = INVENTADO.replace("| Measure | MSA |", "| Measure | MSA \\| Gage |")
        r = pasos_en_json(texto, "2026-03-10")
        self.assertIn("Measure: MSA | Gage (Pendiente)", r["siguientes_pasos"])

    def test_a_row_without_bars_inside_a_table_is_reported(self):
        texto = INVENTADO.replace("| Measure | MSA |", "Measure MSA pendiente\n| Measure | MSA |")
        p = correr_pasos(texto, "--hoy", "2026-03-10")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Measure MSA pendiente", p.stderr)

    def test_a_heading_with_three_marks_is_explained(self):
        p = correr_pasos(INVENTADO.replace("## Alertas abiertas", "### Alertas abiertas"), "--hoy", "2026-03-10")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Están escritas con otro nivel de título: Alertas abiertas", p.stdout)


class QueSigue(unittest.TestCase):
    def test_days_alerts_and_open_work_in_phase_order(self):
        r = pasos_en_json(INVENTADO, "2026-03-22")
        self.assertEqual(r["fase_actual"], "Measure")
        self.assertEqual(r["dias_para_la_meta"], 10)
        self.assertEqual(r["fase_segun_calendario"], "Measure")
        self.assertEqual(r["alertas"], ["Falta la firma del Champion"])
        self.assertEqual(r["siguientes_pasos"], ["Define: SIPOC (En curso)", "Measure: MSA (Pendiente)",
                                                 "Measure: Capacidad (Pendiente)"])

    def test_a_late_phase_has_negative_days_and_the_calendar_moves_on(self):
        r = pasos_en_json(INVENTADO, "2026-04-11")
        self.assertEqual(r["dias_para_la_meta"], -10)
        self.assertEqual(r["fase_segun_calendario"], "Analyze")
        self.assertFalse(r["cronograma_vencido"])
        self.assertTrue(pasos_en_json(INVENTADO, "2026-06-01")["cronograma_vencido"])

    def test_the_tollgate_comes_when_nothing_is_open(self):
        r = pasos_en_json(EJEMPLO, "2026-08-14")
        self.assertEqual(r["fase_actual"], "Control")
        self.assertEqual(r["dias_para_la_meta"], -14)
        self.assertTrue(r["cronograma_vencido"])
        self.assertEqual(r["siguientes_pasos"], ["Tollgate de Control"])
        self.assertEqual(r["secciones_que_faltan"], [])

    def test_the_template_invents_no_date_and_has_every_section(self):
        r = pasos_en_json(PLANTILLA, "2026-03-01")
        self.assertIsNone(r["fecha_meta"])
        self.assertIsNone(r["dias_para_la_meta"])
        self.assertFalse(r["cronograma_vencido"])
        self.assertEqual(r["secciones_que_faltan"], [])
        self.assertEqual(r["alertas"], [])
        self.assertEqual(len(r["siguientes_pasos"]), 3)

    def test_an_old_estado_without_the_sections_says_what_is_missing(self):
        r = pasos_en_json("| Fase actual | Define |\n", "2026-03-01")
        self.assertEqual(r["secciones_que_faltan"], ["Cronograma", "Entregables por fase", "Alertas abiertas"])
        self.assertEqual(r["siguientes_pasos"], [])

    def test_bad_date_bad_status_and_missing_file_stop_with_a_message(self):
        for texto, frase in ((INVENTADO.replace("2026-04-01", "01/04/2026"), "AAAA-MM-DD"),
                             (INVENTADO.replace("| En curso |", "| Casi |"), "estado 'Casi'")):
            with self.subTest(frase=frase):
                p = correr_pasos(texto, "--hoy", "2026-03-22")
                self.assertEqual(p.returncode, 1)
                self.assertIn(frase, p.stderr)
                self.assertNotIn("Traceback", p.stderr)
        p = correr_pasos(RAIZ / "no-existe.md")
        self.assertIn("no existe", p.stderr)


class ArchivosEditadosAMano(unittest.TestCase):
    def test_phase_names_ignore_case_and_bold(self):
        texto = INVENTADO.replace("| Fase actual | Measure |", "| Fase actual | **measure** |")
        texto = texto.replace("| Measure | MSA |", "| **measure** | MSA |")
        self.assertIn("Measure: MSA (Pendiente)", pasos_en_json(texto, "2026-03-22")["siguientes_pasos"])

    def test_nothing_is_dropped_in_silence(self):
        casos = (("| Measure | MSA |", "| Medición | MSA |", "no está en el Cronograma"),
                 ("| Measure | MSA |", "|  | MSA |", "no está en el Cronograma"),
                 ("| Measure | MSA |", "Measure | MSA |", "no empieza con"),
                 ("| Fase | Entregable |", "| Etapa | Entregable |", "faltan las columnas: Fase"),
                 ("|---|---|---|---|---|", "", "debajo del encabezado"),
                 ("| Measure | MSA |", "| Measure | MSA | a |", "celdas"))
        for antes, despues, frase in casos:
            with self.subTest(despues=despues):
                p = correr_pasos(INVENTADO.replace(antes, despues, 1), "--hoy", "2026-03-22")
                self.assertEqual(p.returncode, 1)
                self.assertIn(frase, p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_headings_ignore_case_and_no_tollgate_without_deliverables(self):
        texto = INVENTADO.replace("## Entregables por fase", "## Entregables por Fase")
        self.assertEqual(pasos_en_json(texto, "2026-03-22")["secciones_que_faltan"], [])
        r = pasos_en_json(INVENTADO.replace("## Entregables por fase", "## Otra cosa"), "2026-03-22")
        self.assertEqual(r["siguientes_pasos"], [])

    def test_other_bullets_count_as_alerts(self):
        texto = INVENTADO + "- [ ] con guion\n* sin casilla\n* [] casilla vacia\n- [X] cerrada\n"
        self.assertEqual(pasos_en_json(texto, "2026-03-22")["alertas"],
                         ["Falta la firma del Champion", "con guion", "sin casilla", "casilla vacia"])

    def test_a_missing_earlier_date_gives_no_calendar_phase(self):
        r = pasos_en_json(INVENTADO.replace("| Define | 2026-03-01 |", "| Define | |"), "2026-03-22")
        self.assertIsNone(r["fase_segun_calendario"])
        self.assertEqual(r["fases_sin_fecha"], ["Define"])
        self.assertFalse(r["cronograma_vencido"])


class Skills(unittest.TestCase):
    def test_coaching_uses_the_script_and_both_modes_keep_estado_current(self):
        coaching = (RAIZ / ".claude/skills/coaching-greenbelt/SKILL.md").read_text(encoding="utf-8")
        hacer = (RAIZ / ".claude/skills/hacer-y-explicar/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("herramientas/siguientes_pasos.py", coaching)
        for texto in (coaching, hacer):
            self.assertIn("Entregables por fase", texto)


if __name__ == "__main__":
    unittest.main()
