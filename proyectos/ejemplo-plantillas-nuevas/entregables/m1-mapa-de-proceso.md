# Mapa de proceso por niveles

Proceso: inyección de la tapa TR-38, línea 3  Producto: tapa roscada de polipropileno  Unidad de análisis: una caja de 2 000 piezas  Fecha: 2026-02-13

Caso inventado para práctica. Empresa, personas y tiempos son ficticios. Es el mismo caso de [ejemplo-dmaic](../../ejemplo-dmaic/LEEME.md).

## Nivel 1: el proceso en un vistazo
* Es el [SIPOC del ejemplo](../../ejemplo-dmaic/entregables/d2-sipoc.md)
* Inicio: carga de resina en la tolva
* Fin: caja de tapas en el almacén de producto terminado
* Pasos:
  1. Secar y cargar la resina
  2. Montar el molde y ajustar parámetros
  3. Inyectar y sostener presión
  4. Enfriar y expulsar la pieza
  5. Pesar la muestra de la cavidad 1
  6. Separar el scrap y empacar

## Nivel 2: quién hace qué
| Carril (quién) | Paso | Entrada | Salida | Decisión o pregunta |
|---|---|---|---|---|
| Operador de la línea | 1. Secar y cargar la resina | Sacos de polipropileno | Resina seca en la tolva | ¿Pasó el tiempo de secado? |
| Técnico de ajuste | 2. Montar el molde y ajustar parámetros | Molde y hoja HA-L3-07 | Máquina ajustada | ¿Los parámetros son los de la hoja? |
| Máquina | 3. Inyectar y sostener presión | Resina seca y parámetros | Tapas en el molde | |
| Máquina | 4. Enfriar y expulsar la pieza | Tapas en el molde | Tapas expulsadas | |
| Técnica de calidad | 5. Pesar la muestra de la cavidad 1 | Tapa de la cavidad 1 | Peso registrado | ¿El peso está entre 11.60 y 12.40 g? Si no, avisa al técnico de ajuste |
| Operador de la línea | 6. Separar el scrap y empacar | Tapas y registro de peso | Cajas de 2 000 piezas | |

## Nivel 3: detalle con tiempos y esperas
Tiempos en minutos por caja de 2 000 piezas, de una observación inventada de la línea.

| # | Actividad | Responsable | Espera antes | Tiempo de proceso | Tipo | Posibles X | Cómo se mide |
|---|---|---|---|---|---|---|---|
| 1 | Secar y cargar la resina | Operador de la línea | 120 | 240 | NVA necesario | Índice de fluidez del lote de resina | Certificado del proveedor |
| 2 | Montar el molde y ajustar parámetros | Técnico de ajuste | 45 | 90 | NVA necesario | Presión de sostenimiento, temperatura del molde | Hoja HA-L3-07 |
| 3 | Inyectar y sostener presión | Máquina | 15 | 400 | VA | Arranques después de paro sin purga | Registro de la máquina |
| 4 | Enfriar y expulsar la pieza | Máquina | 0 | 80 | VA | Temperatura del molde | Termorregulador |
| 5 | Pesar la muestra de la cavidad 1 | Técnica de calidad | 60 | 20 | NVA necesario | Calibración de la balanza | Registro de laboratorio |
| 6 | Separar el scrap y empacar | Operador de la línea | 30 | 50 | NVA | Rechazo por peso | Registro de scrap |

* El paso 6 junta separar el scrap, que no agrega valor, y empacar, que es necesario. No se midieron por separado, así que la fila se clasifica como NVA. Se miden aparte antes de usar ese tiempo para decidir [SUPUESTO: Jorge Ibarra]

### Resumen de tiempos
| Concepto | Valor |
|---|---|
| Suma de las esperas | 270 min |
| Suma de los tiempos de proceso | 880 min |
| Tiempo total (esperas más proceso) | 1 150 min |
| Tiempo de valor agregado | 480 min |
| Porcentaje de valor agregado (valor agregado ÷ tiempo total) | 41.7 % |

* Una espera de 60 minutos antes de pesar deja la máquina produciendo sin saber si el peso está en especificación. Es el tramo donde está el problema, así que es el que se mide con más detalle en Measure

## Posibles X identificadas
| X | Paso | Por qué podría afectar a la Y | Cómo se va a verificar |
|---|---|---|---|
| Temperatura del molde | 4 | El peso depende de la temperatura | Regresión y ANOVA por máquina en Analyze |
| Presión de sostenimiento | 2 | El técnico la ajusta a su criterio | Prueba por turno en Analyze |
| Índice de fluidez del lote de resina | 1 | Cambia el llenado | Dato por lote, que hoy no se registra |
| Arranques después de paro sin purga | 3 | Deja resina vieja en el barril | Registro de arranques, que hoy no existe |

## Supuestos pendientes de confirmar
* [ ] Los tiempos son de una sola observación y se deben confirmar con más lotes [SUPUESTO: Jorge Ibarra]
* [ ] Medir por separado el tiempo de separar el scrap y el de empacar [SUPUESTO: Jorge Ibarra]
