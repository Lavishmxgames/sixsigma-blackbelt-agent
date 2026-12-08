# Six Sigma Black Belt Agent

[Español](README.es.md)

An AI agent (Claude Code) that works as a **Six Sigma Black Belt** for Green Belt projects. Its content and conversations are in Spanish.

- **Coaching**: guides the Green Belt with questions and explanations, without doing the work for them.
- **Tollgate reviews**: a verdict for each DMAIC / DMADV phase against a checklist.
- **Audits**: a score with a rubric, plus a check of the calculations and the savings.
- **Statistics**: capability, Gage R&R, control charts, hypothesis tests and regression, computed by a script.

## Requirements

1. [Claude Code](https://claude.com/claude-code), in the terminal or the VS Code extension.
2. Python 3.11 or later with `venv`:
   ```bash
   sudo apt install python3-venv      # Ubuntu/Debian, if needed
   python3 -m venv .venv
   .venv/bin/pip install -r herramientas/requirements.txt
   git config core.hooksPath .githooks
   ```

## Usage

Open the folder with Claude Code and talk to it in Spanish, for example *"Crea el proyecto 2026-scrap-linea-3"*, *"Revisa mi charter"* or *"Haz el tollgate de Analyze"*.

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | The agent's role and rules |
| `.claude/skills/` | Workflows: coaching, tollgate, audit, statistics |
| `conocimiento/` | DMAIC/DMADV checklists, audit rubric, tool guide |
| `plantillas/` | Charter, SIPOC, data plan, FMEA, C&E matrix, control plan |
| `herramientas/` | `sixsigma_stats.py` and its dependencies |
| `proyectos/` | One folder per project, copied from `_plantilla-proyecto` |
| `tests/` | Tests of the statistics script |

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Confidentiality

This repository is private. The data in `proyectos/` belongs to the organization. See [SECURITY.md](SECURITY.md).

## License

Proprietary. See [LICENSE](LICENSE).
