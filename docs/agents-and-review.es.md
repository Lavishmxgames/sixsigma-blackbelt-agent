English: [agents-and-review.md](agents-and-review.md)

# Agentes y revisión

Cómo se trabaja en el repositorio. Las reglas obligatorias están en [CONTRIBUTING.es.md](../CONTRIBUTING.es.md) y en `CLAUDE.md`.

## Dos tipos de agente

* El agente Black Belt trabaja en los proyectos Six Sigma: coaching, hacer y explicar, tollgates, auditorías y estadística. Su rol está en `conocimiento/rol-del-agente.md` y sus flujos en `.claude/skills/`
* Los agentes del repositorio cambian al propio agente Black Belt: su código, criterios, plantillas y documentos. Viven en `.claude/agents/`

## Roles de los agentes del repositorio

* `tech-lead`: planea el trabajo, lo divide en issues, escribe ADR y revisa el diseño
  * Herramientas: Read, Grep, Glob, Bash, WebSearch, WebFetch
* `principal-dev`: resuelve issues con estadística correcta, citada y probada, y explica sus decisiones en el PR en "Para aprender"
  * Herramientas: Read, Write, Edit, Grep, Glob, Bash
* `principal-qa`: diseña el plan de pruebas, verifica los números contra referencias independientes, agrega pruebas de casos límite y revisa el comportamiento del agente. Edita pruebas y ejemplos, no el código bajo prueba salvo que quien lo llama le pida el arreglo
  * Herramientas: Read, Write, Edit, Grep, Glob, Bash
* `reviewer-qa-security`: la revisión final independiente de estadística, calidad, criterios y confidencialidad. De solo lectura por rol
  * Herramientas: Read, Grep, Glob, Bash
* Todos siguen CONTRIBUTING.es.md, escriben primero en español y luego en inglés, y nunca agregan atribución

## Cómo avanza un issue

1. `tech-lead` confirma que el issue está listo, ver [work-batches.es.md](work-batches.es.md)
2. `principal-dev` lo trabaja en una rama y abre el PR
3. `principal-qa` lo verifica y deja el reporte de QA en el PR
4. `principal-dev` corrige los hallazgos bloqueantes
5. `reviewer-qa-security` hace la revisión final
6. El dueño confirma y el PR se fusiona con squash

* Pide cada paso con palabras simples, por ejemplo "Trabaja el issue #15 con principal-dev" o "Que principal-qa verifique el PR #30"

## Hallazgos

* Cada hallazgo se marca como bloqueante, sugerencia o pregunta
* Bloqueante significa que el PR no se fusiona hasta corregirlo
* El revisor da un dictamen sin bloqueos solo con CI en verde y sin hallazgos bloqueantes abiertos

## Archivos reales usados solo para validar

* Solo se leen. Nunca se modifican ni se escribe junto a ellos
* Nunca se envían, ni sus datos, a servicios externos, ver [ADR 0003](adr/0003-real-projects-out-of-the-repository.es.md)
* Las exportaciones y los scripts que guarden sus datos van en una carpeta temporal fuera del repositorio, y se borran al terminar la comprobación
* Ni valores, nombres de archivo, nombres de columna ni nombres de personas de esos archivos en el repositorio, commits, issues, PR ni reportes. Se reportan conteos y coincidencias

## Lista para archivos de entrada no confiables

* Bombas de compresión: los tamaños declarados pueden mentir, limita lo que de verdad se lee y los métodos aceptados
* Memoria y tiempo: un archivo pequeño no debe armar una tabla enorme, repetir trabajo ni hacer crecer texto sin límite
* Expresiones regulares: mide el tiempo con tiras largas de espacios y grupos repetidos
* Fórmulas en CSV: `=`, `+`, `-`, `@`, tabulador y retorno de carro al inicio de una celda o encabezado, también después de cada separador que una hoja de cálculo puede usar (`,` `;` tabulador), sin cambiar números negativos reales
* Tipos equivocados, llaves faltantes, anidamiento profundo y números enormes
* Rutas: nada se escribe fuera de la carpeta prevista
* Toda falla termina en un mensaje claro en español, nunca en un traceback, y nada se descarta sin decirlo

## Entregar sin pull request

