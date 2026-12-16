English: [README.md](README.md)

# Agente Black Belt Six Sigma

Un agente de IA que trabaja como Black Belt de Six Sigma para los proyectos de Green Belts. Funciona con Claude Code y habla en español.

* Coaching: guía al Green Belt con preguntas y explicaciones, sin hacerle el trabajo
* Hacer y explicar: hace el entregable o el análisis y explica cada paso, para que el Green Belt aprenda viéndolo
* Revisión de tollgates: un dictamen por fase DMAIC o DMADV contra un checklist
* Auditorías: un puntaje con rúbrica y la verificación de cálculos y ahorros
* Verificación de datos: si cada cifra del proyecto sale de sus datos y qué filas tienen problemas
* Estadística: capacidad, Gage R&R, cartas de control, pruebas de hipótesis y regresión, calculadas con un script probado

## Para empezar

* Guía de instalación: [docs/setup.es.md](docs/setup.es.md)
* Índice de documentación: [docs/README.es.md](docs/README.es.md)
* Cómo contribuir: [CONTRIBUTING.es.md](CONTRIBUTING.es.md)

## Uso

* Abre la carpeta con Claude Code y háblale en español
* Ejemplos: "Crea el proyecto 2026-scrap-linea-3", "Revisa mi charter", "Haz el tollgate de Analyze"

## Estructura

| Ruta | Contenido |
|---|---|
| `CLAUDE.md` | Reglas del proyecto, importa el rol del agente |
| `.claude/skills/` | Flujos: coaching, hacer y explicar, tollgate, auditoría, estadística, verificación de datos |
| `.claude/agents/` | Agentes que cambian el repositorio: desarrollo principal, QA principal, revisor, tech lead |
| `conocimiento/` | Rol del agente, checklists DMAIC y DMADV, rúbrica, guía de herramientas |
| `plantillas/` | Charter, SIPOC, plan de datos, FMEA, matriz C&E, plan de control |
| `herramientas/` | `sixsigma_stats.py`, `revisar_datos.py` (filas con problemas), `siguientes_pasos.py` (qué sigue en un proyecto) y sus dependencias |
| `proyectos/` | Un proyecto por carpeta, copiado de `_plantilla-proyecto` |
| `tests/` | Pruebas de los scripts, plantillas y skills |
| `docs/` | Instalación, tandas de trabajo y decisiones |

## Confidencialidad

* Este repositorio es público. Los proyectos reales tienen datos de la empresa y nunca se suben: Git los ignora, ver [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.es.md)
* Ver [SECURITY.es.md](SECURITY.es.md)

## Licencia

* MIT, ver [LICENSE](LICENSE) y el [ADR 0006](docs/adr/0006-mit-license.es.md). La licencia cubre el código y los documentos, y nunca los datos de un proyecto de una empresa
