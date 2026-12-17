# Mapa de la cadena de valor (VSM)

Proceso: inyección de la tapa TR-38, línea 3  Producto: tapa roscada de polipropileno  Unidad de análisis: una caja de 2 000 piezas  Fecha: 2026-02-13

Caso inventado para práctica. Empresa, personas y tiempos son ficticios. Los pasos y los tiempos son los del nivel 3 de [m1-mapa-de-proceso.md](m1-mapa-de-proceso.md). Los números se repiten a mano en `tests/test_vsm.py`.

## 1. Demanda y takt time
| Concepto | Valor |
|---|---|
| Demanda del cliente por periodo (unidades de análisis) | 1.1 cajas por día (2 200 piezas por día, de 550 000 al año en 250 días) |
| Tiempo disponible por periodo, sin paros planeados | 840 min por día |
| Takt time (tiempo disponible ÷ demanda) | 763.6 min por caja |
| Tiempo del paso más lento | 400 min (paso 3, inyectar y sostener presión) |
| ¿El paso más lento cabe en el takt time? | Sí |

* El paso más lento cabe en el takt time: la línea puede cumplir la demanda. El problema no es la capacidad, es la espera y el peso fuera de especificación

## 2. VSM actual
| # | Paso | Espera antes | Tiempo de proceso | Tipo | Operadores | Inventario antes | Observaciones |
|---|---|---|---|---|---|---|---|
| 1 | Secar y cargar la resina | 120 | 240 | NVA necesario | 1 | 2 sacos | Resina del almacén de línea |
| 2 | Montar el molde y ajustar parámetros | 45 | 90 | NVA necesario | 1 | 0 | Ajuste según HA-L3-07 |
| 3 | Inyectar y sostener presión | 15 | 400 | VA | 0 | 0 | Máquina |
| 4 | Enfriar y expulsar la pieza | 0 | 80 | VA | 0 | 0 | Máquina |
| 5 | Pesar la muestra de la cavidad 1 | 60 | 20 | NVA necesario | 1 | 1 muestra | Espera a que la técnica de calidad llegue |
| 6 | Separar el scrap y empacar | 30 | 50 | NVA | 1 | 1 caja | Incluye separar el rechazo por peso |

| Resumen del VSM actual | Valor |
|---|---|
| Tiempo de entrega (suma de esperas más suma de procesos) | 1 150 min |
| Tiempo de valor agregado | 480 min |
| Eficiencia del ciclo (valor agregado ÷ tiempo de entrega) | 41.7 % |

## 3. Desperdicios encontrados
| Desperdicio | Paso | Evidencia |
|---|---|---|
| Espera | 5 | 60 min antes de pesar: la máquina sigue produciendo sin saber si el peso está en especificación |
| Defectos | 6 | Rechazo por peso: 4.0 % de las piezas |
| Sobreprocesamiento | 6 | Trabajo extra sobre piezas que ya salieron mal: separar a mano el rechazo que el peso ya identificó. Casi desaparece al quitar el defecto |

## 4. VSM futuro
Es una propuesta [SUPUESTO: se comprueba con el piloto y los datos de Control].

| # | Paso | Espera antes | Tiempo de proceso | Tipo | Cambio propuesto |
|---|---|---|---|---|---|
| 1 | Secar y cargar la resina | 120 | 240 | NVA necesario | Sin cambio |
| 2 | Montar el molde y ajustar parámetros | 45 | 90 | NVA necesario | Sin cambio en tiempo; presión bloqueada con clave |
| 3 | Inyectar y sostener presión | 15 | 400 | VA | Termorregulador nuevo y paro por temperatura |
| 4 | Enfriar y expulsar la pieza | 0 | 80 | VA | Sin cambio |
| 5 | Pesar la muestra de la cavidad 1 | 10 | 20 | NVA necesario | Balanza junto a la línea, para pesar sin esperar |
| 6 | Separar el scrap y empacar | 30 | 20 | NVA | Menos rechazo por peso, menos piezas que separar |

* Nota posterior a la fecha del mapa: en julio de 2026 el scrap por peso fue 0.05 % ([análisis de Control](../../ejemplo-dmaic/entregables/c2-analisis-control.md)), lo que respalda que haya menos piezas que separar en el paso 6. No mide los 20 minutos propuestos

## 5. Actual contra futuro
| Concepto | Actual | Futuro | Cambio |
|---|---|---|---|
| Tiempo de entrega | 1 150 min | 1 070 min | Menos 80 min (7.0 %) |
| Tiempo de valor agregado | 480 min | 480 min | Sin cambio |
| Eficiencia del ciclo | 41.7 % | 44.9 % | Más 3.2 puntos |

## Supuestos pendientes de confirmar
* [ ] La espera de 10 minutos antes de pesar con la balanza junto a la línea [SUPUESTO: se mide en el piloto]
* [ ] Los 20 minutos de separar y empacar con menos rechazo [SUPUESTO: depende de que el scrap baje a la meta]
