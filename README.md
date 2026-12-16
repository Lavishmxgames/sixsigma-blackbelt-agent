Español: [README.es.md](README.es.md)

# Six Sigma Black Belt Agent

An AI agent that works as a Six Sigma Black Belt for Green Belt projects. It runs on Claude Code and talks in Spanish.

* Coaching: guides the Green Belt with questions and explanations, without doing the work for them
* Do and explain: builds the deliverable or the analysis and explains every step, so the Green Belt learns by watching
* Tollgate reviews: a verdict for each DMAIC or DMADV phase against a checklist
* Audits: a score with a rubric, plus a check of the calculations and the savings
* Data check: whether each project figure comes from its data, and which rows have problems
* Statistics: capability, Gage R&R, control charts, hypothesis tests and regression, computed by a tested script

## Get started

* Setup guide: [docs/setup.md](docs/setup.md)
* Documentation index: [docs/README.md](docs/README.md)
* How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md)

## Usage

* Open the folder with Claude Code and talk to it in Spanish
* Examples: "Crea el proyecto 2026-scrap-linea-3", "Revisa mi charter", "Haz el tollgate de Analyze"

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | Project rules, imports the agent's role |
| `.claude/skills/` | Workflows: coaching, do and explain, tollgate, audit, statistics, data check |
| `.claude/agents/` | Agents that change the repository: principal dev, principal QA, reviewer, tech lead |
| `conocimiento/` | Agent role, DMAIC and DMADV checklists, audit rubric, tool guide |
| `plantillas/` | Charter, SIPOC, data plan, FMEA, C&E matrix, control plan |
| `herramientas/` | `sixsigma_stats.py`, `revisar_datos.py` (rows with problems), `siguientes_pasos.py` (what comes next in a project) and their dependencies |
| `proyectos/` | One folder per project, copied from `_plantilla-proyecto` |
| `tests/` | Tests of the scripts, templates and skills |
| `docs/` | Setup, work batches and decisions |

## Confidentiality

* This repository is public. Real projects hold company data and are never committed: Git ignores them, see [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.md)
* See [SECURITY.md](SECURITY.md)

## License

* MIT, see [LICENSE](LICENSE) and [ADR 0006](docs/adr/0006-mit-license.md). The license covers the code and the documents, and never the data of a company project
