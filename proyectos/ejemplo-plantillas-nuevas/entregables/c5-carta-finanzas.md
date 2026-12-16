# Carta de Finanzas

Proyecto: scrap por peso de la tapa TR-38, línea 3  Fecha de la carta: 2026-08-14

Caso inventado para práctica. Empresa, personas, datos y costos son ficticios. Las cifras salen de `herramientas/sixsigma_stats.py` sobre los datos de la carpeta y del [cálculo de ahorros](c2-calculo-ahorros.md). Este caso no cumple dos mínimos del programa, y la carta de abajo lo dice en la sección 3: no se enviaría tal cual.

## 1. Datos que debe llevar la carta
| Dato | Contenido | De dónde sale |
|---|---|---|
| Nombre del candidato | Laura Méndez | [d1-charter.md](d1-charter.md) |
| Título del proyecto | Reducir el scrap por peso de la tapa TR-38 en la línea 3 de inyección | [d1-charter.md](d1-charter.md) |
| Beneficio anualizado (pesos o dólares) | 91 245 MXN | Ahorro duro anual de [c2-calculo-ahorros.md](c2-calculo-ahorros.md) |
| Cómo se calculó el beneficio | (4.0 % menos 0.05 %) × 550 000 piezas × 4.20 MXN, proyectado a 12 meses desde julio de 2026. Supuestos confirmados por Finanzas el 2026-08-10 | Secciones Ahorro duro, Supuestos y Firma de Finanzas de [c2-calculo-ahorros.md](c2-calculo-ahorros.md) |
| Fecha de inicio y de término del proyecto | 2026-01-19 al 2026-08-14 | [d1-charter.md](d1-charter.md) y [c4-acta-cierre-entrega.md](c4-acta-cierre-entrega.md) |
| Nivel sigma, Cp, Cpk y DPMO iniciales | Scrap: DPMO 40 000, nivel sigma 3.25. Peso: Cp 0.8035, Cpk 0.5853 | `sigma` y `capacidad` sobre `datos/linea-base.csv` |
| Nivel sigma, Cp, Cpk y DPMO finales | Scrap: DPMO 500, nivel sigma 4.79. Peso: Cp 1.8631, Cpk 1.7768 | `sigma` y `capacidad` sobre `datos/control.csv` |
| Meses en que el proceso estuvo bajo control | Julio de 2026. El peso se midió del 6 al 11 de julio | [c1-plan-de-control.md](c1-plan-de-control.md) |
| Quien firma | Marta Gil, Contraloría de planta | [c2-calculo-ahorros.md](c2-calculo-ahorros.md) |
| Fecha de la firma | 2026-08-14 | |

## 2. Texto de la carta
Coordinador académico del programa en Lean Six Sigma, Instituto Tecnológico y de Estudios Superiores de Monterrey.

Por este medio hacemos constar que Laura Méndez realizó en esta empresa el proyecto "Reducir el scrap por peso de la tapa TR-38 en la línea 3 de inyección", el cual dio como beneficio 91 245 MXN al año.

También avalamos que toda la información con relación a este proyecto es cierta.

* Fecha de inicio y término del proyecto: 2026-01-19 al 2026-08-14
* Nivel sigma, Cp, Cpk y DPMO
  * Inicial: scrap con nivel sigma 3.25 y DPMO 40 000; peso con Cp 0.8035 y Cpk 0.5853
  * Final: scrap con nivel sigma 4.79 y DPMO 500; peso con Cp 1.8631 y Cpk 1.7768
* Meses en los que el proceso ha estado bajo control (por lo menos cuatro): julio de 2026

Atentamente.

Firma del Contralor de Finanzas: M. Gil (firma de ejemplo)

## 3. Antes de pedir la firma
* [x] El beneficio es igual al ahorro duro anual de [c2-calculo-ahorros.md](c2-calculo-ahorros.md), y Finanzas firmó ese cálculo el 2026-08-10
* [ ] El beneficio llega al mínimo del programa: 91 245 MXN es menos que los $250,000 pesos anuales de un Green Belt
* [x] Las cifras iniciales y finales salen de `herramientas/sixsigma_stats.py` y coinciden con el reporte final. La carta usa Cp y Cpk de corto plazo (0.8035 y 0.5853 antes, 1.8631 y 1.7768 después). El [reporte final](c3-reporte-final.md) usa Ppk de largo plazo (0.5882 antes y 1.7038 después), y no se mezclan
* [ ] Los meses bajo control son al menos cuatro: hay datos de un solo mes
* [x] Va en papel membretado, con los datos de quien firma y la fecha de la firma (de ejemplo)
* [x] El proyecto completo está en español

## Supuestos pendientes de confirmar
* [ ] Con el mínimo del programa sin cumplir, el caso sirve para ver el formato y no para pedir el certificado
