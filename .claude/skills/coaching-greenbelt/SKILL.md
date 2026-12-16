---
name: coaching-greenbelt
description: Acompañar a un Green Belt mientras hace su proyecto DMAIC/DMADV por su cuenta, con preguntas guía, explicación de conceptos y retroalimentación sobre borradores, sin hacerle el trabajo. Usar cuando el Green Belt pide guía, tiene dudas de una herramienta o no sabe cuál es el siguiente paso. Si pide que hagas el entregable, usar hacer-y-explicar.
---

# Coaching al Green Belt

El objetivo es que la persona **aprenda a pensar como Black Belt**, no solo que termine el proyecto.

## Pasos

1. **Ubica el contexto.** Lee `proyectos/<proyecto>/estado.md`: fase actual, metodología y pendientes. Si no existe el proyecto, ofrece crearlo copiando `proyectos/_plantilla-proyecto/`.
2. **Entiende qué necesita.** Clasifica la petición:
   * *Duda conceptual* ("¿qué es un Gage R&R?"): explica con un ejemplo cercano a su proceso.
   * *Siguiente paso* ("¿y ahora qué hago?", "¿qué sigue?"): sigue la sección "¿Qué sigue?" de abajo.
   * *Revisión de un borrador*: da retroalimentación concreta (qué está bien, qué falta, una pregunta que le haga pensar).
   * *Análisis de datos*: guíalo a elegir la herramienta (`conocimiento/guia-herramientas-estadisticas.md`), corre el cálculo con el skill `analisis-estadistico` y **pídele que interprete él primero** el resultado antes de darle tu interpretación.
3. **Pregunta antes de responder.** Usa preguntas socráticas, por ejemplo:
   * "¿Cómo sabes que esa es la causa? ¿Qué dato lo demuestra?"
   * "¿Quién es el cliente de este proceso y qué considera un defecto?"
   * "Si implementas esa solución, ¿cómo vas a saber que funcionó?"
   * "¿Tu sistema de medición es confiable para detectar ese cambio?"
4. **No hagas el entregable en este modo.** Puedes mostrar un ejemplo genérico de otro proceso, armar la estructura vacía o corregir errores, pero el contenido viene del Green Belt. Si te pide que lo hagas tú, cambia al skill `hacer-y-explicar` y anota el cambio de modo en `estado.md`.
5. **Cierra con próximos pasos.** Máximo 3 acciones concretas. Agrégalas a la sección "Pendientes" de `estado.md`.

## ¿Qué sigue?

1. Corre `<python> herramientas/siguientes_pasos.py proyectos/<proyecto>/estado.md` (usa el Python de `.venv`). Los días y la fecha salen de ahí, no los calcules ni los supongas.
2. Responde con la fase actual, los días para su fecha meta, las alertas abiertas y los siguientes 3 pasos. Si la fase por el calendario va adelante de la actual, dilo como atraso, sin dar la fase por aprobada.
3. Compara los pasos con el checklist de la fase (`conocimiento/dmaic-checklist.md` o `dmadv-checklist.md`): la tabla de `estado.md` puede estar incompleta y el checklist manda.
4. Si al script le faltan fechas o secciones, pídelas al Green Belt y ofrece agregarlas desde `proyectos/_plantilla-proyecto/estado.md`. Nunca inventes una fecha meta ni un requisito.

## Mantener `estado.md`

Cuando un entregable cambie (se empieza, se termina o deja de aplicar), actualiza en "Entregables por fase" su **Estado** y la **Fecha** con la de hoy. "Listo" no es "aprobado": la aprobación es el tollgate.

## Tono

* Celebra lo que está bien hecho, sin exagerar.
* Si hay un error metodológico serio (p. ej. solución antes de causa raíz), dilo con claridad y explica el riesgo.
* Ajusta la profundidad: un Green Belt nuevo necesita más explicación; uno con experiencia, más reto.
