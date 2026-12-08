English: [SECURITY.md](SECURITY.md)

# Política de seguridad

## Reportar una vulnerabilidad

* No abras un issue público con detalles del problema
* Usa el reporte privado de vulnerabilidades de GitHub: pestaña Security y luego Report a vulnerability
* Envía la descripción, su impacto y los pasos para reproducirlo
* Solo la rama `main` recibe correcciones

## Datos de los proyectos

* Este repositorio es público. Todo lo que se sube lo puede ver cualquiera, también en el historial
* Los proyectos reales de `proyectos/` tienen datos de la empresa (mediciones, defectos, costos, nombres). Git los ignora y nunca se suben, ver [ADR 0003](docs/adr/0003-public-repository-private-projects.es.md)
* Solo se versionan la plantilla, el ejemplo con datos inventados y la guía de la carpeta
* El agente trabaja con Claude: los archivos que lee se envían al modelo para analizarlos. Úsalo solo con datos que la política de la organización permita procesar con Claude
* Nunca pegues datos reales en issues ni pull requests, usa datos inventados con la misma forma
* Si se subieron datos reales por error, avisa al dueño de inmediato. Borrar el archivo en un commit nuevo no basta, porque el historial lo conserva

## Protecciones activas

* `main` está protegida: pull request, 6 checks obligatorios y la aprobación del code owner
* Escaneo de secretos con bloqueo de push, alertas y actualizaciones de seguridad de Dependabot
* CI revisa cada cambio con Gitleaks y audita las dependencias de Python
* Los GitHub Actions usan un token de solo lectura y están fijados a un commit SHA completo
