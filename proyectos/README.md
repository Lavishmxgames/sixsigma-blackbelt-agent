# Proyectos

Para empezar un proyecto nuevo, copia la plantilla:

```bash
cp -r proyectos/_plantilla-proyecto proyectos/2026-nombre-corto
```

o pídeselo al agente: *"Crea el proyecto 2026-scrap-linea-3"*.

Cada proyecto tiene:
* `estado.md`: fase, decisiones y pendientes (el agente lo lee y actualiza)
* `entregables/`: charter, SIPOC, FMEA, análisis…
* `datos/`: CSV/Excel con los datos crudos
* `revisiones/`: reportes de tollgate y auditoría

## Proyecto de ejemplo

* `proyectos/ejemplo-dmaic/` es un proyecto DMAIC completo con datos inventados, para practicar análisis y revisiones de tollgate
* Empieza por su `LEEME.md`
