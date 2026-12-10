English: [project-board.md](project-board.md)

# El tablero del proyecto

* Un GitHub Project privado muestra en un solo lugar todos los issues y pull requests abiertos
* Es una vista del trabajo. No reemplaza las etiquetas, los milestones ni las tandas
* Decisión: [ADR 0004](adr/0004-board-follows-the-labels.es.md)

## Campos

| Campo | Valores | De dónde sale |
|---|---|---|
| Status | Todo, In Progress, Done | Lo pone GitHub. Los pull requests empiezan en In Progress |
| Tanda | uno por etiqueta `tanda: NOMBRE` | La etiqueta `tanda:` del issue |
| Carril | Carmen, Dueño, Agentes | Carmen si el issue está asignado a ella, Dueño si tiene `status: needs owner`, Agentes en los demás casos |
| Tamaño | XS, S, M, L | La línea `Tamaño:` del issue |
| Milestone | `Phase N: Nombre` | El milestone del issue |

* La etiqueta manda. Si la etiqueta y el campo difieren, corrige la etiqueta y corre el script otra vez
* Los carriles se explican en [work-batches.es.md](work-batches.es.md)

## Milestones

* Se llaman `Phase N: Nombre`, por ejemplo `Phase 2: Statistics toolkit`
* `scripts/setup-github.sh` los crea

## Crear o actualizar el tablero

* Instala el GitHub CLI y dale acceso a proyectos una vez: `gh auth refresh -s project`
* Corre `python3 scripts/setup-project.py`
* Crea el tablero y los campos si faltan, enlaza el tablero al repositorio y agrega todos los issues y pull requests abiertos
* Se puede correr otra vez en cualquier momento. Tarda unos minutos, porque hace varias llamadas por elemento
* Una tanda nueva necesita su opción en el campo Tanda. El script lo avisa. Agrégala en los ajustes del tablero

## Pasos manuales

* El GitHub CLI no puede crear vistas ni activar workflows. Hazlo una vez en el navegador:
  * Vistas: una tabla agrupada por Milestone, un tablero por Status y una tabla filtrada por `Carril:Dueño`
  * Settings, Workflows, Auto-add to project: para que los issues y pull requests nuevos entren al tablero
  * Settings, Manage access: para que la Green Belt vea el tablero

## Reglas para los agentes

* Todo issue nuevo lleva su etiqueta `tanda:`, y el campo del tablero la sigue
* No muevas tarjetas a mano para cambiar de tanda. Cambia la etiqueta
* Después de crear varios issues, corre `python3 scripts/setup-project.py` si el auto-add no está activo
* Nunca pongas datos de la empresa en el tablero: los títulos y los campos siguen la misma regla que los issues
