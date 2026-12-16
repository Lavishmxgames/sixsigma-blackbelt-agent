# Proyectos

Los proyectos reales tienen datos de la empresa, así que **Git los ignora y nunca se suben**, sea privado o público este repositorio (ver `docs/adr/0003-real-projects-out-of-the-repository.es.md`). Solo se versionan esta guía, la plantilla y el proyecto de ejemplo con datos inventados.

Para empezar un proyecto nuevo, copia la plantilla:

```bash
cp -r proyectos/_plantilla-proyecto proyectos/2026-nombre-corto
```

o pídeselo al agente: *"Crea el proyecto 2026-scrap-linea-3"*.

Cada proyecto tiene:
* `estado.md`: fase, decisiones y pendientes (el agente lo lee y actualiza)
* `entregables/`: charter, SIPOC, FMEA, análisis
* `datos/`: CSV o Excel con los datos crudos
* `revisiones/`: reportes de tollgate y auditoría

## Nombres de los entregables

Las plantillas de `plantillas/` se enlazan entre sí con su nombre corto. Al copiarlas a `entregables/` de un proyecto, ponles el prefijo de su fase (`d` Define, `m` Measure, `a` Analyze, `i` Improve, `c` Control) y un número, y cambia los enlaces a esos nombres. Es la convención de `ejemplo-dmaic/` y de `ejemplo-plantillas-nuevas/`.

| Plantilla | Nombre en el proyecto de ejemplo |
|---|---|
| `project-charter.md` | `d1-charter.md` |
| `sipoc.md` | `d2-sipoc.md` |
| `raci-comunicacion.md` | `d2-raci-comunicacion.md` |
| `definicion-operacional.md` | `d3-definicion-operacional.md` |
| `plan-de-piloto.md` | `i1-plan-de-piloto.md` |
| `mapa-de-proceso.md` | `m1-mapa-de-proceso.md` |
| `plan-de-control.md` | `c1-plan-de-control.md` |
| `vsm.md` | `m2-vsm.md` |
| `calculo-ahorros.md` | `c2-calculo-ahorros.md` |
| `trabajo-estandar.md` | `i2-trabajo-estandar.md` |
| `auditoria-5s.md` | `i3-auditoria-5s.md` |
| `reporte-final.md` | `c3-reporte-final.md` |
| `acta-cierre-entrega.md` | `c4-acta-cierre-entrega.md` |
| `fmea.csv` | `a1-amef.csv` |
| `registro-pruebas-hipotesis.csv` | `a2-registro-pruebas-hipotesis.csv` |
| `carta-finanzas.md` | `c5-carta-finanzas.md` |
| `lista-entregables.md` | `c6-lista-entregables.md` |

Ejemplo: en `reporte-final.md` el enlace `[plan-de-control.md](plan-de-control.md)` pasa a `[c1-plan-de-control.md](c1-plan-de-control.md)`.

## Proyecto de ejemplo

* `proyectos/ejemplo-dmaic/` es un proyecto DMAIC completo con datos inventados, para practicar análisis y revisiones de tollgate
* Empieza por su `LEEME.md`
* Para practicar, sigue el paso 5 de ese `LEEME.md`: exporta el repositorio a una carpeta temporal y trabaja ahí, nunca dentro de `ejemplo-dmaic/` en el repositorio
* `proyectos/ejemplo-plantillas-nuevas/` es el mismo caso llenado con las plantillas de charter, RACI, plan de piloto, plan de control, ahorros, reporte final y acta de cierre y entrega. Sirve para ver cómo se encadenan; empieza por su `estado.md` y `NOTAS-DE-LLENADO.md`
* Tampoco trabajes dentro de `ejemplo-plantillas-nuevas/`: copia lo que necesites a una carpeta nueva

## Respaldo y revisión

* Como los proyectos no se suben aquí, respalda tu carpeta en el almacenamiento que permita tu organización
* Si el Black Belt necesita revisar tu proyecto desde su equipo, compártanlo por un repositorio privado aparte o por la carpeta compartida de la organización, nunca por este repositorio
* Antes de un commit, `git status` no debe mostrar archivos de tu proyecto. Si aparece alguno, avisa al dueño
* Nunca trabajes dentro de `_plantilla-proyecto/` ni de `ejemplo-dmaic/`: esas carpetas sí se suben. Copia siempre a una carpeta nueva
* Cuidado con `git clean -fdx` o `git clean -fdX`: borran los archivos ignorados, incluidos tus proyectos, sin forma de recuperarlos
