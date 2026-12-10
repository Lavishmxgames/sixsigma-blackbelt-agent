English: [work-batches.md](work-batches.md)

# Trabajo por tandas

* Terminamos los issues por tandas y no todos a la vez
* La pertenencia a una tanda vive en la etiqueta `tanda: NOMBRE` de cada issue, así una consulta la lista: `gh issue list --label "tanda: arranque"`

## Las tandas

* `tanda: arranque`: lo que la Green Belt necesita para empezar, instalación, guías y decisiones del dueño
* `tanda: estadistica`: las herramientas estadísticas que piden los checklists y que el script aún no tiene
* `tanda: aprendizaje`: el proyecto de ejemplo y las plantillas para aprender
* `tanda: dependencias`: actualizaciones de dependencias y limpiezas pequeñas que los agentes pueden terminar solos
* `tanda: backlog`: ideas que esperan la aprobación del dueño. Nada aquí empieza sin ella
* La tanda manda sobre la prioridad: un issue con `priority: high` en `tanda: backlog` espera su aprobación

## Orden y criterios de salida

| Orden | Tanda | Criterio de salida |
|---|---|---|
| 1 | `tanda: arranque` | Carmen tiene su entorno listo y su primer PR fusionado, y los checklists están adaptados a la organización (#11) |
| 2 | `tanda: aprendizaje` | Existe el proyecto de ejemplo y el tollgate detecta sus errores puestos a propósito (#19) |
| 3 | `tanda: estadistica` | Cada herramienta que piden los checklists tiene un comando probado en el script |
| Semanal | `tanda: dependencias` | Los PRs de Dependabot se atienden en un horario semanal. Las versiones mayores se revisan aparte |
| Al final | `tanda: backlog` | Empieza solo con la aprobación del dueño |

* El carril de los agentes puede tomar trabajo de la siguiente tanda cuando la actual solo espera a personas
* El carril de los agentes hace primero el #19, porque el proyecto de ejemplo es el banco de pruebas de `principal-qa`, y luego el #12, porque lo necesita el criterio M2 del checklist

## Carriles

* Carmen: los issues que tiene asignados, en este orden: #8, #10, #9, #15, #20. Son su ruta de aprendizaje, así que los agentes no los toman
* Dueño: una tarea a la vez, tomada de los issues con `status: needs owner`
* Agentes: como máximo 3 issues en curso y como máximo 2 pull requests esperando revisión a la vez
  * Un issue está en el carril de los agentes solo cuando no tiene `status: needs owner` y no está asignado a Carmen
  * Cada issue pasa por `principal-dev`, `principal-qa` y `reviewer-qa-security`, ver [agents-and-review.es.md](agents-and-review.es.md)

## Definición de listo

* Un issue está listo solo cuando se cumple todo esto:
  * tiene las etiquetas `type:`, `area:`, `phase:` y `priority:`, y un milestone
  * tiene criterios de aceptación, con una prueba para el comportamiento estadístico nuevo
  * su bloqueo está nombrado en una línea: ninguno, una decisión del dueño, o espera a un issue
  * su tamaño es S (menos de medio día, un pull request), M (uno a dos días) o L. Un issue L se divide antes de estar listo

## Issues nuevos

* Un issue nuevo se etiqueta en un día hábil y se asigna a una tanda
* Sin línea de bloqueo no está listo y se queda en `tanda: backlog`

## El tablero

* Un GitHub Project privado muestra los issues y pull requests abiertos con los campos Tanda, Carril y Tamaño
* Las etiquetas mandan: el tablero se llena a partir de ellas, ver [project-board.es.md](project-board.es.md)
