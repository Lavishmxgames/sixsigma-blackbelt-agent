# Ishikawa y priorización de causas

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

Efecto: peso de la tapa TR-38 fuera de 11.60 a 12.40 g (sobre todo pesado, con rebaba).

Lluvia de causas con el equipo el 2026-03-02, agrupada en 6M.

## Diagrama de causa y efecto (6M)

| Categoría | Causas potenciales |
|---|---|
| Máquina | Termorregulador del molde de M3 no sostiene el setpoint; desgaste del husillo; válvula check con fuga |
| Método | El turno vespertino ajusta la presión de sostenimiento a su criterio; hoja de ajuste HA-L3-07 sin ventana de temperatura de molde; arranques después de paro sin purga |
| Material | Variación del índice de fluidez entre lotes de resina; humedad de la resina |
| Mano de obra | Rotación de técnicos de ajuste; entrenamiento desigual entre turnos |
| Medición | Pesaje antes de que la pieza enfríe (descartado: el MSA es aceptable y la definición operacional fija 1 hora) |
| Medio ambiente | Temperatura de la nave en la tarde; humedad ambiente |

## Priorización (matriz causa y efecto)

La matriz completa está en `a1-matriz-causa-efecto.csv`. Pesos de las salidas: peso de la tapa 10, rebaba 7, llenado incompleto 7. Escala de relación 0, 1, 3, 9.

| Entrada (X) | Total ponderado | Se verifica en Analyze |
|---|---|---|
| Temperatura del molde (termorregulador M3) | 216 | Sí, ANOVA por máquina y regresión |
| Ajuste de presión del turno vespertino | 174 | Sí |
| Índice de fluidez del lote de resina | 132 | No en este proyecto, pasa a pendientes |
| Arranques después de paro sin purga | 114 | No en este proyecto, pasa a pendientes |
| Temperatura de la nave | 30 | No |
| Rotación de técnicos | 24 | No |
