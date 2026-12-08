English: [SECURITY.md](SECURITY.md)

# Política de seguridad

## Reportar una vulnerabilidad

* No abras un issue con detalles del problema
* Contacta al propietario ([@Lavishmxgames](https://github.com/Lavishmxgames)) por un canal privado ya acordado
* Envía la descripción, su impacto y los pasos para reproducirlo
* Solo la rama `main` recibe correcciones

## Datos de los proyectos

* Este repositorio es privado. Los datos de `proyectos/` (mediciones, defectos, costos, nombres) pertenecen a la organización
* Solo tiene acceso quien participa en los proyectos: el Black Belt, los Green Belts y los champions
* El agente trabaja con Claude: los archivos que lee se envían al modelo para analizarlos. Úsalo solo con datos que la política de la organización permita procesar con Claude
* Nunca pegues datos reales en issues ni pull requests, usa datos inventados con la misma forma
* En proyectos muy sensibles, anonimiza los datos (por ejemplo `Operador A` en lugar de nombres) o descomenta en `.gitignore` la regla que deja fuera `proyectos/*/datos/`
* CI revisa cada cambio con Gitleaks y audita las dependencias de Python
