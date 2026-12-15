"""Tests for `tiempo-habil`: working hours and days between two dates, and the audit of the records (issue #175).

All data is invented. Calendar of January 2026 (checked by hand): Mon 5, Tue 6, Wed 7, Thu 8, Fri 9, Sat 10,
Sun 11, Mon 12, Tue 13. Default workday of the tests: Monday to Friday, 09:00 to 17:00 (8 hours).
Row numbers are file rows: row 1 is the header, the first data row is row 2.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
JORNADA = ["--dias", "lun-vie", "--hora-inicio", "09:00", "--hora-fin", "17:00"]


class TiempoHabil(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar(self, texto, *args, nombre="datos.csv"):
        ruta = Path(self.dir.name) / nombre
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), *args, "--json"],
                              capture_output=True, encoding="utf-8")

    def correr(self, texto, *args):
        p = self.ejecutar(texto, "--inicio", "ini", "--fin", "fin", *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def horas(self, ini, fin, *args):
        res = self.correr(f"ini,fin\n{ini},{fin}\n", *JORNADA, *args)
        return res["registros"][0]["horas_habiles"], res["registros"][0]["dias_habiles"]

    # Hand-computed values, one rule each
    def test_same_day(self):
        # Mon 10:00 to 12:30 = 2.5 h = 2.5 / 8 days
        self.assertEqual(self.horas("2026-01-05 10:00", "2026-01-05 12:30"), (2.5, 0.3125))

    def test_day_change(self):
        # Mon 15:00 to 17:00 = 2 h, Tue 09:00 to 11:00 = 2 h
        self.assertEqual(self.horas("2026-01-05 15:00", "2026-01-06 11:00"), (4.0, 0.5))

    def test_weekend_is_skipped(self):
        # Fri 16:00 to 17:00 = 1 h, Sat and Sun 0, Mon 09:00 to 10:00 = 1 h
        self.assertEqual(self.horas("2026-01-09 16:00", "2026-01-12 10:00"), (2.0, 0.25))

    def test_holiday_is_skipped(self):
        # With Monday 12 as a holiday: Fri 1 h + Tue 09:00 to 10:00 = 1 h. Without it: 1 + 8 + 1 = 10 h
        self.assertEqual(self.horas("2026-01-09 16:00", "2026-01-13 10:00", "--festivos", "2026-01-12"), (2.0, 0.25))
        self.assertEqual(self.horas("2026-01-09 16:00", "2026-01-13 10:00"), (10.0, 1.25))

    def test_a_holiday_on_a_weekend_changes_nothing(self):
        self.assertEqual(self.horas("2026-01-09 16:00", "2026-01-12 10:00", "--festivos", "2026-01-10"), (2.0, 0.25))

    def test_full_week_and_times_outside_the_workday(self):
        # Mon 09:00 to next Mon 09:00 = Mon to Fri = 5 x 8 = 40 h
        self.assertEqual(self.horas("2026-01-05 09:00", "2026-01-12 09:00"), (40.0, 5.0))
        # Sat 12:00 to Mon 11:00 = 2 h (Monday 09:00 to 11:00)
        self.assertEqual(self.horas("2026-01-10 12:00", "2026-01-12 11:00"), (2.0, 0.25))
        # Mon 07:00 to 12:00 = 3 h (the workday starts at 09:00); Mon 16:00 to 20:00 = 1 h
        self.assertEqual(self.horas("2026-01-05 07:00", "2026-01-05 12:00"), (3.0, 0.375))
        self.assertEqual(self.horas("2026-01-05 16:00", "2026-01-05 20:00"), (1.0, 0.125))
        # Entirely after hours, and entirely on a Sunday: 0
        self.assertEqual(self.horas("2026-01-05 18:00", "2026-01-05 22:00"), (0.0, 0.0))
        self.assertEqual(self.horas("2026-01-11 10:00", "2026-01-11 15:00"), (0.0, 0.0))

    def test_a_typo_of_centuries_is_fast_and_exact(self):
        # A century of difference is counted with whole-day arithmetic: it ends fast and lands over the threshold
        res = self.correr("ini,fin\n1926-01-04 09:00,2026-01-05 09:00\n", *JORNADA, "--umbral-horas", "1000")
        self.assertEqual(res["auditoria"]["sobre_umbral"]["cantidad"], 1)

    def test_custom_workday_with_saturday(self):
        # Mon to Sat, 08:00 to 12:00 (4 h a day). Fri 11:00 to Sat 10:00 = 1 h + 2 h = 3 h = 0.75 days
        res = self.correr("ini,fin\n2026-01-09 11:00,2026-01-10 10:00\n", "--dias", "lun", "mar", "mie", "jue", "vie",
                          "sab", "--hora-inicio", "08:00", "--hora-fin", "12:00")
        self.assertEqual((res["registros"][0]["horas_habiles"], res["registros"][0]["dias_habiles"]), (3.0, 0.75))
        self.assertEqual(res["jornada"]["horas_por_dia"], 4.0)
        self.assertEqual(res["jornada"]["dias"], ["lun", "mar", "mie", "jue", "vie", "sab"])

    def test_pause_columns_are_subtracted(self):
        # Mon 15:00 to Tue 11:00 = 4 h, minus 1.5 h and 0.5 h of pause = 2 h
        res = self.correr("ini,fin,p1,p2\n2026-01-05 15:00,2026-01-06 11:00,1.5,0.5\n", *JORNADA,
                          "--pausas", "p1", "p2")
        self.assertEqual(res["registros"][0]["horas_habiles"], 2.0)

    def test_blank_pause_is_zero_and_the_report_says_so(self):
        res = self.correr("ini,fin,p1\n2026-01-05 15:00,2026-01-06 11:00,\n2026-01-05 10:00,2026-01-05 12:00,1\n",
                          *JORNADA, "--pausas", "p1")
        self.assertEqual([x["horas_habiles"] for x in res["registros"]], [4.0, 1.0])
        self.assertTrue(any("1 celdas de la pausa 'p1' están vacías" in a for a in res["avisos"]))

    # Audit
    TEXTO = ("ini,fin\n"
             "2026-01-05 10:00,2026-01-05 12:30\n"      # row 2: 2.5 h
             "2026-01-05 15:00,2026-01-06 11:00\n"      # row 3: 4 h
             "2026-01-09 16:00,2026-01-12 10:00\n"      # row 4: 2 h
             "2026-01-06 10:00,2026-01-05 10:00\n"      # row 5: end before start
             "2026-01-06 10:00,\n"                      # row 6: empty end
             ",2026-01-06 10:00\n"                      # row 7: empty start
             "2026-01-06 10:00,mañana\n"                # row 8: unreadable end
             "2026-01-05 09:00,2026-01-12 09:00\n")     # row 9: 40 h, over the threshold of 24

    def test_audit_counts_and_lists_without_dropping_silently(self):
        res = self.correr(self.TEXTO, *JORNADA, "--umbral-horas", "24")
        aud = res["auditoria"]
        self.assertEqual((aud["registros_leidos"], aud["registros_en_el_resumen"], aud["registros_fuera_del_resumen"]),
                         (8, 4, 4))
        self.assertEqual([d["fila"] for d in aud["fin_antes_inicio"]["detalle"]], [5])
        self.assertEqual(aud["fin_antes_inicio"]["cantidad"], 1)
        self.assertEqual([(d["fila"], d["columna"]) for d in aud["fechas_vacias"]["detalle"]], [(6, "fin"), (7, "ini")])
        self.assertEqual([(d["fila"], d["valor"]) for d in aud["fechas_ilegibles"]["detalle"]], [(8, "mañana")])
        self.assertEqual(aud["sobre_umbral"]["cantidad"], 1)
        self.assertEqual(aud["sobre_umbral"]["detalle"][0]["fila"], 9)
        self.assertTrue(any("NO están en el resumen" in a for a in res["avisos"]))
        self.assertTrue(any("SÍ están en el resumen" in a for a in res["avisos"]))
        # The empty and unreadable cells are also in the generic report of ignored cells (issue #45)
        self.assertEqual([(d["columna"], d["fila"]) for d in res["filas_ignoradas"]["detalle"]],
                         [("fin", 6), ("fin", 8), ("ini", 7)])

    def test_summary_values(self):
        res = self.correr(self.TEXTO, *JORNADA, "--umbral-horas", "24")
        # In the summary: 2.5, 4, 2 and 40 (rows 2, 3, 4 and 9). Mean 48.5 / 4 = 12.125, median (2.5 + 4) / 2 = 3.25
        h = res["resumen_horas_habiles"]
        self.assertEqual((h["n"], h["media"], h["mediana"], h["minimo"], h["maximo"]), (4, 12.125, 3.25, 2.0, 40.0))
        self.assertEqual(res["resumen_dias_habiles"]["media"], 1.5156)  # 12.125 / 8 = 1.515625
        # Without the record over the threshold: 2.5, 4, 2. Mean 8.5 / 3 = 2.8333, sample sd = sqrt(2.16667 / 2)
        s = res["resumen_sin_sobre_umbral"]
        self.assertEqual((s["n"], s["media"], s["mediana"]), (3, 2.8333, 2.5))
        self.assertAlmostEqual(s["desv_est"], 1.0408, places=4)

    def test_without_threshold_it_says_so(self):
        res = self.correr(self.TEXTO, *JORNADA)
        self.assertEqual(res["auditoria"]["sobre_umbral"]["umbral_horas_habiles"], None)
        self.assertIn("No se indicó --umbral-horas", res["auditoria"]["nota"])
        self.assertNotIn("resumen_sin_sobre_umbral", res)

    def test_invalid_pause_leaves_the_record_out_of_the_summary(self):
        # Row 2: 4 h, pause 1 -> 3 h. Row 3: pause "x" unreadable. Row 4: pause -1. Row 5: pause 9 h on a 1 h record.
        texto = ("ini,fin,p\n2026-01-05 15:00,2026-01-06 11:00,1\n2026-01-05 15:00,2026-01-06 11:00,x\n"
                 "2026-01-05 15:00,2026-01-06 11:00,-1\n2026-01-05 16:00,2026-01-05 17:00,9\n")
        res = self.correr(texto, *JORNADA, "--pausas", "p")
        self.assertEqual(res["resumen_horas_habiles"]["n"], 1)
        self.assertEqual(res["resumen_horas_habiles"]["media"], 3.0)
        self.assertEqual([d["fila"] for d in res["auditoria"]["pausas_invalidas"]["detalle"]], [3, 4, 5])

    def test_slash_dates_are_day_first_and_excel_dates_work(self):
        self.assertEqual(self.horas("05/01/2026 15:00", "06/01/2026 11:00"), (4.0, 0.5))
        ruta = Path(self.dir.name) / "datos.xlsx"
        pd.DataFrame({"ini": pd.to_datetime(["2026-01-09 16:00", None]),
                      "fin": pd.to_datetime(["2026-01-12 10:00", "2026-01-12 10:00"])}).to_excel(ruta, index=False)
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), "tiempo-habil", str(ruta), "--inicio", "ini", "--fin",
                            "fin", *JORNADA, "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res["registros"][0]["horas_habiles"], 2.0)
        self.assertEqual([(d["fila"], d["columna"]) for d in res["auditoria"]["fechas_vacias"]["detalle"]], [(3, "ini")])

    def test_dates_without_time_are_warned(self):
        res = self.correr("ini,fin\n2026-01-05,2026-01-06\n", *JORNADA)
        self.assertTrue(any("no traen hora" in a for a in res["avisos"]))

    def test_defaults_are_said(self):
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:30\n")
        for opcion in ("--dias", "--hora-inicio", "--hora-fin"):
            self.assertTrue(any(f"No se indicó {opcion}" in a for a in res["avisos"]), res["avisos"])
        self.assertTrue(any("No se indicaron festivos" in a for a in res["avisos"]))
        self.assertEqual(res["jornada"]["hora_inicio"], "09:00")

    def test_each_default_used_is_warned_and_only_those(self):
        # Only the start is given: the end 17:00 and the days Monday to Friday are defaults and must be said
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:30\n", "--hora-inicio", "08:00")
        avisos = " ".join(res["avisos"])
        self.assertIn("No se indicó --hora-fin: se usó 17:00", avisos)
        self.assertIn("No se indicó --dias: se usó lunes a viernes", avisos)
        self.assertNotIn("No se indicó --hora-inicio", avisos)
        res = self.correr("ini,fin\n2026-01-05 10:00,2026-01-05 12:30\n", *JORNADA)
        self.assertFalse(any("No se indicó --" in a for a in res["avisos"]), res["avisos"])

    def test_holidays_accept_only_the_documented_format(self):
        for texto in ("12/01/2026", "2026-01-12 10:00", "2026-1-12", "2026-13-40"):
            with self.subTest(texto=texto):
                p = self.ejecutar("ini,fin\n2026-01-05 10:00,2026-01-05 12:30\n", "--inicio", "ini", "--fin", "fin",
                                  "--festivos", texto)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn("AAAA-MM-DD", p.stderr)

    def test_output_file_has_every_record_and_is_not_overwritten(self):
        salida = Path(self.dir.name) / "salida.csv"
        self.correr(self.TEXTO, *JORNADA, "--salida", str(salida))
        df = pd.read_csv(salida, encoding="utf-8-sig")
        self.assertEqual(len(df), 8)
        self.assertEqual(df.loc[df["fila"] == 5, "estado"].iloc[0], "fin_antes_inicio")
        self.assertEqual(df.loc[df["fila"] == 3, "horas_habiles"].iloc[0], 4.0)
        p = self.ejecutar(self.TEXTO, "--inicio", "ini", "--fin", "fin", "--salida", str(salida))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("ya existe", p.stderr)

    def test_clear_errors_in_spanish(self):
        casos = (
            (("--inicio", "ini", "--fin", "nada"), "no existe la columna 'nada'"),
            (("--inicio", "ini", "--fin", "ini"), "la misma columna"),
            (("--inicio", "ini", "--fin", "fin", "--hora-inicio", "17:00", "--hora-fin", "09:00"), "posterior"),
            (("--inicio", "ini", "--fin", "fin", "--hora-inicio", "9am"), "no es una hora válida"),
            (("--inicio", "ini", "--fin", "fin", "--dias", "lunes", "xyz"), "no es un día de la semana"),
            (("--inicio", "ini", "--fin", "fin", "--festivos", "navidad"), "no se puede leer"),
            (("--inicio", "ini", "--fin", "fin", "--umbral-horas", "0"), "mayor que 0"),
        )
        for args, mensaje in casos:
            with self.subTest(args=args):
                p = self.ejecutar("ini,fin\n2026-01-05 10:00,2026-01-05 12:30\n", *args)
                self.assertNotEqual(p.returncode, 0)
                self.assertIn(mensaje, p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_no_calculable_record_stops_with_the_counts(self):
        p = self.ejecutar("ini,fin\n2026-01-06 10:00,2026-01-05 10:00\n,2026-01-05 10:00\n",
                          "--inicio", "ini", "--fin", "fin", *JORNADA)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("ningún registro tiene un tiempo que se pueda calcular", p.stderr)
        self.assertIn("1 fechas vacías", p.stderr)
        self.assertIn("1 con fin antes del inicio", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_no_warnings_on_stderr(self):
        p = self.ejecutar(self.TEXTO, "--inicio", "ini", "--fin", "fin", *JORNADA)
        self.assertNotIn("Warning", p.stderr)


if __name__ == "__main__":
    unittest.main()
