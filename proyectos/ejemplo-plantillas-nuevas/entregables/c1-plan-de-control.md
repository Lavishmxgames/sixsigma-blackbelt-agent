# Plan de control

Proceso: inyección de la tapa TR-38, línea 3  Dueño del proceso: Jorge Ibarra  Fecha: 2026-07-24

Caso inventado para práctica. Los límites de la carta salen de `datos/control.csv` con el comando `carta-imr` (ver [c3-reporte-final.md](c3-reporte-final.md), sección 9). La solución que se controla se probó en [i1-plan-de-piloto.md](i1-plan-de-piloto.md).

| Paso | Característica (X o Y) | Especificación / meta | Método de medición | Tamaño y frecuencia de muestra | Método de control (carta, poka-yoke, checklist) | Responsable | Plan de reacción |
|---|---|---|---|---|---|---|---|
| 5. Pesar la muestra | Peso de la tapa (Y) | 12.00 ± 0.40 g | Balanza analítica BA-03, pieza de la cavidad 1 tras 1 hora de enfriamiento | 1 pieza cada 3 horas, rotando M1, M2 y M3 | Carta I-MR con LC 12.0185 g, LCS 12.2333 g, LCI 11.8038 g | Técnico de ajuste del turno | Si un punto sale de los límites: detener la máquina, separar la producción desde la última muestra buena, avisar al supervisor y revisar la temperatura del molde |
| 2. Ajustar parámetros | Temperatura del molde (X) | 58 a 62 °C | Pantalla del termorregulador y termopar TC-11 una vez por turno | Continua en pantalla; 1 lectura de termopar por turno y máquina | Alarma y paro automático fuera de 58 a 62 °C (poka-yoke) | Técnico de ajuste del turno | La máquina se detiene sola; mantenimiento revisa el termorregulador antes de rearrancar y se registra en la bitácora |
| 2. Ajustar parámetros | Calibración del termorregulador (X) | Error menor a 1 °C contra el termopar patrón | Comparación con termopar patrón | Trimestral, cada máquina | Programa de mantenimiento preventivo | Paola Núñez | Si el error es mayor a 1 °C: recalibrar o reemplazar el sensor antes de seguir produciendo |
| 3. Inyectar y sostener presión | Presión de sostenimiento (X) | Valor de la hoja HA-L3-07 rev. C | Pantalla de la máquina | Al inicio de cada turno | Bloqueo con clave y checklist de arranque | Supervisor del turno | Si no coincide: regresar al valor de la hoja y avisar al supervisor |
| 6. Separar el scrap | Scrap por peso (Y secundaria) | 0.5 % o menos | Registro de scrap del sistema de producción | Mensual | Revisión mensual en la junta de calidad | Jorge Ibarra | Si supera 0.5 %: análisis de causa con el equipo en la semana siguiente |

## Documentos actualizados
* Hoja de ajuste HA-L3-07 revisión C: ventana de temperatura de molde de 58 a 62 °C y presión de sostenimiento fija
* Instrucción de trabajo IT-L3-12: pesaje de la muestra y llenado de la carta I-MR
* Programa de mantenimiento preventivo: calibración trimestral de los termorreguladores

## Entrenamiento
| Persona | Tema | Fecha |
|---|---|---|
| Técnicos del turno vespertino (S2) | Presión de sostenimiento de la hoja HA-L3-07 y bloqueo con clave | 2026-06-19 |
| Beto Ruiz y Ciro Lara | Hoja HA-L3-07 rev. C y carta I-MR | 2026-06-22 |
| Técnicos de ajuste de ambos turnos (6 personas) | Hoja HA-L3-07 rev. C, alarma de temperatura y carta I-MR | 2026-06-23 a 2026-06-26 |
| Paola Núñez y equipo de mantenimiento | Calibración del termorregulador nuevo | 2026-06-15 |
