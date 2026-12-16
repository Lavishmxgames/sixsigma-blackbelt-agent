"""QA tests for `tiempo-habil` (issue #175): an independent reference and messy input. All data is invented.

The reference is a minute by minute count written with plain datetime, so it shares no code with the tool.
Calendar of January 2026: Mon 5, Tue 6, Wed 7, Thu 8, Fri 9, Sat 10, Sun 11, Mon 12, Tue 13.
Row numbers are file rows: row 1 is the header.
"""
import datetime as dt
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


def horas_por_minuto(a, b, dias, s0, s1, festivos):
    """Working hours by walking minute by minute: a minute counts when its weekday works, it is not a
    holiday and it lies in [s0, s1) minutes of the day."""
    total, t = 0, a
    while t < b:
        m = t.hour * 60 + t.minute
        if t.weekday() in dias and t.date() not in festivos and s0 <= m < s1:
            total += 1
        t += dt.timedelta(minutes=1)
    return total / 60


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar_archivo(self, ruta, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini",
                               "--fin", "fin", *args, "--json"], capture_output=True, encoding="utf-8")

    def correr(self, texto, *args, nombre="datos.csv"):
        ruta = Path(self.dir.name) / nombre
        ruta.write_text(texto, encoding="utf-8")
        p = self.ejecutar_archivo(ruta, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)


class ContraReferenciaIndependiente(Base):
    CALENDARIOS = (
        # (weekdays Monday=0, minute start, minute end, holidays, arguments)
        ((0, 1, 2, 3, 4), 540, 1020, {dt.date(2026, 1, 12), dt.date(2026, 1, 20)},
         ["--festivos", "2026-01-12", "2026-01-20"]),
        ((1, 2, 3, 6), 600, 1290, {dt.date(2026, 1, 13)},
         ["--dias", "mar-jue", "dom", "--hora-inicio", "10:00", "--hora-fin", "21:30", "--festivos", "2026-01-13"]),
        ((4, 5, 6, 0), 0, 1440, set(), ["--dias", "vie-lun", "--hora-inicio", "00:00", "--hora-fin", "24:00"]),
    )

    def test_random_records_match_the_minute_by_minute_count(self):
        azar = random.Random(175)
        for dias, s0, s1, festivos, args in self.CALENDARIOS:
            datos = []
            for _ in range(40):
                a = dt.datetime(2026, 1, 1) + dt.timedelta(minutes=azar.randint(0, 60 * 24 * 25))
                b = a + dt.timedelta(minutes=azar.choice([azar.randint(0, 300), azar.randint(0, 60 * 24 * 10)]))
                datos.append((a, b))
            # The end is written day first and the start in ISO, so both formats are exercised
            texto = "ini,fin\n" + "".join(f"{a:%Y-%m-%d %H:%M},{b:%d/%m/%Y %H:%M}\n" for a, b in datos)
            res = self.correr(texto, *args)
            self.assertEqual(res["auditoria"]["registros_en_el_resumen"], len(datos))
            for (a, b), reg in zip(datos, res["registros"]):
                with self.subTest(dias=dias, inicio=a, fin=b):
                    self.assertAlmostEqual(reg["horas_habiles"], horas_por_minuto(a, b, dias, s0, s1, festivos), places=3)


