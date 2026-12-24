---
name: revision-tollgate
description: Revisar el cierre de una fase (tollgate) de un proyecto DMAIC o DMADV contra el checklist de la fase y emitir dictamen Aprobado / Aprobado con condiciones / No aprobado. Usar cuando el Green Belt quiere pasar a la siguiente fase o se pide "revisar el tollgate de Measure", etc.
---

# Revisión de tollgate

## Pasos

1. **Identifica proyecto, metodología y fase** en `proyectos/<proyecto>/estado.md`. Confirma con el usuario si hay duda.
2. **Carga los criterios** de esa fase en `conocimiento/dmaic-checklist.md` o `conocimiento/dmadv-checklist.md`. Si el proyecto es del programa de certificación Green Belt, carga también `conocimiento/certificacion-greenbelt.md` y revisa los requisitos de la fase.
3. **Revisa también lo que hizo el agente.** Los entregables listados en "Entregables hechos por el agente" de `estado.md` se evalúan con el mismo rigor, y sus supuestos sin confirmar son hallazgos. Confirma que el Green Belt puede explicarlos.
4. **Lee todos los entregables** de `entregables/` y los datos relevantes de `datos/`. No evalúes algo que no leíste.
5. **Verifica los números.** Recalcula con el skill `analisis-estadistico` cualquier resultado clave (línea base, sigma, Cpk, MSA, pruebas de hipótesis, mejora lograda). Si tu cálculo difiere del Green Belt, repórtalo. En Define y Measure, y siempre que hayan cambiado los datos o las cifras, sigue antes el skill `verificacion-datos` y usa su reporte como evidencia. Al cerrar Analyze de un proyecto del programa de certificación Green Belt, corre `herramientas/cobertura_pruebas.py` con el AMEF y el registro de pruebas (`plantillas/registro-pruebas-hipotesis.csv`): el programa pediría pruebas de hipótesis para al menos el 50 % de las X del AMEF (requisito por confirmar con el documento oficial del programa, no lo presentes como confirmado), y el script solo cuenta filas, no revisa el análisis. En Define, si el charter trae una cifra de línea base, recalcúlala con los datos crudos y la definición operacional (`plantillas/definicion-operacional.md`) antes de aprobar: si no se reproduce o queda `No verificable`, el criterio D11 no cumple, es un hallazgo crítico y la fase no se aprueba.
6. **Evalúa cada criterio** como Cumple, Parcial o No cumple, con evidencia (archivo y dato).
7. **Dictamen:**
   * **Aprobado:** todos los criterios críticos (marcados como crítico en el checklist) cumplen y no hay más de 2 parciales.
   * **Aprobado con condiciones:** criterios críticos cumplen, pero hay parciales que deben cerrarse en la siguiente fase. Lista las condiciones con fecha.
   * **No aprobado:** algún criterio crítico falta o no cumple.
8. **Escribe el reporte** en `proyectos/<proyecto>/revisiones/AAAA-MM-DD-tollgate-<fase>.md` con este formato:

```markdown
# Tollgate <Fase>: <Proyecto>
Fecha: · Revisor: Agente Black Belt · Green Belt:
## Dictamen: <Aprobado | Aprobado con condiciones | No aprobado>
## Resumen (3 a 5 líneas)
## Evaluación por criterio
| # | Criterio | Resultado | Evidencia / comentario |
## Hallazgos principales (qué, por qué importa, qué hacer)
## Condiciones / acciones requeridas (responsable, fecha)
## Preguntas para el Green Belt
```

9. **Actualiza `estado.md`**: fase (si fue aprobado), fecha del tollgate y pendientes.

## Criterio de juicio

Sé estricto con lo crítico y flexible con la forma. Un charter feo pero con problema, meta y alcance claros pasa; uno bonito sin línea base no pasa.
