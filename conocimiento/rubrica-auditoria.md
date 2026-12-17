# Rúbrica de auditoría (100 puntos)

Cada dimensión se califica de 0 a 4 y se multiplica por su peso.
0 = ausente · 1 = muy débil · 2 = parcial · 3 = adecuado · 4 = ejemplar

Si el proyecto es del programa de certificación Green Belt, revisa también [certificacion-greenbelt.md](certificacion-greenbelt.md).

| Dimensión | Peso | Qué se evalúa |
|---|---|---|
| 1. Definición del problema y alcance | 3 | Problema medible, Y bien definida, meta SMART, alcance manejable |
| 2. Caso de negocio y beneficios | 3 | Cálculo explícito, supuestos razonables, validado |
| 3. Sistema de medición | 3 | MSA adecuado al tipo de dato y aceptable |
| 4. Línea base y capacidad | 2 | Datos suficientes, estabilidad, normalidad o método para datos no normales (M5), capacidad correcta |
| 5. Análisis de causa raíz | 4 | Causas verificadas con datos y pruebas adecuadas |
| 6. Soluciones y piloto | 4 | Soluciones ligadas a causas, piloto con evidencia estadística |
| 7. Control y sostenibilidad | 3 | Plan de control, carta en uso, documentación, entrega |
| 8. Trazabilidad y lógica | 2 | Hilo coherente de Y → X → solución → control |
| 9. Gestión del proyecto y equipo | 1 | Tollgates a tiempo, involucramiento del champion y equipo |

Suma de pesos = 25 → puntaje máximo 25 × 4 = 100.

## Niveles

| Puntaje | Nivel | Significado |
|---|---|---|
| 85 a 100 | Ejemplar | Certificable; buen caso para compartir |
| 70 a 84 | Sólido | Certificable con observaciones menores |
| 55 a 69 | En desarrollo | Corregir hallazgos y re-auditar |
| < 55 | Insuficiente | Fallas metodológicas de fondo |

**Regla:** cualquier hallazgo crítico abierto impide el nivel "Sólido" o mayor, sin importar el puntaje. En un proyecto del programa de certificación, un requisito `Confirmado` sin cumplir también impide declararlo certificable.

Para proyectos que aún no cierran, califica solo las dimensiones de las fases completadas y reporta el puntaje como porcentaje de lo evaluable.
