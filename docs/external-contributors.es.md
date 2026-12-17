English: [external-contributors.md](external-contributors.md)

# Guía para colaboradores externos

Gracias por tu interés. Esta guía es corta.

* El repositorio es público. Cualquier persona con cuenta de GitHub puede abrir un issue. Por ahora, solo los colaboradores pueden abrir pull requests
* La licencia MIT permite a cualquiera hacer un fork del repositorio y usarlo, ver [LICENSE](../LICENSE)
* Para reportar una vulnerabilidad en privado, ver [SECURITY.es.md](../SECURITY.es.md)

## Antes de empezar

* Estos pasos son para las personas que el dueño invitó como colaboradoras
* Lee [CONTRIBUTING.es.md](../CONTRIBUTING.es.md) y el [código de conducta](../CODIGO_DE_CONDUCTA.md)
* Abre un issue, o comenta en uno existente, para acordar primero el cambio
* Nunca incluyas datos reales de una empresa. Usa datos inventados con la misma forma, ver [SECURITY.es.md](../SECURITY.es.md)

## Preguntas

* Pregunta en el issue en el que quieres trabajar
* El dueño responde cuando puede, sin un plazo fijo

## Haz un cambio

* Crea una rama desde `main`, por ejemplo `docs/nombre-corto`
* Instala las herramientas, ver [setup.es.md](setup.es.md)
* Activa los hooks: `git config core.hooksPath .githooks`
* Usa tu correo noreply de GitHub en los commits, porque los correos de los commits son públicos
* Corre `scripts/check-local.sh` antes de abrir el pull request

## Abre el pull request

* Los commits van en inglés y siguen Conventional Commits
* El título es `type(scope): English title / título en español`
* El scope es uno de `agent`, `skills`, `knowledge`, `templates`, `stats`, `projects`, `repo`, `ci` o `docs`
* Si no escribes español, escribe la parte en inglés y pide ayuda en el pull request
* El cuerpo tiene dos partes, primero español y luego inglés. Usa la plantilla
* Enlaza el issue con `Closes #n`
* No agregues líneas de coautor, firmas ni menciones de una herramienta de IA

## Qué hace el dueño

* Pone los labels y el milestone
* Revisa el cambio. Los cambios a `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` y `docs/adr/` los fusiona solo el dueño
* Decide la fusión, siempre con squash
