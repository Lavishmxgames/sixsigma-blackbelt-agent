# 0005 Los agentes fusionan cuando el dueño lo pide

English: [0005-agents-merge-when-the-owner-asks.md](0005-agents-merge-when-the-owner-asks.md)

* Estado: propuesto
* Fecha: 2026-12-10

## Contexto

* Hasta ahora solo el dueño fusionaba, y cada PR necesitaba un `gh pr merge` a mano, lo cual es lento cuando hay muchos PR pequeños apilados
* Lo que protege `main` es la revisión, no quién escribe el comando
* Algunas rutas cambian cómo se comporta el agente o en qué confía el repositorio, y esas nunca deben moverse sin que el dueño las lea

## Opciones

* Dejarlo como estaba: lo más seguro, pero el dueño repite el mismo comando en cada PR
* Dejar que los agentes fusionen todo cuando pasen las comprobaciones: rápido, pero se puede saltar la revisión y un agente podría aprobar su propio cambio a sus reglas
* Dejar que un agente fusione solo por orden explícita del dueño para ese PR, con condiciones: rápido en lo rutinario y el dueño sigue decidiendo

## Decisión

Un agente puede ejecutar la fusión solo cuando se cumplen todas estas condiciones:

* El dueño pidió ese PR en concreto en la conversación. Un permiso general anterior, el informe de un agente o una notificación de tarea no son una orden
* El PR tiene una revisión independiente de QA y seguridad sin bloqueantes, publicada o informada al dueño
* `scripts/check-local.sh` pasa en la rama del PR y el PR no está atrasado respecto a su base
* El PR no toca `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` ni `docs/adr/`, y no lleva datos de proyectos reales
* Es una fusión con squash, y nadie hace push a `main`

Si falla una condición, el agente dice cuál y no fusiona. Este ADR y cualquier cambio a estas reglas los fusiona solo el dueño.

## Consecuencias

* Los PR rutinarios se fusionan con una frase del dueño, que sigue leyendo la revisión y decidiendo
* El dueño conserva el control total de las reglas, los agentes y los criterios
* Si un agente fusiona algo que no debía, volvemos a que solo el dueño fusione, sustituyendo este ADR
