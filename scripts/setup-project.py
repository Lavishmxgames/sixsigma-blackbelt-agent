#!/usr/bin/env python3
"""Creates or updates the GitHub board of this repository, see docs/project-board.md.

It needs the GitHub CLI with the `project` scope: gh auth refresh -s project
It can be run again at any time: it adds what is missing and updates the fields of every open
issue and pull request. The `tanda:` label rules, and the board field is filled from it.

Usage: python3 scripts/setup-project.py [--owner USER] [--repo USER/REPO] [--title TITLE]
"""
import argparse
import json
import re
import subprocess
import sys

TITULO = "Six Sigma Black Belt agent"
REVISOR_DE_CARMEN = "carmelitafv-cloud"  # an issue assigned to this user goes to the lane "Carmen"


GH = ["gh"]  # the program that runs the GitHub commands; a test replaces it with a fake one


def gh(*args: str, tolerar: bool = False) -> str:
    # gh prints UTF-8. text=True alone decodes with the system encoding (cp1252 on Windows), which breaks
    # accents and symbols in titles, labels and names.
    r = subprocess.run([*GH, *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode and not tolerar:
        sys.exit(f"gh {' '.join(args[:3])} failed: {r.stderr.strip()}")
    return r.stdout


def gh_json(*args: str):
    return json.loads(gh(*args))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--owner", help="user that owns the board (default: the logged in user)")
    ap.add_argument("--repo", help="OWNER/REPO (default: the repository of the current folder)")
    ap.add_argument("--title", default=TITULO)
    a = ap.parse_args()
    owner = a.owner or gh_json("api", "user")["login"]
    repo = a.repo or gh_json("repo", "view", "--json", "nameWithOwner")["nameWithOwner"]

    proyectos = gh_json("project", "list", "--owner", owner, "--format", "json", "--limit", "100")["projects"]
    proyecto = next((p for p in proyectos if p["title"] == a.title), None)
    if proyecto is None:
        proyecto = gh_json("project", "create", "--owner", owner, "--title", a.title, "--format", "json")
        print(f"Created the board '{a.title}'")
    num, pid = str(proyecto["number"]), proyecto["id"]
    gh("project", "link", num, "--owner", owner, "--repo", repo, tolerar=True)  # already linked is fine

    tandas = sorted(l["name"].split(": ", 1)[1] for l in gh_json("label", "list", "-R", repo, "--limit", "200", "--json", "name")
                    if l["name"].startswith("tanda: "))
    deseados = {"Tanda": tandas, "Carril": ["Carmen", "Dueño", "Agentes"], "Tamaño": ["XS", "S", "M", "L"]}
    campos = {f["name"]: f for f in gh_json("project", "field-list", num, "--owner", owner, "--format", "json")["fields"]}
    for nombre, opciones in deseados.items():
        if nombre not in campos:
            gh("project", "field-create", num, "--owner", owner, "--name", nombre, "--data-type", "SINGLE_SELECT",
               "--single-select-options", ",".join(opciones))
            print(f"Created the field {nombre}")
    campos = {f["name"]: f for f in gh_json("project", "field-list", num, "--owner", owner, "--format", "json")["fields"]}
    for nombre, opciones in deseados.items():
        faltan = set(opciones) - {o["name"] for o in campos[nombre]["options"]}
        if faltan:
            print(f"Warning: the field {nombre} has no option {sorted(faltan)}. Add it in the board settings, "
                  "the GitHub CLI cannot add options to a field", file=sys.stderr)

    def poner(item: str, campo: str, valor: str) -> None:
        opcion = next((o["id"] for o in campos[campo]["options"] if o["name"] == valor), None)
        if opcion:
            gh("project", "item-edit", "--id", item, "--project-id", pid, "--field-id", campos[campo]["id"],
               "--single-select-option-id", opcion)

    campos_json = "number,url,labels,assignees,body"
    elementos = [("issue", x) for x in gh_json("issue", "list", "-R", repo, "--state", "open", "--limit", "500", "--json", campos_json)]
    elementos += [("pr", x) for x in gh_json("pr", "list", "-R", repo, "--state", "open", "--limit", "200", "--json", campos_json)]
    for tipo, x in elementos:
        item = gh_json("project", "item-add", num, "--owner", owner, "--url", x["url"], "--format", "json")["id"]
        etiquetas = [l["name"] for l in x["labels"]]
        tanda = next((l.split(": ", 1)[1] for l in etiquetas if l.startswith("tanda: ")), None)
        if tanda:
            poner(item, "Tanda", tanda)
        asignados = [u["login"] for u in x["assignees"]]
        carril = ("Carmen" if REVISOR_DE_CARMEN in asignados
                  else "Dueño" if "status: needs owner" in etiquetas else "Agentes")
        poner(item, "Carril", carril)
        tam = re.search(r"^(?:Tamaño|Size): (XS|S|M|L)\b", x["body"] or "", re.M)
        if tam:
            poner(item, "Tamaño", tam.group(1))
        print(f"{tipo} #{x['number']}: tanda={tanda} carril={carril} tamaño={tam.group(1) if tam else '-'}")
    print(f"Done: {len(elementos)} open items. Views and the auto-add workflow are manual, see docs/project-board.md")


if __name__ == "__main__":
    main()
