# Plan de recolección de datos

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

| Métrica | Tipo (continua/discreta) | Definición operacional | Cómo se mide (instrumento) | Quién | Dónde | Frecuencia | Tamaño de muestra | Estratificación (turno, máquina, …) |
|---|---|---|---|---|---|---|---|---|
| Peso de la tapa (Y) | Continua | Peso en gramos de una tapa de la cavidad 1, después de 1 hora de enfriamiento | Balanza analítica BA-03, resolución 0.001 g | Técnico de ajuste del turno | Laboratorio de la línea 3 | Una pieza cada 3 horas (07:00, 10:00, 13:00, 16:00, 19:00) | Línea base: 50 piezas en 10 días, rotando M1, M2 y M3 (`datos/linea-base.csv`) | Fecha, hora, turno, máquina |
| Peso de la tapa por estrato (Y) | Continua | Igual que arriba | Balanza analítica BA-03 | Técnico de ajuste del turno | Laboratorio de la línea 3 | Cada 3 horas, una pieza por máquina | 20 piezas por máquina y turno, 120 en total (`datos/estratificado.csv`) | Turno (Matutino, Vespertino) y máquina (M1, M2, M3) |
| Temperatura del molde (X) | Continua | Temperatura de la placa fija del molde, medida al momento de tomar la pieza | Termopar de contacto TC-11, calibrado | Técnico de ajuste del turno | Máquina | Con cada pieza del estudio estratificado | Igual que el peso | Turno y máquina |
| Scrap por peso | Discreta | Piezas separadas como scrap por peso fuera de 11.60 a 12.40 g / piezas producidas | Registro de scrap del sistema de producción | Supervisor de la línea 3 | Sistema de producción | Mensual | Noviembre de 2025 a enero de 2026 | Mes |

Sistema de medición validado (MSA): [x] Sí, resultado: Gage R&R 2.33 % de la variación del estudio, ndc 60, ver `m2-analisis-measure.md`  [ ] Pendiente

## Estudio MSA

* Gage R&R cruzado y balanceado: 10 partes, 3 operadores (Ana, Beto, Ciro), 3 repeticiones, orden aleatorio (`datos/gage-rr.csv`)
* Las 10 partes se eligieron de la producción para cubrir el rango del proceso y la especificación: las lecturas van de 11.642 a 12.457 g
* Comando: `.venv/bin/python herramientas/sixsigma_stats.py resumen proyectos/ejemplo-dmaic/datos/gage-rr.csv --col Peso_g`
* Cada operador pesó sin ver las lecturas anteriores
