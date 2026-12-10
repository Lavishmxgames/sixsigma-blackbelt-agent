# Plan de piloto y de implementación

Proyecto: scrap por peso de la tapa TR-38, línea 3  Green Belt: Laura Méndez  Champion: Roberto Salas  Dueño del proceso: Jorge Ibarra  Fecha: 2026-05-04

Caso inventado para práctica. Todo número estadístico salió de `herramientas/sixsigma_stats.py`; el comando va junto al resultado. Comandos desde la raíz del repositorio.

## 1. Qué se prueba
* Solución: S1, reemplazar el termorregulador de M3, calibrar el sensor de retorno y fijar una ventana de temperatura de molde de 58 a 62 °C con alarma
* Causa raíz verificada que ataca (de Analyze): temperatura del molde de M3 fuera del setpoint, que sube el peso (ver [análisis de Analyze del ejemplo](../../ejemplo-dmaic/entregables/a2-analisis-analyze.md))
* Qué cambia respecto del proceso actual: el equipo de control de temperatura de M3 y su setpoint de 60 °C

## 2. Dónde y cuándo
* Dónde: línea 3, máquina M3, molde de 4 cavidades, ambos turnos (muestras de 07:00 a 19:00)
* Fecha de inicio y de fin: Antes del 4 al 9 de mayo de 2026; Después del 18 al 23 de mayo de 2026
* Qué se mantiene igual que en la línea base: mismo molde, mismo lote de resina, mismos técnicos y la misma balanza BA-03 en ambas etapas

## 3. Cuántos datos
* Prueba que se usará al final: `t2` (piezas distintas antes y después)
* Diferencia mínima que importa detectar (la define el negocio): 0.10 g, un cuarto de la tolerancia de 0.40 g
* Desviación estándar estimada y de dónde sale: 0.07 g, la de las piezas de M3 en estado Antes
* Comando:

```bash
.venv/bin/python herramientas/sixsigma_stats.py tamano-muestra --prueba t2 --diferencia 0.1 --sigma 0.07
```

* Resultado del script: 9 por grupo, potencia lograda 0.8118
* Tamaño de muestra resultante: 30 por grupo. Se toman 30 porque la medición es barata y con 30 también se puede trazar una carta I-MR y calcular la capacidad

## 4. Cómo se mide
* Métrica (Y) y su definición operacional, la misma de la línea base: peso de una tapa de la cavidad 1 en la balanza BA-03, después de 1 hora de enfriamiento, en gramos con 3 decimales
* Instrumento y sistema de medición validado (MSA): balanza BA-03, Gage R&R de 2.33 % de la variación del estudio y 4.63 % de la tolerancia, ndc 60 (`datos/gage-rr.csv`)
* Quién mide y con qué frecuencia: Ana Torres, 1 pieza cada 3 horas
* Dónde se guardan los datos: `proyectos/ejemplo-plantillas-nuevas/datos/`

## 5. Criterio de éxito en números
* Línea base: media 12.1086 g, Ppk 0.5882 (2 al 11 de febrero de 2026, `datos/linea-base.csv`)
* La mejora se declara si la media de la Y queda dentro de 11.6 a 12.4 g y el Ppk llega a 1.33 o más
* Y la prueba estadística da p < 0.05 (α)

## 6. Riesgos
| Riesgo | Efecto | Prevención | Responsable |
|---|---|---|---|
| El termorregulador nuevo llega con error de calibración | El resultado del piloto no representa el cambio | Calibrar contra el termopar patrón antes de empezar | Paola Núñez |
| Cambia el lote de resina entre Antes y Después | La diferencia se confunde con el material | Reservar el mismo lote para las dos etapas | Jorge Ibarra |
| Un paro de M3 a mitad del piloto | Faltan datos o se mezclan arranques | Anotar el paro y repetir las piezas del día | Ana Torres |

