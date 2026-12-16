"""Tests of herramientas/leer_mpx.py (issue #202). Every .mpx is invented and built here, with the layout of a
Minitab project: a ZIP of JSON files with a UTF-8 BOM and entry names that start with "/"."""
import csv
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "leer_mpx.py"
FALTANTE = 1.23456e30
sys.path.insert(0, str(RAIZ / "herramientas"))

import leer_mpx  # noqa: E402


def columna(numero, nombre, datos, estilo=0):
    """A worksheet column; text if the values are strings."""
    texto = any(isinstance(x, str) for x in datos)
    formato = {"ClassId": 18} if texto else {"ClassId": 17, "Numeric": estilo}
    cuerpo = {"CellCt": len(datos), "ColCt": 1, ("TextData" if texto else "NumericData"): datos}
    return {"VarId": {"VarId": numero}, "WorksheetVarBody": {
        "Name": nombre, "Compressed": False, "Format": {"Key": 3 if texto else 1, "Value": formato},
        "VarData": {"Data": 2 if texto else 1, "VarDataBody": cuerpo}}}


def frase(base, *valores):
    return {"Value": {"Base": base, "SentenceValues": [{"Value": v} for v in valores]}}


def partes_de_ejemplo(columnas, salidas=(), nombre_hoja="Datos"):
    return {
        "/project_metadata_3.json": {
            "Worksheets": {"Items": [{"Id": "h1", "Name": nombre_hoja, "Uri": "/sheets/0/sheet"}]},
            "Commands": {"Items": [{"InputWorksheet": "h1", "OutputGroups": [
                {"Title": "Estadísticas: Peso", "Uri": "/commands/0/groups/1/group"}]}] if salidas else []}},
        "/sheets/0/sheet.json": {"Version": leer_mpx.VERSION_PROBADA,
                                 "Data": {"Columns": list(columnas), "Constants": []}},
        **({"/commands/0/groups/1/group.json": {"Outputs": list(salidas), "ErrorText": ""}} if salidas else {}),
    }


def escribir(ruta, partes):
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in partes.items():
            if not isinstance(contenido, (str, bytes)):
                contenido = json.dumps(contenido, ensure_ascii=False).encode("utf-8-sig")
            z.writestr(nombre, contenido)
    return ruta


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.proyecto = self.tmp / "proyecto"
        self.proyecto.mkdir()

    def mpx(self, partes, nombre="ejemplo.mpx"):
        return escribir(self.tmp / nombre, partes)

    def correr(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                              encoding="utf-8")

    def json(self, *args):
        r = self.correr(*args, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def csv(self, res, i=0):
        with open(res["archivos"][i]["archivo"], encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f))


