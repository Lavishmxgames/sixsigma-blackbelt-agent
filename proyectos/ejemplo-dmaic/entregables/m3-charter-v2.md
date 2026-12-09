# Project Charter (versión 2, actualizado en Measure)

Caso inventado para práctica. Empresa, personas y datos son ficticios.

| Campo | Contenido |
|---|---|
| Nombre del proyecto | Reducir el scrap por peso de la tapa TR-38 en la línea 3 de inyección |
| Green Belt | Laura Méndez, ingeniera de procesos |
| Champion / Sponsor | Roberto Salas, gerente de producción |
| Dueño del proceso | Jorge Ibarra, supervisor de la línea 3 |
| Metodología | DMAIC |
| Fecha de inicio | 2026-01-19 |

## Cambios respecto a la versión 1

* Se agregan la línea base medida y la meta cuantificada
* Se agrega el cálculo del beneficio

## Enunciado del problema

De noviembre de 2025 a enero de 2026 la línea 3 de inyección (máquinas M1, M2 y M3) rechazó 5 520 de 138 000 tapas roscadas TR-38 por peso fuera de especificación (12.00 ± 0.40 g). Las piezas pesadas presentan rebaba y las ligeras llenado incompleto.

## Métrica principal (Y)

* Definición operacional: peso de una tapa de la cavidad 1, pesada en la balanza analítica BA-03 del laboratorio de la línea 3, después de 1 hora de enfriamiento
* Unidad / fórmula: gramos, con 3 decimales; especificación LIE 11.60 g, LSE 12.40 g
* Métrica secundaria: scrap por peso = piezas rechazadas por peso / piezas producidas
* Línea base (valor y periodo):
  * Peso: media 12.1086 g, Ppk 0.5882, 50 piezas del 2 al 11 de febrero de 2026 (`m2-analisis-measure.md`)
  * Scrap por peso: 4.0 %, DPMO 40 000, nivel sigma 3.25 a corto plazo, noviembre de 2025 a enero de 2026

## Meta (SMART)

Llevar el Ppk del peso de la tapa TR-38 de 0.5882 a 1.33 o más y el scrap por peso de 4.0 % a 0.5 % o menos en la línea 3, para el 31 de julio de 2026.

## Caso de negocio

* Cada tapa rechazada cuesta 4.20 MXN entre resina, energía y tiempo de máquina [SUPUESTO: costo estándar de Finanzas por confirmar]
* Volumen anual planeado de la tapa TR-38: 550 000 piezas [SUPUESTO: plan de producción 2026]
* Beneficio estimado = (scrap de línea base menos scrap meta) × volumen anual × costo por pieza = (4.0 % menos 0.5 %) × 550 000 × 4.20 MXN = 80 850 MXN al año
* La línea de llenado del cliente reportó 3 quejas por tapas que no sellan en el último trimestre

## Alcance

* Dentro: línea 3, máquinas M1, M2 y M3, tapa TR-38, desde la carga de resina hasta el empaque
* Fuera: otras líneas y productos, el diseño del molde, la compra de máquinas nuevas

## Equipo

| Nombre | Rol | % dedicación |
|---|---|---|
| Laura Méndez | Green Belt, líder | 30 % |
| Jorge Ibarra | Supervisor de la línea 3 | 10 % |
| Ana Torres | Técnica de calidad (laboratorio) | 10 % |
| Beto Ruiz | Técnico de ajuste, turno matutino | 10 % |
| Ciro Lara | Técnico de ajuste, turno vespertino | 10 % |
| Paola Núñez | Mantenimiento (moldes y termorreguladores) | 10 % |

## Cronograma de tollgates

| Fase | Fecha planeada | Fecha real |
|---|---|---|
| Define | 2026-01-30 | 2026-01-30 |
| Measure | 2026-02-27 | 2026-02-27 |
| Analyze | 2026-04-10 | |
| Improve / Design | 2026-06-05 | |
| Control / Verify | 2026-07-31 | |

## Firmas

Champion: Roberto Salas  Green Belt: Laura Méndez  Fecha: 2026-02-27