class DatosSucios(Base):
    def test_row_numbers_follow_the_file_when_there_is_a_blank_line(self):
        # Line 3 is blank, so the next records are on lines 4 and 5
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n\n2026-01-06 10:00,mala\n"
                          "2026-01-06 10:00,2026-01-05 10:00\n")
        self.assertEqual([x["fila"] for x in res["registros"]], [2, 4, 5])
        self.assertEqual(res["auditoria"]["fechas_ilegibles"]["detalle"][0]["fila"], 4)
        self.assertEqual(res["auditoria"]["fin_antes_inicio"]["detalle"][0]["fila"], 5)

    def test_short_row_is_an_empty_date_and_is_reported(self):
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05 10:00\n")
        self.assertEqual(res["auditoria"]["registros_en_el_resumen"], 1)
        self.assertEqual([(d["fila"], d["columna"]) for d in res["auditoria"]["fechas_vacias"]["detalle"]], [(3, "fin")])

    def test_row_longer_than_the_header_stops_with_a_clear_message(self):
        ruta = Path(self.dir.name) / "largo.csv"
        ruta.write_text("ini,fin\n2026-01-05 10:00,2026-01-05 12:00,extra\n", encoding="utf-8")
        p = self.ejecutar_archivo(ruta)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("tiene 3 columnas y el encabezado tiene 2", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_semicolon_file_with_decimal_comma_pause(self):
        res = self.correr("ini;fin;p\n2026-01-05 15:00;2026-01-06 11:00;1,5\n05/01/2026 15:00;06/01/2026 11:00;0,5\n",
                          "--pausas", "p")
        self.assertEqual([x["horas_habiles"] for x in res["registros"]], [2.5, 3.5])

    def test_text_formats_that_are_not_read_are_listed_and_never_guessed(self):
        # ISO with T and seconds are read. A time zone, AM/PM, a dash day first, a month 13
        # and an Excel serial number as text are unreadable: out of the summary and listed
        texto = ("ini,fin\n"
                 "2026-01-05T09:00:30,2026-01-05T10:00\n"                # row 2 read
                 "2026-01-05 09:00Z,2026-01-05 10:00\n"                  # row 3
                 "2026-01-05 09:00 AM,2026-01-05 10:00\n"                # row 4
                 "05-01-2026 09:00,2026-01-05 10:00\n"                   # row 5
                 "2026-13-05 09:00,2026-01-05 10:00\n"                   # row 6
                 "2026-01-05 09:00:00.000,2026-01-05 10:00\n"            # row 7 (fraction of a second: read)
                 "46027.5,2026-01-05 10:00\n")                           # row 8
        res = self.correr(texto)
        self.assertEqual(res["auditoria"]["registros_en_el_resumen"], 2)
        self.assertEqual([d["fila"] for d in res["auditoria"]["fechas_ilegibles"]["detalle"]], [3, 4, 5, 6, 8])
        self.assertTrue(any("NO están en el resumen" in a for a in res["avisos"]))

    def test_slash_date_is_day_first(self):
        # 03/04/2026 is 3 April (a Friday), not March 4. With every day working: 10:00 to 12:00 = 2 h
        res = self.correr("ini,fin\n03/04/2026 10:00,03/04/2026 12:00\n", "--dias", "lun-dom")
        self.assertEqual(res["registros"][0]["inicio"], "2026-04-03 10:00:00")

    def test_pause_edge_values(self):
        # Row 2 inf, row 3 nan, row 4 pause equal to the time (0 h left), row 5 pause bigger by a tiny rounding
        # error (accepted), row 6 overflow 1e400, row 7 blank spaces, row 8 pause on a record with 0 working hours
        texto = ("ini,fin,p\n" + "2026-01-05 10:00,2026-01-05 12:00,inf\n" * 1 + "2026-01-05 10:00,2026-01-05 12:00,nan\n"
                 "2026-01-05 10:00,2026-01-05 12:00,2\n2026-01-05 10:00,2026-01-05 12:00,2.0000000001\n"
                 "2026-01-05 10:00,2026-01-05 12:00,1e400\n2026-01-05 10:00,2026-01-05 12:00, \n"
                 "2026-01-05 18:00,2026-01-05 19:00,0.5\n")
        res = self.correr(texto, "--pausas", "p")
        estados = [x["estado"] for x in res["registros"]]
        self.assertEqual(estados[2:4], ["ok", "ok"])
        self.assertEqual([x["horas_habiles"] for x in res["registros"][2:4]], [0.0, 0.0])
        for i in (0, 1, 4, 5, 6):
            self.assertIsNone(res["registros"][i]["horas_habiles"], estados[i])
        self.assertEqual(res["auditoria"]["registros_en_el_resumen"], 2)
        self.assertTrue(any("NO están en el resumen" in a for a in res["avisos"]))

    def test_threshold_is_strictly_greater(self):
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05 10:00,2026-01-05 12:01\n",
                          "--umbral-horas", "2")
        self.assertEqual([d["fila"] for d in res["auditoria"]["sobre_umbral"]["detalle"]], [3])
        self.assertEqual(res["resumen_sin_sobre_umbral"]["n"], 1)

    def test_all_over_the_threshold_gives_no_summary_without_them(self):
        res = self.correr("ini,fin\n2026-01-05 09:00,2026-01-09 17:00\n", "--umbral-horas", "5")
        self.assertIsNone(res["resumen_sin_sobre_umbral"])
        self.assertEqual(res["resumen_horas_habiles"]["n"], 1)
        self.assertIsNone(res["resumen_horas_habiles"]["desv_est"])

    def test_zero_working_time_is_a_valid_record(self):
        # Sat 10:00 to 12:00 and a start equal to the end: both are 0 h and stay in the summary
        res = self.correr("ini,fin\n2026-01-10 10:00,2026-01-10 12:00\n2026-01-05 10:00,2026-01-05 10:00\n")
        self.assertEqual(res["auditoria"]["registros_en_el_resumen"], 2)
        self.assertEqual(res["resumen_horas_habiles"]["maximo"], 0.0)

    def test_an_empty_unreadable_and_blank_pause_each_warn_not_silently_drop(self):
        res = self.correr("ini,fin,p\n2026-01-05 10:00,2026-01-05 12:00,\n2026-01-05 10:00,2026-01-05 12:00,1\n",
                          "--pausas", "p")
        self.assertTrue(any("están vacías" in a for a in res["avisos"]))

    def test_non_round_hours_by_hand(self):
        # Mon 09:20 to 17:00 = 7 h 40 min = 7.666667 h; Tue 09:00 to 10:45 = 1.75 h; total 9.416667 h
        # days = 9.416667 / 8 = 1.177083
        res = self.correr("ini,fin\n2026-01-05 09:20,2026-01-06 10:45\n")
        self.assertAlmostEqual(res["registros"][0]["horas_habiles"], 9.416667, places=4)
        self.assertAlmostEqual(res["registros"][0]["dias_habiles"], 1.177083, places=4)

    def test_duplicate_holidays_and_holidays_far_from_the_data_change_nothing(self):
        res = self.correr("ini,fin\n2026-01-09 16:00,2026-01-13 10:00\n", "--festivos", "2026-01-12", "2026-01-12",
                          "2030-01-01", "1999-12-31")
        self.assertEqual(res["registros"][0]["horas_habiles"], 2.0)