class Hojas(Base):
    def columnas(self):
        return [columna(2, "Turno", ["mañana", "", "tarde, noche"]),  # listed out of order on purpose
                columna(1, "Peso (g)", [10.5, FALTANTE, 14.0, 15.25]),
                columna(3, "", [3.0, 4.0, 5.0], estilo=2)]

    def test_lists_sheets_columns_and_analyses(self):
        salida = {"Data": {"ClassId": 444, "GraphId": -1, "Titles": []}}
        res = self.json("listar", self.mpx(partes_de_ejemplo(self.columnas(), [salida])))
        hoja = res["hojas"][0]
        self.assertEqual((hoja["nombre"], hoja["filas"]), ("Datos", 4))
        self.assertEqual([(c["numero"], c["nombre"], c["tipo"]) for c in hoja["columnas"]],
                         [(1, "Peso (g)", "número"), (2, "Turno", "texto"), (3, "", "número")])
        self.assertEqual(res["analisis"], [{"analisis": 1, "titulo": "Estadísticas: Peso", "hoja": "Datos",
                                            "tablas": 0, "graficas_o_no_leidos": 1}])
        self.assertEqual(res["no_leido"], [])

    def test_exports_names_types_and_empty_cells(self):
        res = self.json("exportar", self.mpx(partes_de_ejemplo(self.columnas())), "--proyecto", self.proyecto)
        self.assertEqual(Path(res["archivos"][0]["archivo"]),
                         (self.proyecto / "datos" / "ejemplo-hoja1-Datos.csv").resolve())
        self.assertEqual(self.csv(res), [["Peso (g)", "Turno", "C3"], ["10.5", "mañana", "3"], ["", "", "4"],
                                         ["14", "tarde, noche", "5"], ["15.25", "", ""]])
        self.assertEqual([c["vacias"] for c in res["archivos"][0]["columnas"]], [1, 2, 1])

    def test_the_statistics_script_reads_the_exported_file(self):
        res = self.json("exportar", self.mpx(partes_de_ejemplo(self.columnas())), "--proyecto", self.proyecto)
        r = subprocess.run([sys.executable, str(RAIZ / "herramientas" / "sixsigma_stats.py"), "resumen",
                            res["archivos"][0]["archivo"], "--col", "Peso (g)", "--json"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual(d["n"], 3)
        self.assertEqual(d["media"], 13.25)  # (10.5 + 14 + 15.25) / 3

    def test_dates_with_the_minitab_origin(self):
        # 45292 is 2024-01-01 and 2024 has 366 days, so 45658 is 2025-01-01. 0.75 of a day is 18:00.
        partes = partes_de_ejemplo([columna(1, "Fecha", [45292.0, FALTANTE, 45658.0]),
                                    columna(2, "Cierre", [45292.75, 45658.0, 45658.5]),
                                    columna(3, "Hora", [0.25, 0.5, 0.75])])
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto,
                        "--fecha", "Fecha", "Cierre", "Hora")
        self.assertEqual(res["no_leido"], [])
        self.assertEqual(self.csv(res)[1:], [["2024-01-01", "2024-01-01 18:00:00", "06:00:00"],
                                             ["", "2025-01-01 00:00:00", "12:00:00"],
                                             ["2025-01-01", "2025-01-01 12:00:00", "18:00:00"]])

    def test_an_unknown_number_format_is_reported_and_not_converted(self):
        mpx = self.mpx(partes_de_ejemplo([columna(1, "Fecha", [45292.0], estilo=1)]))
        res = self.json("exportar", mpx, "--proyecto", self.proyecto)
        self.assertEqual(self.csv(res)[1], ["45292"])
        self.assertIn("--fecha", " ".join(res["no_leido"]))

    def test_columns_that_cannot_be_read_are_reported(self):
        comprimida = columna(1, "Grande", [1.0])
        comprimida["WorksheetVarBody"]["Compressed"] = True
        rota = {"VarId": {"VarId": 2}, "WorksheetVarBody": {"Name": "Rota"}}
        partes = partes_de_ejemplo([comprimida, rota, columna(3, "Buena", [1.0]), columna(4, "Mal", [1.0, "x"])])
        partes["/sheets/0/sheet.json"]["Version"] = 20990101.0
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        self.assertEqual(self.csv(res), [["Buena"], ["1"]])
        texto = " ".join(res["no_leido"])
        for esperado in ("comprimida", "C2", "C4", "20990101"):
            self.assertIn(esperado, texto)

    def test_a_missing_index_and_unknown_parts_are_reported(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])])
        del partes["/project_metadata_3.json"]
        partes["/reports/0/report.json"] = {}
        res = self.json("listar", self.mpx(partes))
        self.assertEqual(res["hojas"][0]["nombre"], "Hoja 1")
        texto = " ".join(res["no_leido"])
        self.assertIn("project_metadata", texto)
        self.assertIn("reports/0/report.json", texto)

    def test_no_overwrite_without_asking(self):
        mpx = self.mpx(partes_de_ejemplo([columna(1, "Y", [1.0])]))
        self.assertEqual(self.correr("exportar", mpx, "--proyecto", self.proyecto).returncode, 0)
        r = self.correr("exportar", mpx, "--proyecto", self.proyecto)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--sobrescribir", r.stderr)
        self.assertEqual(self.correr("exportar", mpx, "--proyecto", self.proyecto, "--sobrescribir").returncode, 0)


