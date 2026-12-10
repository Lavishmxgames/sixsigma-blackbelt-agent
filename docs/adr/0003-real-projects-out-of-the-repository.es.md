# 0003 Los proyectos reales quedan fuera del repositorio

English: [0003-real-projects-out-of-the-repository.md](0003-real-projects-out-of-the-repository.md)

* Estado: aceptada. Los proyectos reales de `proyectos/` los ignora Git y nunca se suben, sea privado o público el repositorio. Viven en la carpeta local del Green Belt, o en un repositorio privado aparte o una carpeta compartida aprobada. El ADR en inglés lista los ajustes de GitHub que se aplican si el repositorio se vuelve público
* La decisión original se escribió cuando el repositorio era privado y se conserva tal cual: el estado actual es el de la nota siguiente.
* Aplicado el 2026-12-10: el repositorio es público y `main` está protegido (PR obligatorio, los 6 checks, historial lineal, sin force push ni borrado). Las aprobaciones obligatorias quedan en 0 a propósito, porque el dueño es el único responsable del código y no puede aprobar su propio PR. Las demás medidas también están activas: secret scanning con push protection, alertas y actualizaciones de Dependabot, reporte privado de vulnerabilidades, token de Actions de solo lectura, aprobación de workflows externos y solo squash merge
