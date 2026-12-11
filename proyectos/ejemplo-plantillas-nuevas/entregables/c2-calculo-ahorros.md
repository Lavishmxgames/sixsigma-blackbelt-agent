# Cálculo de ahorros

Proyecto: scrap por peso de la tapa TR-38, línea 3  Moneda: MXN  Periodo evaluado: julio de 2026, proyectado a 12 meses  Fecha: 2026-08-10

Caso inventado para práctica. Los importes son ficticios. El porcentaje de scrap sale del comando `sigma` sobre el registro de scrap; la aritmética del importe se hace a mano y se repite en `tests/test_ejemplo_plantillas_nuevas.py`.

## Base de comparación
| Dato | Antes (línea base) | Después | Fuente |
|---|---|---|---|
| Métrica principal (Y) | Peso medio 12.1086 g, Ppk 0.5882 | Peso medio 12.0185 g, Ppk 1.7038 | `datos/linea-base.csv` y `datos/control.csv`, comando `capacidad` |
| Scrap por peso | 4.0 % (5 520 de 138 000 piezas, noviembre de 2025 a enero de 2026) | 0.05 % (23 de 46 000 piezas, julio de 2026) | Registro de scrap del sistema de producción, comando `sigma` |
| Volumen anual | 550 000 piezas | 550 000 piezas | Plan de producción 2026 |
| Costo unitario | 4.20 MXN por pieza rechazada | 4.20 MXN por pieza rechazada | Costo estándar de Finanzas |

## Ahorro duro
| Concepto | Fórmula | Importe anual | Fuente |
|---|---|---|---|
| Menos piezas rechazadas por peso (resina, energía y tiempo de máquina) | (4.0 % menos 0.05 %) × 550 000 × 4.20 MXN | 91 245 MXN | Registro de scrap y costo estándar |

## Ahorro suave
| Concepto | Fórmula | Importe o medida | Fuente |
|---|---|---|---|
| Quejas del cliente por tapas que no sellan | Quejas por trimestre, antes contra después | 3 en el último trimestre antes del proyecto; después: pendiente de medir | Línea de llenado del cliente |
| Tiempo del supervisor en revisar y separar piezas | No medido | Sin importe: no se suma al duro | |

## Costo de la mejora
| Concepto | Importe | Único o recurrente |
|---|---|---|
| S1: 3 termorreguladores nuevos y su instalación (38 000 MXN cada uno, de la cotización supuesta en Improve) | 114 000 MXN | Único |
| S2: horas de capacitación del turno vespertino y bloqueo con clave [SUPUESTO] | 6 000 MXN | Único |
| Calibración trimestral de los termorreguladores | Sin importe estimado | Recurrente |

## Resumen
* Ahorro duro anual: 91 245 MXN
* Ahorro suave anual: sin importe; las quejas del cliente se miden en Control
* Costo de la mejora: 120 000 MXN, único
* Beneficio neto duro del primer año: 91 245 menos 120 000 = menos 28 755 MXN. No es un error: la inversión es mayor que el ahorro de un año
* Periodo de recuperación (meses): 15.8 (120 000 / 91 245 × 12; la calibración trimestral no tiene importe estimado y no se resta)

## Supuestos
| Supuesto | Quién lo confirma | Confirmado |
|---|---|---|
| Costo estándar de 4.20 MXN por pieza rechazada | Marta Gil, contraloría de planta | Sí, 2026-08-10 |
| Volumen anual de 550 000 piezas | Marta Gil, con el plan de producción 2026 | Sí, 2026-08-10 |
| El scrap de julio de 2026 (0.05 %) se mantiene los 12 meses del ahorro anual | Jorge Ibarra | No: se revisa con la carta de control y el registro mensual de scrap |
| El resultado se mantiene al menos 16 meses, que cubre los 15.8 de recuperación (el ahorro no paga la inversión antes) | Jorge Ibarra | No: solo hay datos de un mes; se revisa con la carta de control y el registro mensual de scrap |
| Toda la baja del scrap se debe a las soluciones del proyecto | Elena Ríos, Black Belt | No: no se separó el efecto de cada solución |
| El costo de S2 es de 6 000 MXN, como en la propuesta de Improve | Marta Gil | No: es un supuesto |

## Firma de Finanzas
Nombre: Marta Gil  Puesto: Contraloría de planta  Firma: M. Gil  Fecha: 2026-08-10

Observaciones: valida el ahorro duro de 91 245 MXN al año con los supuestos confirmados. El beneficio neto del primer año es negativo y la inversión se recupera en 15.8 meses.
