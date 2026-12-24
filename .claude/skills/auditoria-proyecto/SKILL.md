---
name: auditoria-proyecto
description: Auditar un proyecto Six Sigma completo (todas las fases hasta la actual) con la rúbrica de puntaje, verificar los cálculos y los ahorros, y emitir un reporte de auditoría. Usar para cierre de proyecto, certificación del Green Belt o cuando se pide "auditar el proyecto".
---

# Auditoría de proyecto

## Pasos

1. **Inventario.** Lista lo que existe en `proyectos/<proyecto>/` (entregables, datos, revisiones previas) y compáralo con lo esperado para la fase actual. Lo que falta ya es un hallazgo.
2. **Trazabilidad de punta a punta.** Verifica que haya un hilo lógico:
   problema (Y) → línea base medida → MSA válido → causas raíz (X) verificadas con datos → soluciones que atacan esas X → mejora demostrada estadísticamente → controles que la sostienen → beneficio validado.
   Cada eslabón roto es un hallazgo.
3. **Verifica los datos y las cifras** con el skill `verificacion-datos` y **recalcula** con el skill `analisis-estadistico`: línea base, capacidad antes/después, MSA, pruebas de hipótesis y la mejora. Anota diferencias.
4. **Revisa los beneficios.** ¿El ahorro tiene cálculo explícito, supuestos razonables y validación de Finanzas? Distingue ahorro duro (en el estado de resultados) de suave (evitado, capacidad liberada).
5. **Revisa las revisiones de tollgate previas** en `revisiones/`: ¿se cerraron las condiciones?
6. **Puntúa** con `conocimiento/rubrica-auditoria.md`. Si el proyecto es del programa de certificación Green Belt, revisa también `conocimiento/certificacion-greenbelt.md` y reporta cada requisito.
7. **Escribe el reporte** en `proyectos/<proyecto>/revisiones/AAAA-MM-DD-auditoria.md`:

```markdown
# Auditoría: <Proyecto>
Fecha: · Auditor: Agente Black Belt · Green Belt: · Metodología: · Fase:
## Resultado: <puntaje>/100, nivel <Nivel>
## Resumen ejecutivo (para el champion, 5 líneas)
## Puntaje por dimensión (tabla de la rúbrica)
## Hallazgos
### Críticos  ### Mayores  ### Menores / oportunidades
(cada uno: qué se encontró, evidencia, riesgo, acción recomendada)
## Verificación de cálculos (valor reportado vs. recalculado)
## Fortalezas del proyecto
## Recomendación (cerrar / corregir y re-auditar / certificable)
```

8. Actualiza `estado.md` con la fecha y resultado de la auditoría.

## Severidad de hallazgos

* **Crítico:** invalida la conclusión del proyecto (MSA no aceptable, causa raíz sin evidencia, mejora no significativa, ahorro sin sustento, línea base, resultado o dato del ahorro que no se reproduce, línea base `No verificable`, dos definiciones de la Y).
* **Mayor:** debilita la conclusión pero se puede corregir (muestra pequeña, falta de plan de reacción).
* **Menor:** forma, documentación, claridad.