class ExcelMezclado(Base):
    def test_xlsx_with_real_dates_text_dates_serial_numbers_and_blanks(self):
        ruta = Path(self.dir.name) / "mezcla.xlsx"
        pd.DataFrame({"ini": [dt.datetime(2026, 1, 5, 10), "2026-01-05 10:00", "05/01/2026 10:00", 46027.4166, None,
                              "  2026-01-05 10:00  ", dt.time(10, 0)],
                      "fin": [dt.datetime(2026, 1, 5, 12)] * 7}).to_excel(ruta, index=False)
        p = self.ejecutar_archivo(ruta)
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual([x["horas_habiles"] for x in res["registros"]], [2.0, 2.0, 2.0, None, None, 2.0, None])
        self.assertEqual([(d["fila"], d["columna"]) for d in res["auditoria"]["fechas_ilegibles"]["detalle"]],
                         [(5, "ini"), (8, "ini")])
        self.assertEqual([(d["fila"], d["columna"]) for d in res["auditoria"]["fechas_vacias"]["detalle"]], [(6, "ini")])

    def test_xlsx_with_a_blank_row_in_the_middle_is_reported(self):
        ruta = Path(self.dir.name) / "hueco.xlsx"
        pd.DataFrame({"ini": pd.to_datetime(["2026-01-05 10:00", None, "2026-01-06 10:00"]),
                      "fin": pd.to_datetime(["2026-01-05 12:00", None, "2026-01-06 12:00"])}).to_excel(ruta, index=False)
        res = json.loads(self.ejecutar_archivo(ruta).stdout)
        self.assertEqual((res["auditoria"]["registros_leidos"], res["auditoria"]["registros_en_el_resumen"]), (3, 2))

    def test_xlsx_dates_without_time_warn_in_both_columns(self):
        ruta = Path(self.dir.name) / "dias.xlsx"
        pd.DataFrame({"ini": pd.to_datetime(["2026-01-05", "2026-01-09"]),
                      "fin": pd.to_datetime(["2026-01-06", "2026-01-12"])}).to_excel(ruta, index=False)
        res = json.loads(self.ejecutar_archivo(ruta).stdout)
        self.assertEqual(sum("no traen hora" in a for a in res["avisos"]), 2)


