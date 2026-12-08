# Agente Black Belt Six Sigma

[English](README.md)

Agente de IA (Claude Code) que actúa como **Black Belt** para acompañar proyectos de Green Belts:

- 🧭 **Coaching**: guía al Green Belt con preguntas y explicaciones, sin hacerle el trabajo.
- ✅ **Revisión de tollgates**: dictamen por fase DMAIC / DMADV con checklist.
- 🔍 **Auditoría**: puntaje con rúbrica, verificación de cálculos y beneficios.
- 📊 **Análisis estadístico**: capacidad, Gage R&R, cartas de control, pruebas de hipótesis, regresión.

## Requisitos

1. [Claude Code](https://claude.com/claude-code) (terminal o extensión de VS Code).
2. Python 3.11+ con `venv`:
   ```bash
   sudo apt install python3-venv      # Ubuntu/Debian, si hace falta
   python3 -m venv .venv
   .venv/bin/pip install -r herramientas/requirements.txt
   git config core.hooksPath .githooks
   ```

## Cómo se usa

Abre la carpeta con Claude Code y háblale normal:

- *"Crea el proyecto 2026-scrap-linea-3"*
- *"Estoy en Measure, ¿qué me falta?"*
- *"Revisa mi charter"*
- *"Calcula el Cpk de datos/espesor.csv, LIE 9.5, LSE 10.5"*
- *"Haz el tollgate de Analyze"*
- *"Audita el proyecto completo"*

## Estructura

| Carpeta | Contenido |
|---|---|
| `CLAUDE.md` | Rol y reglas del agente |
| `.claude/skills/` | Flujos: coaching, tollgate, auditoría, estadística |
| `conocimiento/` | Checklists DMAIC/DMADV, rúbrica, guía de herramientas (**personalízalos**) |
| `plantillas/` | Charter, SIPOC, plan de datos, FMEA, matriz C&E, plan de control |
| `herramientas/` | `sixsigma_stats.py` y dependencias |
| `proyectos/` | Un proyecto por carpeta (copiar `_plantilla-proyecto`) |
| `tests/` | Pruebas del script de estadística |

## Pruebas

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Confidencialidad

Este repositorio es **privado**. Los datos de `proyectos/` pertenecen a la organización. Ver [SECURITY.md](SECURITY.md).

## Licencia

Propietaria. Ver [LICENSE](LICENSE).