class Salidas(Base):
    def salidas(self):
        tabla = {"ClassId": 406, "Titles": [frase("Estadísticas de %1", {"WorksheetVars": [
            {"VarId": {"VarId": 1}, "WorksheetVarBody": "/sheets/0/sheet/Data/Columns/0/WorksheetVarBody"}]})],
            "Footnotes": [frase("IC de %1%", {"Value": 95.0})],
            "TableCol": [
                {"Value": {"UnformattedLabels": [{"Label": "Variable"}], "StringValues": [frase("Peso")]}},
                {"Value": {"UnformattedLabels": [{"Label": "N"}], "Values": [3.0]}},
                {"Value": {"UnformattedLabels": [{"Label": "FIV"}], "Values": [FALTANTE]}},
                {"Value": {"UnformattedLabels": [{"Label": "Mixta"}], "Cells": [
                    {"Key": 1, "Value": {"ClassId": 407, "Value": 2.5}}]}}]}
        return [{"Data": {"ClassId": 1364, "Tables": [tabla]}},
                {"Data": {"ClassId": 444, "GraphId": -1, "Titles": [frase("Histograma")]}},
                {"Data": {"ClassId": 999}}]

    def test_shows_titles_and_tables_labelled_as_minitab(self):
        mpx = self.mpx(partes_de_ejemplo([columna(1, "Peso", [1.0, 2.0, 3.0])], self.salidas()))
        res = self.json("salidas", mpx)
        tabla, grafica, rara = res["analisis"][0]["bloques"]
        self.assertEqual(res["analisis"][0]["origen"], "Minitab")
        self.assertEqual(tabla["titulo"], "Estadísticas de Peso")
        self.assertEqual(tabla["encabezados"], ["Variable", "N", "FIV", "Mixta"])
        self.assertEqual(tabla["filas"], [["Peso", "3", "*", "2.5"]])
        self.assertEqual(tabla["notas"], ["IC de 95%"])
        self.assertEqual((grafica["tipo"], rara["tipo"]), ("no leído", "no leído"))
        self.assertIn("Histograma", grafica["texto"])
        self.assertIn("999", rara["texto"])
        r = self.correr("salidas", mpx)
        self.assertIn("[Minitab] 1. Estadísticas: Peso", r.stdout)
        self.assertIn("no de sixsigma_stats.py", r.stdout)
        self.assertIn("[No leído]", r.stdout)

    def test_a_damaged_output_is_reported(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])], self.salidas())
        partes["/commands/0/groups/1/group.json"] = "{"
        res = self.json("salidas", self.mpx(partes))
        self.assertEqual(res["analisis"][0]["bloques"][0]["tipo"], "no leído")
        self.assertIn("group.json", " ".join(res["no_leido"]))


class NoConfiable(Base):
    def test_names_from_the_file_never_leave_the_project(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])], nombre_hoja="../../fuera\x1b[2J")
        partes["/../../evil.txt"] = "x"
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        destino = Path(res["archivos"][0]["archivo"])
        self.assertEqual(destino.parent, (self.proyecto / "datos").resolve())
        self.assertNotIn("\x1b", res["archivos"][0]["nombre"])
        self.assertEqual(sorted(p.name for p in self.tmp.rglob("*") if p.is_file()),
                         sorted(["ejemplo.mpx", destino.name]))

    def test_cells_that_excel_would_run_are_neutralised(self):
        partes = partes_de_ejemplo([columna(1, "=1+1", ["=CMD()", "-5", "bien"])])
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        self.assertEqual(self.csv(res), [["'=1+1"], ["'=CMD()"], ["-5"], ["bien"]])
        self.assertIn("apóstrofo", " ".join(res["no_leido"]))

    def test_an_index_and_a_sheet_of_the_wrong_shape_do_not_crash(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])])
        partes["/project_metadata_3.json"] = {"Worksheets": {"Items": [5]}, "Commands": {"Items": "x"}}
        partes["/sheets/1/sheet.json"] = {"Data": {"Columns": 7}}
        res = self.json("listar", self.mpx(partes))
        self.assertEqual(len(res["hojas"]), 1)
        self.assertIn("La hoja 2", " ".join(res["no_leido"]))

    def test_uncompressed_size_is_limited(self):
        mpx = self.mpx({"/sheets/0/sheet.json": b" " * 5000})
        original = leer_mpx.MAX_DESCOMPRIMIDO
        self.addCleanup(setattr, leer_mpx, "MAX_DESCOMPRIMIDO", original)
        leer_mpx.MAX_DESCOMPRIMIDO = 1000
        with self.assertRaises(SystemExit) as e:
            leer_mpx.Proyecto(str(mpx))
        self.assertIn("descomprimido", str(e.exception))

    def test_not_a_zip(self):
        ruta = self.tmp / "viejo.mpj"
        ruta.write_bytes(b"not a zip")
        r = self.correr("listar", ruta)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no es un proyecto .mpx", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_inside_the_repository_only_a_real_project_folder(self):
        mpx = self.mpx(partes_de_ejemplo([columna(1, "Y", [1.0])]))
        for carpeta in ("herramientas", "proyectos", "proyectos/_plantilla-proyecto", "proyectos/ejemplo-dmaic"):
            with self.subTest(carpeta=carpeta):
                r = self.correr("exportar", mpx, "--proyecto", RAIZ / carpeta)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("proyectos/<año>-<nombre>", r.stderr)


