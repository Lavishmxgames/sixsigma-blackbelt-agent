# Hoja de trabajo estándar

Proceso: inyección de la tapa TR-38, línea 3  Puesto: técnico de ajuste  Producto: tapa roscada de polipropileno  Versión: 1  Fecha: 2026-06-12

Caso inventado para práctica. Empresa, personas y tiempos son ficticios. Es la hoja del arranque de un lote, después de verificar la causa del peso (la temperatura del molde de M3) en Analyze. Es la versión previa a terminar la implementación del [plan de piloto](i1-plan-de-piloto.md): la alarma, el paro y el bloqueo de la presión quedan listos el 19 de junio y la capacitación de los técnicos el 26. Hasta el 19 de junio los pasos 2 y 3 no se pueden cumplir como están escritos.

## 1. Qué se estandariza
| Concepto | Valor |
|---|---|
| Ciclo o actividad | Ajuste de parámetros y arranque de un lote |
| Con qué frecuencia se hace | Una vez por lote, al montar el molde |
| Tiempo disponible para el ciclo (takt time o ventana del paso en el VSM) | 90 min, el tiempo de proceso del paso 2 del [VSM](m2-vsm.md) |
| Inventario estándar en proceso | Ninguno: el ajuste se hace con la máquina parada |
| Seguridad y calidad que no se negocian | Máquina bloqueada y sin energía al tocar el molde; peso de las 5 piezas dentro de 11.60 a 12.40 g antes de liberar |

## 2. Secuencia del trabajo
| # | Paso | Punto clave (cómo) | Razón del punto clave (por qué) | Tiempo manual |
|---|---|---|---|---|
| 1 | Verificar que la hoja HA-L3-07 es la vigente | Revisar el número de revisión contra el tablero | Un ajuste con una hoja vieja repite un error ya corregido | 3 min |
| 2 | Verificar el setpoint del termorregulador y la alarma | Setpoint en 60 °C y alarma activa de 58 a 62 °C | La temperatura del molde de M3 fue la causa verificada del peso alto | 5 min |
| 3 | Cargar la presión de sostenimiento y poner el bloqueo | La presión de la hoja, con la clave puesta | Evita cambios de presión a criterio de cada turno | 4 min |
| 4 | Arrancar y purgar el barril | Purgar hasta que la resina salga limpia | Una resina vieja en el barril deja piezas con llenado incompleto | 10 min |
| 5 | Pesar 5 piezas de la cavidad 1 | En la balanza junto a la línea, sin esperar a calidad | Se detecta el desvío antes de producir el lote | 6 min |
| 6 | Registrar peso y temperatura | En el registro de la línea, con la hora | Deja el dato para la carta de control | 2 min |

* Cambia quién pesa en el arranque: en el [mapa de proceso](m1-mapa-de-proceso.md) pesa la técnica de calidad en el laboratorio y aquí pesa el técnico de ajuste junto a la línea [SUPUESTO: lo aprueba Calidad]

* El tiempo de máquina y el de caminata todavía no se miden [SUPUESTO: Jorge Ibarra]

## 3. Resumen de tiempos
| Concepto | Valor |
|---|---|
| Tiempo manual total (suma de la columna anterior) | 30 min |
| Tiempo disponible | 90 min |
| Ocupación (tiempo manual total ÷ tiempo disponible) | 33.3 % |
| ¿Cabe en el tiempo disponible? | Sí |

* Los otros 60 minutos del paso 2 son del montaje del molde, que esta hoja no estandariza [SUPUESTO: se confirma con Jorge Ibarra]

## 4. Cómo se sostiene
| Concepto | Valor |
|---|---|
| Quién entrena | Beto Ruiz y Ciro Lara entre ellos, con Jorge Ibarra como responsable |
| Quién verifica que se sigue y con qué frecuencia | Jorge Ibarra, una vez por semana en un arranque al azar |
| Qué se hace si el estándar no se puede cumplir | Se detiene el arranque y se avisa al supervisor |
| Cuándo se revisa el estándar | Cada tres meses, o antes si el plan de control marca una causa nueva |

## Supuestos pendientes de confirmar
* [ ] Los tiempos de cada paso son de una observación inventada y deben medirse con más arranques [SUPUESTO: Jorge Ibarra]
* [ ] Los otros 60 minutos del paso 2 son del montaje del molde [SUPUESTO: se confirma con Jorge Ibarra]
* [ ] Calidad aprueba que el técnico de ajuste pese en el arranque [SUPUESTO: lo aprueba Calidad]
* [ ] Medir el tiempo de máquina y el de caminata [SUPUESTO: Jorge Ibarra]
