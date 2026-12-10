English: [vibecoding.md](vibecoding.md)

# Vibecoding para Green Belts

Vibecoding es pedirle un cambio a Claude Code con palabras normales y después revisar lo que hizo. No necesitas saber programar. Aun así, eres responsable de lo que publicas.

## Dos tipos de trabajo

* Tu proyecto: vive en `proyectos/`, Git lo ignora y no necesita issue, rama ni pull request
* El agente mismo: criterios, plantillas, estadística y documentos. Cada cambio empieza en un issue y termina en un pull request

## Issue, rama y pull request

* Issue: una tarea escrita en GitHub, con sus criterios de aceptación
* Rama: una copia aparte donde haces el cambio sin tocar `main`
* Pull request (PR): tu solicitud para que revisen la rama y la agreguen a `main`
* El dueño fusiona el PR. El issue se cierra solo si el PR dice `Closes #n`

## Trabajar un issue

1. Elige un issue asignado a ti, ver [work-batches.es.md](work-batches.es.md)
2. Pide: "Trabaja el issue #N siguiendo CONTRIBUTING.md"
3. Pide: "Explícame qué cambiaste"
4. Pide: "Corre las pruebas"
5. Pide: "Abre el PR"
6. Revisa el cambio en GitHub
7. Pídele una revisión al dueño

* Si algo no queda claro, vuelve a preguntar. "Explícalo más simple" es una buena petición
* Claude Code pide permiso antes de algunas acciones. Lee lo que quiere hacer antes de aceptar

## Revisar el cambio antes del merge

* Abre el PR en GitHub y entra en la pestaña Files changed
* Las líneas verdes se agregan y las rojas se quitan
* Revisa que solo hayan cambiado los archivos esperados
* Revisa que el cambio haga lo que pide el issue, y nada más
* Revisa que todas las verificaciones automáticas estén en verde
* Para pedir una corrección, dile a Claude Code qué está mal y vuelve a revisar

## Qué no hacer

* Nunca pongas datos reales de la empresa en issues, PRs, pruebas o commits. Usa datos inventados con la misma forma
* Nunca cambies `main` directamente
* Nunca fusiones un PR si el dueño no lo pidió en la conversación y el ADR 0005 no lo permite
* Nunca aceptes cambios a `conocimiento/` sin el Black Belt, porque cambian la forma en que el agente juzga los proyectos
* Nunca pegues contraseñas ni tokens de acceso en el chat
