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

## Trabajo en curso

* Agentes: como máximo 3 issues en curso y como máximo 2 pull requests esperando revisión a la vez
* Dueño: una tarea a la vez, tomada de los issues con `status: needs owner`
* Un issue está en el carril de los agentes solo cuando no tiene `status: needs owner`

## Definición de listo

* Un issue está listo solo cuando se cumple todo esto:
  * tiene las etiquetas `type:`, `area:`, `phase:` y `priority:`, y un milestone
  * tiene criterios de aceptación, con una prueba para el comportamiento estadístico nuevo
  * su bloqueo está nombrado en una línea: ninguno, una decisión del dueño, o espera a un issue
  * su tamaño es S (menos de medio día, un pull request), M (uno a dos días) o L. Un issue L se divide antes de estar listo

## Issues nuevos

* Un issue nuevo se etiqueta en un día hábil y se asigna a una tanda
* Sin línea de bloqueo no está listo y se queda en `tanda: backlog`