* Di la rama, el commit, qué cambió, qué se verificó y contra qué, qué no se verificó y qué falta antes del PR

## Gravedad de los hallazgos

* Un valor equivocado, o que falta sin avisar, y que puede llegar a un resultado es bloqueante
* Denegación de servicio: bloqueante cuando un archivo de tamaño realista o menor, fabricado o no, cuelga el script o agota la memoria. Sugerencia cuando hace falta un archivo mucho más grande que los reales
* Un criterio de aceptación cumplido a medias es bloqueante. No lo es solo cuando el PR dice qué falta, usa `Refs` en vez de `Closes` o nombra un issue de seguimiento, ningún resultado depende de ello y el dueño lo acepta

## Corregir el pull request de una Green Belt

* Aplica las correcciones de la revisión de inmediato, en commits pequeños, sin esperar a la Green Belt
* Los agentes aplican los cambios técnicos y repetitivos, como pruebas, formato y redacción
* Lo que enseña un método, como los ejemplos de una plantilla, se deja a la Green Belt con guía
* Explica cada corrección en el PR bajo "Para aprender", para que la Green Belt vea qué cambió y por qué
* La Green Belt se pone al día después: lee lo que cambió y deja un comentario con lo que le quedó claro y lo que no
* Nunca reescribas la historia de la rama de una Green Belt ni la empujes con fuerza
* La Green Belt no fusiona, fusiona el dueño
* Dos rondas de revisión son normales. Más de tres significa que el PR es demasiado grande y hay que dividirlo

## Trabajar desde dos computadoras

* Las dos computadoras usan la misma cuenta de GitHub, así que todo parece venir del dueño. El estado vive en GitHub, en la etiqueta `status:`, el asignado y el carril del tablero, y no en lo que recuerda cada sesión
* Las reglas viven en este repositorio y no en la memoria de una sesión, así todas las sesiones leen lo mismo
* Antes de empujar a una rama, haz `git fetch` y mira quién la tocó por última vez. Si cambió hace poco, pregunta antes
* Una sesión por pull request a la vez. Avisa en un comentario del PR que empiezas una ronda de correcciones
* Los commits usan el correo noreply del dueño, los haga quien los haga

## La computadora de revisión

* Una computadora es la computadora de revisión. La elige el dueño, normalmente la más potente. La implementación corre en las otras
* Ahí se corre `scripts/check-local.sh` y la revisión final de `reviewer-qa-security` de cada pull request
* Escribe el dictamen como comentario del PR, primero en español y luego en inglés, y nombra el commit exacto que revisó
* Un dictamen vale solo para ese commit. Un commit nuevo pide una revisión nueva
* Empieza solo cuando el PR tiene la etiqueta `status: needs review`, y lo avisa en un comentario antes de empezar, como la regla "Avisa en un comentario del PR que empiezas una ronda de correcciones"
* Su dictamen es sin bloqueos o con bloqueos. No aprueba ni fusiona en GitHub
* Un dictamen sin bloqueos es la revisión independiente que piden [CONTRIBUTING.es.md](../CONTRIBUTING.es.md) y el [ADR 0005](adr/0005-agents-merge-when-the-owner-asks.es.md). con CI en verde o como dice la sección de facturación de CONTRIBUTING.es.md. Solo el dueño puede cambiar esta regla
* La CI de GitHub sigue corriendo. La computadora de revisión se suma y no la reemplaza
* "No fusiona" describe solo este rol. El ADR 0005 sigue permitiendo que un agente fusione cuando el dueño lo pide para ese PR
* La computadora de revisión no decide una fusión. La decide el dueño y la dice para cada PR, por ejemplo "fusiona el #182"
* Una computadora a la vez ejecuta las fusiones, de preferencia la de revisión, porque tiene el dictamen y el commit exacto. Comprueba que no haya llegado un commit después del dictamen
* Se fusiona un PR y luego se rebasa el siguiente sobre `main`. Los PRs que tocan `herramientas/sixsigma_stats.py` van uno por uno

## Decisiones solo del dueño

* Cambios a `conocimiento/`, ADR, la licencia, los ajustes de GitHub y cada fusión
* Los agentes las preparan y las marcan para el dueño, ver [ADR 0005](adr/0005-agents-merge-when-the-owner-asks.es.md)
