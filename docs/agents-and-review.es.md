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
* `principal-qa`: diseña el plan de pruebas, verifica los números contra referencias independientes, agrega pruebas de casos límite y revisa el comportamiento del agente. Edita pruebas y ejemplos, nunca el código bajo prueba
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
* El revisor aprueba solo con CI en verde y sin hallazgos bloqueantes abiertos
