# Política de seguridad

## Reportar una vulnerabilidad

**No abras un issue con detalles del problema.** Contacta al propietario del repositorio ([@Lavishmxgames](https://github.com/Lavishmxgames)) por un canal privado ya acordado y envía:

- Descripción del problema y su impacto.
- Pasos para reproducirlo.

Solo la rama `main` recibe correcciones.

## Datos de los proyectos

- Este repositorio es **privado**. Los datos de `proyectos/` (mediciones, defectos, costos, nombres) pertenecen a la organización.
- Solo se da acceso a quien participa en los proyectos: Black Belt, Green Belts y champions.
- El agente trabaja con Claude: los archivos que lee se envían al modelo para analizarlos. Usa este agente solo con datos que la política de tu organización permita procesar con Claude.
- No pegues datos reales en issues ni pull requests: usa datos inventados con la misma forma.
- Si un proyecto tiene datos especialmente sensibles, anonimízalos (p. ej. `Operador A` en lugar de nombres) o descomenta en `.gitignore` la regla que excluye `proyectos/*/datos/`.
- CI revisa cada cambio con Gitleaks para detectar secretos.
