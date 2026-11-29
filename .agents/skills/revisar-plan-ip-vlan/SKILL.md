---
name: revisar-plan-ip-vlan
description: Revisa un CSV de planificación IPv4 y VLAN con el validador de este proyecto. Úsala cuando se pida diagnosticar un plan o explicar qué filas corregir.
---

Desde la carpeta que contiene `validador.py`, ejecuta el informe sobre el CSV indicado. Conserva la ruta del usuario al cambiar de carpeta.

```sh
python validador.py "ruta/al/plan.csv" --formato json
```

Lee el JSON de la salida estándar. Con código 2, explica el problema de entrada. Con códigos 0 y 1, usa `resumen` para indicar cuántas filas tienen errores o advertencias. En cada hallazgo, cita la línea y, cuando estén disponibles, el segmento y el valor original de `campos`. Para una fila incompleta, explica el error de estructura.

Para cada par de `superposiciones`, relaciona los números de línea con sus filas y muestra ambos bloques juntos una sola vez. Presenta las advertencias de gateway como observaciones de uso. Si propones una corrección que depende de conocer qué dirección está libre o a qué segmento pertenece un bloque, indica qué dato hace falta para decidirla.
