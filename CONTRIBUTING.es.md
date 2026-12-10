English: [CONTRIBUTING.md](CONTRIBUTING.md)

# Cómo contribuir

* Guía de instalación: [docs/setup.es.md](docs/setup.es.md)
* Código de conducta: [CODIGO_DE_CONDUCTA.md](CODIGO_DE_CONDUCTA.md)
* Colaboradores externos: [docs/external-contributors.es.md](docs/external-contributors.es.md)
* README: [README.es.md](README.es.md)
* Índice de documentación: [docs/README.es.md](docs/README.es.md)

## Reglas firmes

* Nunca agregues una línea de coautor, una firma ni mención de una herramienta de IA en commits, PRs, issues, comentarios o revisiones
* El hook local `.githooks/commit-msg` y el workflow Policy de CI lo hacen cumplir
* Activa los hooks una vez por clon: `git config core.hooksPath .githooks`
* El dueño decide cada fusión. Un agente fusiona un PR solo cuando el dueño lo pide en la conversación para ese PR y se cumplen todas las condiciones del [ADR 0005](docs/adr/0005-agents-merge-when-the-owner-asks.es.md). Los PR que tocan `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` o `docs/adr/` los fusiona solo el dueño. Nadie fusiona un PR que nadie revisó
* Nadie hace push a `main`. El hook `.githooks/pre-push` lo rechaza
* Nunca pongas datos reales de la empresa en issues, PRs ni pruebas. Usa datos inventados con la misma forma
* Los proyectos reales de `proyectos/` los ignora Git y nunca se suben, y sus datos no se envían a servicios externos salvo al modelo con el que funciona el agente, ver [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.es.md)

## Idioma de los documentos

* Cada documento se escribe en inglés sencillo, amable, claro y breve, en `NOMBRE.md`
* A su lado va la versión en español, `NOMBRE.es.md`, con la misma estructura y encabezados
* Una excepción: el código de conducta en español es `CODIGO_DE_CONDUCTA.md`, porque GitHub muestra `CODE_OF_CONDUCT.es.md` en lugar del archivo en inglés
* El español es neutro y natural, con acentos y eñe, no una traducción automática
* Cada archivo tiene una línea con enlace a su par dentro de sus primeras 5 líneas. Los ADR la ponen justo debajo del título
  * En el archivo en inglés: `Español: [NOMBRE.es.md](NOMBRE.es.md)`
  * En el archivo en español: `English: [NOMBRE.md](NOMBRE.md)`
* Los ADR son la excepción. El par en español solo tiene el estado, un resumen corto y la decisión, en 2 a 4 líneas
* El contenido del agente va solo en español y no tiene par: `conocimiento/`, `plantillas/`, `proyectos/` y `.claude/skills/`, ver [ADR 0002](docs/adr/0002-agent-content-in-spanish.es.md)
* `CLAUDE.md`, `.claude/agents/` y `docs/adr/0000-template.md` tampoco tienen par
* El par en español se actualiza en el mismo PR que el archivo en inglés

### Revisar los pares

* Corre `python3 scripts/check_docs_pairs.py` desde la raíz del repositorio
* Falla cuando un archivo no tiene par, o cuando sus primeras 5 líneas no enlazan al par
* CI lo corre en cada pull request

## Estilo de escritura

* Amable, humano, claro, corto y conciso
* Oraciones y párrafos cortos
* Viñetas con `*`, nunca `-` y nunca párrafos largos
* Sin guiones como puntuación. El guion está bien dentro de palabras compuestas, nombres de archivo, opciones de comandos y código
* Sin rayas, sin emojis, sin símbolos decorativos, sin signos de exclamación, sin exageraciones
* Sin historias en los documentos de referencia: di lo que es cierto hoy
* Los cuerpos de PR y los comentarios de revisión van en otro orden: primero español, luego inglés

## Commits

* Idioma: inglés
* Formato: Conventional Commits, por ejemplo `feat(stats): add the Pareto chart`
* Tipos: feat, fix, docs, chore, refactor, test, ci, perf, build
* Alcances: `agent`, `skills`, `knowledge`, `templates`, `stats`, `projects`, `repo`, `ci`, `docs`
* Un cambio lógico por commit
* Asunto corto, de hasta 72 caracteres, en imperativo
* El hook revisa el formato y la regla de atribución

## Ramas

* `feat/nombre-corto`, `fix/nombre-corto`, `chore/nombre-corto`, `docs/nombre-corto`
* Se trabaja desde un issue
* `main` está protegida por convención: los cambios entran por un pull request que fusiona el dueño o que un agente fusiona por su orden según el ADR 0005, y el hook `pre-push` rechaza los push a `main`
* La protección de ramas y el escaneo de secretos de GitHub no están disponibles para este repositorio privado en el plan gratuito. Si se vuelve público, aplica los ajustes listados en el [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.es.md)
* Solo se permite squash merge y la rama se borra después del merge
* `.github/CODEOWNERS` indica el dueño de cada ruta

