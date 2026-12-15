"""Tests for the tiempo-habil command (issue #175).

Every expected value is worked by hand with the arithmetic in the test. Workday 09:00-18:00 (9 hours), Monday
to Friday. Calendar used: 2026-12-11 is a Friday, 12 Saturday, 14 Monday, 15 Tuesday, 16 Wednesday.
All dates are invented, none comes from proyectos/.
"""
import csv
import datetime
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
JORNADA = ("--hora-inicio", "09:00", "--hora-fin", "18:00")


class TiempoHabil(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar(self, pares, *args, extra=None):
        ruta = Path(self.dir.name) / "datos.csv"
        filas = ["ini,fin,esp"] + [",".join(str(x) for x in (p + ("0",))[:3]) for p in pares]
        ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini",
                               "--fin", "fin", *JORNADA, *args, "--json"], capture_output=True, encoding="utf-8")

    def correr(self, pares, *args):
        p = self.ejecutar(pares, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def horas(self, ini, fin, *args):
        res = self.correr([(ini, fin)], *args)
        return res["resumen"]["media_h"]

    def test_the_calendar_of_these_tests(self):
        dias = [datetime.date(2026, 12, d).weekday() for d in (11, 12, 14, 15, 16)]
        self.assertEqual(dias, [4, 5, 0, 1, 2])

    def test_same_day(self):
        # 10:00 to 15:30 on a Monday: 5.5 hours, 5.5 / 9 = 0.6111 workdays
        res = self.correr([("2026-12-14 10:00", "2026-12-14 15:30")])
        self.assertEqual(res["resumen"]["media_h"], 5.5)
        self.assertEqual(res["resumen"]["media_dias"], 0.6111)

    def test_day_change(self):
        # Monday 16:00 to 18:00 = 2 h, Tuesday 09:00 to 10:00 = 1 h: 3 h
        self.assertEqual(self.horas("2026-12-14 16:00", "2026-12-15 10:00"), 3.0)

    def test_weekend_is_skipped(self):
        # Friday 17:00 to 18:00 = 1 h, Saturday and Sunday 0, Monday 09:00 to 10:00 = 1 h: 2 h
        self.assertEqual(self.horas("2026-12-11 17:00", "2026-12-14 10:00"), 2.0)

    def test_start_on_a_saturday_counts_from_monday_opening(self):
        # Saturday 12:00 to Monday 12:00: only Monday 09:00 to 12:00 = 3 h
        self.assertEqual(self.horas("2026-12-12 12:00", "2026-12-14 12:00"), 3.0)

    def test_holiday_is_skipped(self):
        # Monday 16:00 to Wednesday 10:00 with Tuesday a holiday: 2 + 0 + 1 = 3 h; without the holiday 2 + 9 + 1 = 12 h
        self.assertEqual(self.horas("2026-12-14 16:00", "2026-12-16 10:00", "--festivos", "2026-12-15"), 3.0)
        self.assertEqual(self.horas("2026-12-14 16:00", "2026-12-16 10:00"), 12.0)

    def test_holidays_from_a_file_and_day_first_dates(self):
        ruta = Path(self.dir.name) / "festivos.txt"
        ruta.write_text("15/12/2026\n", encoding="utf-8")
        self.assertEqual(self.horas("14/12/2026 16:00", "16/12/2026 10:00", "--festivos", str(ruta)), 3.0)

    def test_three_full_workdays_are_three_days(self):
        # Monday 09:00 to Wednesday 18:00 = 27 h = 3 workdays
        res = self.correr([("2026-12-14 09:00", "2026-12-16 18:00")])
        self.assertEqual(res["resumen"]["media_h"], 27.0)
        self.assertEqual(res["resumen"]["media_dias"], 3.0)

    def test_other_workdays_and_hours(self):
        # Saturday-only workweek (--dias 6): Saturday 09:00 to 11:00 = 2 h
        p = self.ejecutar([("2026-12-12 09:00", "2026-12-12 11:00")], "--dias", "6")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["resumen"]["media_h"], 2.0)

    def test_pause_column_is_subtracted(self):
        # 5.5 h minus 1.5 h of pause = 4 h
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("ini,fin,esp\n2026-12-14 10:00,2026-12-14 15:30,1.5\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini", "--fin",
                            "fin", *JORNADA, "--pausa", "esp", "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(json.loads(p.stdout)["resumen"]["media_h"], 4.0)

    def test_pause_larger_than_the_time_is_excluded_and_reported(self):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("ini,fin,esp\n2026-12-14 10:00,2026-12-14 11:00,3\n2026-12-14 10:00,2026-12-14 12:00,0\n",
                        encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini", "--fin",
                            "fin", *JORNADA, "--pausa", "esp", "--json"], capture_output=True, encoding="utf-8")
        res = json.loads(p.stdout)
        self.assertEqual(res["registros_excluidos"], 1)
        self.assertIn("pausa", res["auditoria"]["excluidos_del_resumen"][0]["observacion"])
        self.assertEqual(res["resumen"]["n"], 1)

    def test_audit_lists_end_before_start_blank_and_unreadable_and_keeps_them_out_of_the_summary(self):
        pares = [("2026-12-14 10:00", "2026-12-14 12:00"),   # row 2, 2 h
                 ("2026-12-15 10:00", "2026-12-14 10:00"),   # row 3, end before start
                 ("", "2026-12-14 10:00"),                   # row 4, blank
                 ("ayer", "2026-12-14 10:00"),               # row 5, unreadable
                 ("2026-12-14 10:00", "2026-12-14 14:00")]   # row 6, 4 h
        res = self.correr(pares)
        self.assertEqual((res["registros_leidos"], res["registros_en_el_resumen"], res["registros_excluidos"]), (5, 2, 3))
        self.assertEqual(res["resumen"]["media_h"], 3.0)
        motivos = {d["fila"]: d["observacion"] for d in res["auditoria"]["excluidos_del_resumen"]}
        self.assertEqual(sorted(motivos), [3, 4, 5])
        self.assertIn("anterior al inicio", motivos[3])
        self.assertIn("vacía", motivos[4])
        self.assertIn("ilegible", motivos[5])
        self.assertIn("3 de 5", res["aviso"])
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 2)

    def test_a_typo_of_many_years_is_excluded(self):
        res = self.correr([("2026-12-14 10:00", "2026-12-14 12:00"), ("2026-12-14 10:00", "2206-12-14 12:00")])
        self.assertEqual(res["registros_excluidos"], 1)
        self.assertIn("error de captura", res["auditoria"]["excluidos_del_resumen"][0]["observacion"])

    def test_threshold_flags_but_keeps_the_record_and_gives_the_summary_without_it(self):
        # 2 h and 90 h (Dec 1 Tue 09:00 to Dec 14 Mon 18:00 = 10 workdays x 9 h). Threshold 40 h
        pares = [("2026-12-14 10:00", "2026-12-14 12:00"), ("2026-12-01 09:00", "2026-12-14 18:00")]
        res = self.correr(pares, "--umbral", "40")
        self.assertEqual(res["registros_sobre_el_umbral"], 1)
        self.assertEqual(res["resumen"]["n"], 2)
        self.assertEqual(res["resumen"]["media_h"], 46.0)
        self.assertEqual(res["resumen_sin_sobre_umbral"]["media_h"], 2.0)
        self.assertEqual(res["auditoria"]["sobre_el_umbral"][0]["horas_habiles"], 90.0)

    def test_no_valid_record_is_an_error_and_not_a_summary(self):
        p = self.ejecutar([("", ""), ("ayer", "hoy")])
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no hay tiempo que resumir", p.stderr)
        self.assertNotIn("resumen", p.stdout)

    def test_output_file_has_every_record(self):
        salida = Path(self.dir.name) / "salida.csv"
        self.correr([("2026-12-14 10:00", "2026-12-14 12:00"), ("", "2026-12-14 10:00")], "--salida", str(salida))
        with salida.open(encoding="utf-8-sig", newline="") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual([x["fila"] for x in filas], ["2", "3"])
        self.assertEqual(filas[0]["horas_habiles"], "2.0")
        self.assertIn("vacía", filas[1]["observacion"])

    def test_bad_arguments_are_clear_errors(self):
        for args, texto in ((("--dias", "9"), "--dias"), (("--festivos", "no-es-fecha"), "festivo"),
                            (("--hora-inicio", "25:00", "--hora-fin", "18:00"), "hora válida")):
            with self.subTest(args=args):
                ruta = Path(self.dir.name) / "datos.csv"
                ruta.write_text("ini,fin\n2026-12-14 10:00,2026-12-14 12:00\n", encoding="utf-8")
                extra = args if "--hora-inicio" in args else (*JORNADA, *args)
                p = subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini",
                                    "--fin", "fin", *extra], capture_output=True, encoding="utf-8")
                self.assertNotEqual(p.returncode, 0)
                self.assertIn(texto, p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_documented_in_the_guide_and_the_skill(self):
        for ruta in ("conocimiento/guia-herramientas-estadisticas.md", ".claude/skills/analisis-estadistico/SKILL.md"):
            with self.subTest(archivo=ruta):
                self.assertIn("tiempo-habil", (RAIZ / ruta).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
