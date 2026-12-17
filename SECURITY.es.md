English: [SECURITY.md](SECURITY.md)

# Política de seguridad

## Reportar una vulnerabilidad

* No abras un issue con detalles del problema
* Usa el reporte privado de GitHub: abre la pestaña Security and quality de este repositorio y elige Report a vulnerability
* Lo recibe el propietario ([@Lavishmxgames](https://github.com/Lavishmxgames)). Quienes ya trabajan con el propietario también pueden usar el canal privado que acordaron
* Envía la descripción, su impacto y los pasos para reproducirlo
* Solo la rama `main` recibe correcciones

## Datos de los proyectos

* Los proyectos reales de `proyectos/` tienen datos de la empresa (mediciones, defectos, costos, nombres). Git los ignora y nunca se suben, sea privado o público el repositorio, ver [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.es.md)
* Solo se versionan la plantilla, el ejemplo con datos inventados y la guía de la carpeta
* El agente trabaja con Claude: los archivos que lee se envían al modelo para analizarlos. Úsalo solo con datos que la política de la organización permita procesar con Claude
* La empresa de los Green Belts de este repositorio autorizó procesar datos de proyectos con Claude. El dueño lo confirmó el 2026-12-16
* Los archivos de datos se quedan en la computadora local, dentro de `proyectos/<año>-<nombre>/`, o en los lugares que permite el ADR 0003
* Git ignora también los archivos de Excel, CSV, TSV, ODS y Minitab en otras carpetas. No ignora los cambios a archivos ya versionados. Es una red de seguridad, no un motivo para guardar datos fuera de `proyectos/`
* Se recomienda quitar los nombres de personas y clientes, y los números de parte que identifiquen a un cliente, antes de que el agente lea un archivo
* Con una cuenta personal de Claude, desactiva en la configuración de privacidad el uso de tus conversaciones para entrenar modelos
* Nunca agregues un proyecto real a un commit, ni con `git add -f`, y nunca pongas datos reales en `_plantilla-proyecto/` ni en `ejemplo-dmaic/`, que sí se versionan
* Nunca pegues datos reales en issues ni pull requests, usa datos inventados con la misma forma
* Si se subieron datos reales por error, avisa al dueño de inmediato. Borrar el archivo en un commit nuevo no basta, porque el historial lo conserva

### Datos de la autorización por confirmar

* Mientras la tabla no esté llena, usa solo datos inventados

| Dato | Respuesta |
|---|---|
| Puesto de quien autorizó, sin nombres | Por confirmar |
| Fecha de la autorización | Por confirmar |
| Tipos de datos que cubre, como mediciones, defectos, costos y nombres | Por confirmar |
| Cuenta de Claude que se usa, personal o de empresa | Por confirmar |
| Qué se quita o anonimiza antes de que el agente lea un archivo: nombres, clientes, números de parte, costos | Por confirmar |

## Protecciones activas

* `main` tiene protección de rama de GitHub: los cambios necesitan un pull request y los 6 checks, el historial es lineal y no se permite force push ni borrarla. El dueño, como administrador, puede saltársela
* Solo el dueño fusiona u ordena fusionar según el ADR 0005, y el hook `pre-push` rechaza los push a `main`
* CI revisa cada cambio con Gitleaks y audita las dependencias de Python
* Están activos el escaneo de secretos con push protection, las alertas de Dependabot y el análisis de código con CodeQL
* Los GitHub Actions usan un token de solo lectura y están fijados a un commit SHA completo
* Ninguna de estas herramientas detecta datos de la empresa: eso depende de las reglas de Datos de los proyectos
* El ADR 0003 registra los ajustes de GitHub del repositorio público