class HuecosCorregidos(Base):
    """Defects found by QA, now fixed: dates without hour in a mixed column, strict day names, fractions of a
    second and the error when every pause is unreadable. Each test failed against the code before the fix."""

    def test_a_column_with_some_dates_without_time_warns(self):
        # Row 3 start has no time: it counts from 09:00 of Monday (8 h) and the record gives 11 h, with no warning
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05,2026-01-06 12:00\n")
        self.assertTrue(any("hora" in a and "'ini'" in a for a in res["avisos"]), res["avisos"])

    def test_a_day_range_with_two_dashes_is_rejected(self):
        # "lun-mar-mie" is read as lun-mar and the word after the second dash is dropped
        ruta = Path(self.dir.name) / "d.csv"
        ruta.write_text("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n", encoding="utf-8")
        p = self.ejecutar_archivo(ruta, "--dias", "lun-mar-mie")
        self.assertNotEqual(p.returncode, 0)

    def test_mixed_column_names_how_many_and_which_rows(self):
        # Rows 3 and 5 have no hour in the start, row 4 has a typed 00:00 (the hour was captured: not flagged)
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05,2026-01-06 12:00\n"
                          "2026-01-06 00:00,2026-01-06 12:00\n07/01/2026,2026-01-07 12:00\n")
        aviso = [a for a in res["avisos"] if "'ini'" in a and "no traen hora" in a]
        self.assertEqual(len(aviso), 1, res["avisos"])
        self.assertIn("2 fechas", aviso[0])
        self.assertIn("filas 3, 5", aviso[0])
        det = res["auditoria"]["fechas_sin_hora"]
        self.assertEqual(det["cantidad"], 2)
        self.assertEqual([(d["fila"], d["columna"]) for d in det["detalle"]], [(3, "ini"), (5, "ini")])

    def test_a_midnight_end_without_hour_also_warns(self):
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05 10:00,2026-01-06\n")
        self.assertTrue(any("'fin'" in a and "filas 3" in a for a in res["avisos"]), res["avisos"])

    def test_dates_with_hours_have_no_sin_hora_warning(self):
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n2026-01-05 11:30,2026-01-06 12:00\n")
        self.assertEqual(res["auditoria"]["fechas_sin_hora"]["cantidad"], 0)
        self.assertFalse(any("no traen hora" in a for a in res["avisos"]), res["avisos"])

    def test_milliseconds_are_read(self):
        res = self.correr("ini,fin\n2026-01-05 10:00:00.000,2026-01-05 12:30:00.500\n"
                          "2026-01-05T09:00:00.25,05/01/2026 11:00:00.000\n")
        self.assertEqual(res["auditoria"]["fechas_ilegibles"]["cantidad"], 0)
        self.assertAlmostEqual(res["registros"][0]["horas_habiles"], 2.5 + 0.5 / 3600, places=4)
        self.assertAlmostEqual(res["registros"][1]["horas_habiles"], 2 - 0.25 / 3600, places=4)

    def test_day_names_are_strict(self):
        ruta = Path(self.dir.name) / "d.csv"
        ruta.write_text("ini,fin\n2026-01-05 10:00,2026-01-05 12:00\n", encoding="utf-8")
        for malo in ("marzo", "lun-mar-mie", "lunxx", "lun-"):
            p = self.ejecutar_archivo(ruta, "--dias", malo)
            self.assertNotEqual(p.returncode, 0, malo)
            self.assertIn("Error", p.stderr, malo)
        for bueno in ("lunes-viernes", "Miércoles", "sab", "vie-lun"):
            self.assertEqual(self.ejecutar_archivo(ruta, "--dias", bueno).returncode, 0, bueno)

    def test_all_pauses_unreadable_error_mentions_the_pauses(self):
        ruta = Path(self.dir.name) / "p.csv"
        ruta.write_text("ini,fin,espera\n2026-01-05 10:00,2026-01-05 12:00,abc\n"
                        "2026-01-05 10:00,2026-01-05 13:00,xyz\n", encoding="utf-8")
        p = self.ejecutar_archivo(ruta, "--pausas", "espera")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("pausa", p.stderr)
        self.assertIn("columnas de pausa ('espera')", p.stderr)


if __name__ == "__main__":
    unittest.main()