Si el riesgo es alto, evalúalo con `fmea.csv` antes de empezar: aquí se usó el [FMEA de la solución](../../ejemplo-dmaic/entregables/i2-fmea-solucion.csv).

## 7. Plan de regreso
* Qué señal hace detener el piloto: peso fuera de 11.6 a 12.4 g en 2 piezas seguidas o temperatura de molde fuera de 58 a 62 °C con la alarma activa
* Cómo se vuelve al proceso anterior y quién lo decide: Paola Núñez reinstala el termorregulador original; lo decide Jorge Ibarra

## 8. Análisis al terminar
Datos: `datos/piloto-antes-despues.csv` (30 piezas por etapa) y `datos/piloto-despues.csv` (solo Después).

```bash
.venv/bin/python herramientas/sixsigma_stats.py prueba-t proyectos/ejemplo-plantillas-nuevas/datos/piloto-antes-despues.csv --col Peso_g --grupo Etapa
```

| Etapa | n | Media (g) | Desv. est. (g) |
|---|---|---|---|
| Antes | 30 | 12.1784 | 0.0709 |
| Después | 30 | 11.9969 | 0.0708 |

* Diferencia de medias (Antes menos Después): 0.1815 g; t = 9.9225; p = 4.139e-14 (el campo `p` sale 0.0 por el redondeo a 6 decimales; el valor exacto está en `decision`)
* Normalidad: los dos grupos salen normales; Levene p = 0.9781 y Mann-Whitney p = 4.611e-10 confirman

```bash
.venv/bin/python herramientas/sixsigma_stats.py carta-imr proyectos/ejemplo-plantillas-nuevas/datos/piloto-despues.csv --col Peso_g
.venv/bin/python herramientas/sixsigma_stats.py capacidad proyectos/ejemplo-plantillas-nuevas/datos/piloto-despues.csv --col Peso_g --lie 11.6 --lse 12.4
```

* Carta I: LC 11.9969, LCS 12.221, LCI 11.7727; proceso estable, sin señales
* Capacidad después: Cp 1.7846, Cpk 1.7706, Pp 1.8831, Ppk 1.8683; ppm esperado 0.0
* Contra el criterio de la sección 5: la media (11.9969 g) está dentro de especificación, el Ppk (1.8683) supera 1.33 y p < 0.05: el piloto cumple
* Lo práctico: el peso bajó 0.1815 g, casi el doble de la diferencia mínima de 0.10 g, y la media quedó a 0.0031 g del nominal
* Límite: son 30 piezas en una sola máquina. La capacidad de toda la línea se confirma en Control, ver [c3-reporte-final.md](c3-reporte-final.md)

## 9. Implementación
| Actividad | Responsable | Fecha | Estado |
|---|---|---|---|
| Actualizar la hoja HA-L3-07 a la revisión C con la ventana de 58 a 62 °C | Laura Méndez | 2026-06-05 | Hecho |
| Reemplazar y calibrar los termorreguladores de M1 y M2 | Paola Núñez | 2026-06-12 | Hecho |
| Configurar la alarma y el paro por temperatura fuera de ventana | Paola Núñez | 2026-06-19 | Hecho |
| Capacitar al turno vespertino y bloquear con clave la presión de sostenimiento | Jorge Ibarra | 2026-06-19 | Hecho |

### Capacitación
| Persona o rol | Tema | Fecha |
|---|---|---|
| Técnicos del turno vespertino (S2) | Presión de sostenimiento de la hoja HA-L3-07 y bloqueo con clave | 2026-06-19 |
| Beto Ruiz y Ciro Lara | Hoja HA-L3-07 rev. C y carta I-MR | 2026-06-22 |
| Técnicos de ajuste de ambos turnos (6 personas) | Hoja HA-L3-07 rev. C, alarma de temperatura y carta I-MR | 2026-06-23 a 2026-06-26 |

### Comunicación
* A quién se informa, qué, cuándo y por qué medio: ver [d2-raci-comunicacion.md](d2-raci-comunicacion.md)