## Pull requests

* Formato del título: `type(scope): English title / título en español`
  * Una barra con un espacio a cada lado separa los dos idiomas
  * El workflow Policy revisa este formato
* No hace falta número en el título, GitHub agrega `(#N)` al final al hacer squash
* El cuerpo es bilingüe: primero `## Resumen` y luego `## Summary`. Usa la plantilla `.github/PULL_REQUEST_TEMPLATE.md`
* Enlaza el issue con `Closes #n`
* Las etiquetas y el milestone se copian del issue que cierra el PR
  * El workflow Policy revisa que haya una etiqueta `type:`, una `area:`, una `phase:` y un milestone
* Usa `status: needs review` mientras espera revisión y `status: blocked` cuando no puede avanzar
* Squash merge, con CI en verde y solo después de que el dueño lo confirme

## Python y dependencias

* Python soportado: 3.11 o mayor. CI prueba 3.11 y 3.13
* `herramientas/requirements.txt` tiene mínimos (`>=`), no versiones fijas. pip instala la versión más nueva que permite cada Python
* Un mínimo solo se sube cuando el código necesita una función o un arreglo más nuevo, y nunca por encima de lo que Python 3.11 puede instalar
* Dependabot solo propone un cambio cuando una versión nueva queda fuera del rango permitido. Con mínimos y sin tope superior eso no pasa, así que en la práctica no abre PRs de pip
* Las versiones nuevas las detecta CI: instala las más nuevas y además corre cada lunes
* Un arreglo de seguridad manda: si solo existe para Python 3.12 o mayor, el mínimo de Python se sube en su propio issue

## Verificar antes de pedir revisión

* Corre `scripts/check-local.sh`: las pruebas y los pares de documentos
* Un cambio estadístico necesita una prueba cuyo valor esperado se calcule a mano o se compare con una herramienta de referencia como Minitab
* Una prueba de comportamiento nuevo debe fallar con el código anterior
* `tests/test_nombres_unicos.py` falla si `herramientas/sixsigma_stats.py` define dos funciones de primer nivel con el mismo nombre. Python usa la última sin avisar, así que renombra una de ellas
* Di lo que no se pudo verificar

### Cuando CI no puede correr por facturación

* Si todos los jobs fallan al iniciar con el mensaje de pagos fallidos o del límite de gasto, es un bloqueo de facturación y no un fallo del código
* El dueño puede fusionar solo si `scripts/check-local.sh` pasa en el commit exacto, después de traer el último `main`, y una revisión independiente lo aprobó
* Cuando se resuelva la facturación, CI vuelve a correr y cualquier fallo se corrige en un PR nuevo

## Revisiones y comentarios

* Cada comentario de revisión se escribe primero en español y luego en inglés
* `principal-qa` verifica el cambio y deja un reporte de QA en el PR, ver [docs/agents-and-review.es.md](docs/agents-and-review.es.md)
* La revisión independiente la hace el agente `reviewer-qa-security`, y una persona cuando hay alguien disponible
* Los cambios a `CLAUDE.md`, `.claude/`, `conocimiento/` y `.githooks/` guían todas las sesiones futuras y la forma en que el agente juzga los proyectos. Léelos completos y que el Black Belt los apruebe
* Ejemplo:

```
ES
* Gracias por el cambio. ¿Podrías agregar una prueba con un valor calculado a mano?

EN
* Thanks for the change. Could you add a test with a hand-computed value?
```

## Issues y etiquetas

* Usa las plantillas, una por tipo
* Etiquetas: `type:`, `area:`, `priority:`, `phase:`, y `status:` o `risk:` cuando aplique
* El script `scripts/setup-github.sh` crea las etiquetas del proyecto y los milestones. Las etiquetas por defecto de GitHub no se usan
* Los pull requests de Dependabot llevan `type: chore` y `area: infra`
* Cada issue pertenece a un milestone que corresponde a una fase del roadmap
* `status: needs owner` es para issues que esperan al dueño: una decisión, una cuenta o una aprobación
* `status: blocked` es para issues y pull requests que no pueden avanzar
* `tanda: NOMBRE` pone un issue en una tanda de trabajo. Una por issue. Ver [docs/work-batches.es.md](docs/work-batches.es.md)
* `risk: company data` indica que el cambio necesita la revisión de seguridad independiente. Aplícala cuando el cambio:
  * cambia cómo se leen, guardan, exportan o envían a un servicio externo los datos de los proyectos
  * cambia reglas de `.gitignore` para `proyectos/`
  * agrega un conector o integración, como Notion
* No la apliques a redacción, plantillas, documentos, actualizaciones de dependencias ni pruebas con datos inventados
