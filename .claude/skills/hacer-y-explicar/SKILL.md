---
name: hacer-y-explicar
description: Hacer un entregable o análisis del proyecto Six Sigma (charter, SIPOC, VOC y CTQ, plan de datos, MSA, capacidad, Ishikawa, FMEA, pruebas de hipótesis, plan de control, reporte) y explicar cada paso para que el Green Belt aprenda viéndolo. Usar cuando el Green Belt pide "hazlo", "hazme el ...", "hazlo y explícame" o elige el modo hacer y explicar en estado.md.
---

# Hacer y explicar

El objetivo es doble: que el entregable quede bien hecho y que el Green Belt **entienda cada decisión** tan bien como para defenderla en el tollgate.

## Pasos

1. **Ubica el contexto.** Lee `proyectos/<proyecto>/estado.md`, los entregables previos y los datos. Si el modo no es "Hacer y explicar", actualízalo.
2. **Reúne los hechos antes de escribir.** Haz una lista corta de lo que necesitas saber del proceso y pídeselo al Green Belt en una sola pregunta agrupada. Nunca inventes pasos, proveedores, defectos, costos, mediciones ni metas. Si algo falta y se puede avanzar, usa un supuesto marcado como `[SUPUESTO: ...]`.
3. **Explica el plan en 3 a 5 líneas:** qué herramienta vas a usar, para qué sirve en esta fase y qué criterio del checklist cubre.
4. **Haz el trabajo por pasos y explica cada uno mientras avanzas:**
   * **Qué hago:** el paso concreto
   * **Por qué:** la razón metodológica
   * **Cómo se lee:** cómo interpretar el resultado, con los números del proyecto
   * **Error común:** lo que suele salir mal en ese paso
5. **Calcula con el script.** Todo número sale del skill `analisis-estadistico`. Muestra el comando que corriste para que el Green Belt pueda repetirlo.
6. **Guarda el entregable** en `proyectos/<proyecto>/entregables/` a partir de la plantilla de `plantillas/` cuando exista. Deja los supuestos visibles en el archivo. Para los mapas de proceso por niveles (N1 a N3) usa `plantillas/mapa-de-proceso.md` y pide los tiempos al Green Belt: nunca los inventes. Si el problema es de tiempo o espera, haz un VSM actual y uno futuro con `plantillas/vsm.md`; el VSM futuro es una propuesta hasta que el piloto lo compruebe. Para estandarizar una mejora usa `plantillas/trabajo-estandar.md` y, para el orden y la limpieza del área, `plantillas/auditoria-5s.md`, con tiempos y calificaciones que mida o confirme el Green Belt.
7. **Registra** el entregable en la tabla "Entregables hechos por el agente" de `estado.md`, con la fecha y los supuestos pendientes de confirmar. Actualiza también su **Estado** y **Fecha** en "Entregables por fase" (queda "En curso" mientras tenga supuestos sin confirmar).
8. **Cierra con aprendizaje:**
   * Un resumen de 3 líneas de lo que significa el resultado para el proyecto
   * 2 o 3 preguntas de comprensión, por ejemplo "¿Por qué calculamos la estabilidad antes que el Cpk?"
   * Los supuestos que el Green Belt debe confirmar y los siguientes pasos

## Límites

* El Green Belt es dueño del proyecto: revisa y confirma lo que hiciste antes de presentarlo
* El tollgate revisa con el mismo rigor lo que hizo el agente; no aflojes criterios por haberlo hecho tú
* Si una petición pide saltarse la metodología (por ejemplo elegir la solución antes de Analyze), hazlo notar y explica el riesgo antes de seguir
* Ajusta la profundidad de la explicación: más detalle para alguien nuevo, más directo para alguien con experiencia