class Robustez(Base):
    """Cases found in the QA of issue #202."""

    def assert_clean(self, r):
        self.assertNotIn("Traceback", r.stderr)

    def patch_central(self, ruta, offset, valor):
        """Overwrites bytes of the first record of the ZIP central directory."""
        b = bytearray(ruta.read_bytes())
        i = b.find(b"PK\x01\x02") + offset
        b[i:i + len(valor)] = valor
        ruta.write_bytes(bytes(b))

    def test_compression_that_expands_without_a_bound_is_rejected(self):
        for metodo in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
            with self.subTest(metodo=metodo):
                ruta = self.tmp / "bomba.mpx"
                with zipfile.ZipFile(ruta, "w", metodo) as z:
                    z.writestr("/sheets/0/sheet.json", b" " * 100_000)
                self.patch_central(ruta, 24, struct.pack("<I", 10))  # declares 10 bytes uncompressed
                r = self.correr("listar", ruta)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("compresión", r.stderr)

    def test_a_broken_central_directory_is_a_message_not_a_traceback(self):
        version = self.mpx({"/a.json": {}}, "version.mpx")
        self.patch_central(version, 6, struct.pack("<H", 99))
        nombre = self.mpx({"/a.json": {}}, "nombre.mpx")
        self.patch_central(nombre, 8, struct.pack("<H", 0x800))  # says the name is UTF-8
        self.patch_central(nombre, 46, b"\xff")
        for ruta in (version, nombre):
            with self.subTest(ruta=ruta.name):
                r = self.correr("listar", ruta)
                self.assertNotEqual(r.returncode, 0)
                self.assert_clean(r)
                self.assertIn("no es un proyecto .mpx", r.stderr)

    def test_wrong_types_in_identifiers_and_entry_numbers(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])], [{"Data": {"Title": frase("t")["Value"]}}])
        partes["/project_metadata_3.json"]["Worksheets"]["Items"][0]["Id"] = ["x"]
        partes["/project_metadata_3.json"]["Commands"]["Items"][0]["InputWorksheet"] = {"a": 1}
        partes["/sheets/" + "9" * 5000 + "/sheet.json"] = {}
        res = self.json("listar", self.mpx(partes))
        self.assertEqual(len(res["hojas"]), 1)
        self.assertIn("no conoce", " ".join(res["no_leido"]))

    def test_data_that_is_not_a_list_is_not_split_into_characters(self):
        col = columna(1, "T", ["a"])
        col["WorksheetVarBody"]["VarData"]["VarDataBody"].update(TextData="abc", CellCt=3)
        res = self.json("listar", self.mpx(partes_de_ejemplo([col])))
        self.assertEqual(res["hojas"][0]["columnas"][0]["tipo"], "no leída")

    def test_a_lone_surrogate_or_control_character_in_a_cell(self):
        partes = partes_de_ejemplo([columna(1, "T", ["\ud800a\x1b[2J", "\t=1+1"])])
        partes = {k: json.dumps(v) for k, v in partes.items()}  # escaped, as a file would carry them
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        self.assertEqual(self.csv(res), [["T"], ["a[2J"], ["' =1+1"]])

    def test_signed_numbers_typed_as_text_are_not_changed(self):
        # None of these can run in Excel; a decimal comma with thousands separator is the usual messy case
        numeros = ["-1.234,5", "-12,5", "- 5", "-5%", "+3.2e-4", "-,5"]
        formulas = ["-1+cmd|x", "+A1", "=2", "@SUM(1)", "-2*3"]
        partes = partes_de_ejemplo([columna(1, "T", numeros + formulas), columna(2, "-Delta", [1.0])])
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        filas = self.csv(res)
        self.assertEqual([f[0] for f in filas[1:]], numeros + ["'" + f for f in formulas])
        self.assertEqual(filas[0], ["T", "'-Delta"])
        self.assertIn("el nombre de C2", " ".join(res["no_leido"]))

    def test_a_date_column_without_a_name_can_be_declared(self):
        mpx = self.mpx(partes_de_ejemplo([columna(1, "", [45292.0], estilo=1)]))
        res = self.json("exportar", mpx, "--proyecto", self.proyecto, "--fecha", "C1")
        self.assertEqual(self.csv(res), [["C1"], ["2024-01-01"]])
        self.assertEqual(res["no_leido"], [])

    def test_the_cells_of_the_session_tables_are_limited(self):
        larga = {"Value": {"Values": [1.0] * 1000}}
        tabla = {"Data": {"TableCol": [larga] + [{"Value": {}}] * 1000}}  # 1000 x 1001 cells from 20 KB
        res = self.json("salidas", self.mpx(partes_de_ejemplo([columna(1, "Y", [1.0])], [tabla])))
        bloque = res["analisis"][0]["bloques"][0]
        self.assertEqual(bloque["tipo"], "no leído")
        self.assertIn("500000 celdas", bloque["texto"])

    def test_an_analysis_without_readable_outputs_says_so(self):
        partes = partes_de_ejemplo([columna(1, "Y", [1.0])], [{"Data": {}}])
        partes["/commands/0/groups/1/group.json"] = {"Outputs": "x"}
        res = self.json("salidas", self.mpx(partes))
        self.assertEqual([b["tipo"] for b in res["analisis"][0]["bloques"]], ["no leído"])

    def test_a_very_long_column_reference_is_not_followed(self):
        titulo = frase("%1", {"WorksheetVars": [{"VarId": {"VarId": 3}, "WorksheetVarBody": "a/" * 100_000}]})
        mpx = self.mpx(partes_de_ejemplo([columna(1, "Y", [1.0])], [{"Data": {"Title": titulo["Value"]}}]))
        r = subprocess.run([sys.executable, str(SCRIPT), "salidas", str(mpx)], capture_output=True, text=True,
                           encoding="utf-8", timeout=30)  # following it takes over a minute
        self.assertIn("(columna)", r.stdout)

    def test_round_trip_of_odd_names_and_unequal_lengths(self):
        # Peso: (10 + 12 + 14) / 3 = 12, s = 2. The other column has 2 values: (1 + 4) / 2 = 2.5
        nombres = ['Peso, g; "neto"\tx', 'Peso, g; "neto"\tx']
        partes = partes_de_ejemplo([columna(1, nombres[0], [10.0, 12.0, 14.0]), columna(2, nombres[1], [1.0, 4.0])])
        res = self.json("exportar", self.mpx(partes), "--proyecto", self.proyecto)
        usados = self.csv(res)[0]
        self.assertEqual(usados, ['Peso, g; "neto" x', 'Peso, g; "neto" x_2'])
        for nombre, n, media in ((usados[0], 3, 12.0), (usados[1], 2, 2.5)):
            r = subprocess.run([sys.executable, str(RAIZ / "herramientas" / "sixsigma_stats.py"), "resumen",
                                res["archivos"][0]["archivo"], "--col", nombre, "--json"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            d = json.loads(r.stdout)
            self.assertEqual((d["n"], d["media"]), (n, media))


if __name__ == "__main__":
    unittest.main()
