#!/usr/bin/env python3
"""Checks that every document has its English or Spanish counterpart and links to it.

Checked: Markdown files at the root and under docs/.
Exempt: CLAUDE.md, the ADR template, and the agent's Spanish-only content
(conocimiento/, plantillas/, proyectos/, .claude/), see docs/adr/0002.
"""
import re
import sys
from pathlib import Path

LINK_LINES = 5
EXEMPT = {"CLAUDE.md", "docs/adr/0000-template.md"}
# GitHub shows CODE_OF_CONDUCT.es.md instead of the English file, so this pair has its own names
SPANISH_NAMES = {"CODE_OF_CONDUCT.md": "CODIGO_DE_CONDUCTA.md"}
ENGLISH_NAMES = {spanish: english for english, spanish in SPANISH_NAMES.items()}
ROOT = Path(__file__).resolve().parent.parent


def documents():
    for path in list(ROOT.glob("*.md")) + list((ROOT / "docs").rglob("*.md")):
        rel = path.relative_to(ROOT).as_posix()
        if rel not in EXEMPT:
            yield path, rel


def main() -> int:
    errors = []
    for path, rel in documents():
        if rel in ENGLISH_NAMES:
            pair, prefix = path.with_name(ENGLISH_NAMES[rel]), "English: "
        elif rel in SPANISH_NAMES:
            pair, prefix = path.with_name(SPANISH_NAMES[rel]), "Español: "
        elif path.name.endswith(".es.md"):
            pair, prefix = path.with_name(path.name[:-6] + ".md"), "English: "
        else:
            pair, prefix = path.with_name(path.name[:-3] + ".es.md"), "Español: "
        if not pair.exists():
            errors.append(f"{rel}: missing counterpart {pair.name}")
            continue
        head = path.read_text(encoding="utf-8").splitlines()[:LINK_LINES]
        link = re.compile(re.escape(prefix) + r"\[" + re.escape(pair.name) + r"\]\(" + re.escape(pair.name) + r"\)")
        if not any(link.search(line) for line in head):
            errors.append(f"{rel}: no '{prefix}[{pair.name}]({pair.name})' line in the first {LINK_LINES} lines")
    for error in errors:
        print(error)
    if not errors:
        print("Document pairs: OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
