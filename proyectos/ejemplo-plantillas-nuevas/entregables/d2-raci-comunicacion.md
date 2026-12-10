# RACI y plan de comunicación

Proyecto: scrap por peso de la tapa TR-38, línea 3  Green Belt: Laura Méndez  Fecha: 2026-01-30

Caso inventado para práctica. Los roles son los de la tabla de equipo de [d1-charter.md](d1-charter.md): Champion, Roberto Salas; Dueño del proceso, Jorge Ibarra; Black Belt, Elena Ríos; Finanzas, Marta Gil; Operación, los técnicos de ajuste y el laboratorio.

## Matriz RACI
* R (hace): quien ejecuta la actividad
* A (responde): quien responde por el resultado. Una sola A por actividad
* C (se consulta): a quien se le pide opinión antes de decidir
* I (se informa): a quien se avisa después

| Actividad | Green Belt | Champion | Dueño del proceso | Black Belt | Finanzas | Operación |
|---|---|---|---|---|---|---|
| Aprobar el charter | R | A | C | C | I | I |
| Recolectar datos de la línea base | R | I | A | C | | R |
| Validar el sistema de medición (Gage R&R) | R | I | C | A | | R |
| Aprobar el plan de piloto | R | I | A | C | | C |
| Correr el piloto en M3 | C | I | A | I | | R |
| Analizar los datos del piloto | R | I | I | A | | |
| Instalar y calibrar los termorreguladores | C | I | A | I | | R |
| Aprobar el plan de control | R | C | A | C | | C |
| Validar el ahorro | C | I | I | I | A, R | |
| Entregar el proceso al dueño | R | A | C | I | I | I |

Revisión: cada fila tiene exactamente una A y al menos una R, y nadie tiene R en todo. Se comprueba en `tests/test_ejemplo_plantillas_nuevas.py`.

## Plan de comunicación
| A quién | Qué | Frecuencia | Medio | Quién la envía |
|---|---|---|---|---|
| Champion | Avance y bloqueos | Cada semana | Correo corto | Green Belt |
| Operación | Cambios que afectan su turno | Antes de cada piloto | Reunión de arranque | Dueño del proceso |
| Finanzas | Supuestos del ahorro y avance del cálculo | En Improve y en Control | Reunión de 30 minutos | Green Belt |
| Black Belt | Resultados de cada fase para el tollgate | Al cerrar cada fase | Reporte de la fase | Green Belt |
| Cliente (línea de llenado) | Estado de las quejas por tapas que no sellan | Al cerrar Control | Correo | Champion |
