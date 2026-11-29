# Validador de planes IP y VLAN

Una persona que prepara una red de laboratorio puede revisar su plan antes de configurarla. Por ejemplo, el plan ficticio de una biblioteca propone el gateway `192.0.2.192` para la subred `192.0.2.128/26`. Esa subred termina en `192.0.2.191`.

## Criterios de aceptación de la primera versión

1. **Gateway.** Para cada fila, comprobar que el gateway sea una dirección IPv4 y pertenezca a la subred indicada. Una subred debe usar CIDR con dirección de red y longitud de prefijo, como `192.0.2.0/26`. Informar la línea y el segmento en caso de error y continuar con la fila siguiente. El criterio de pertenencia incluye ambos extremos del bloque.
2. **Superposición.** Comparar cada par de filas con subredes válidas dentro de un mismo espacio de direcciones, incluso si sus VLAN difieren. Si comparten al menos una dirección, informar ambas filas una vez por par. Esto incluye redes idénticas y redes contenidas en otras. Dos bloques contiguos pasan la comprobación.
3. **VLAN.** Tras quitar espacios exteriores, aceptar únicamente dígitos decimales del 0 al 9 cuyo valor entero esté entre 1 y 4094 inclusive. Informar la fila y el valor cuando el campo esté vacío, tenga otro formato o quede fuera del rango.

## Ejecutar el validador

Desde esta carpeta, con Python 3.10 o posterior, ejecutar

```sh
python validador.py plan_ejemplo.csv
```

El CSV usa UTF-8 y coma como separador. Las cuatro columnas pueden aparecer en cualquier orden. El validador muestra cada par de subredes superpuestas e indica qué reglas falla cada fila. Una fila con varios hallazgos cuenta como un solo error en el resumen. El código de salida es 0 si todas las filas pasan, 1 si alguna falla y 2 si el archivo, la cabecera o la sintaxis del CSV impiden procesarlo.

En bloques con prefijo de /0 a /30, el validador avisa si el gateway coincide con la dirección de red o la de broadcast. Por ejemplo, `192.0.2.63` pertenece a `192.0.2.0/26` y es su broadcast. Una fila que solo tenga esta advertencia cuenta como OK. Los bloques /31 y /32 quedan exentos de estas dos advertencias.

## Obtener el informe JSON

```sh
python validador.py plan_ejemplo.csv --formato json
```

El informe sale por la salida estándar. `resumen` cuenta las filas totales, válidas, con errores y con advertencias. `filas` conserva el orden del CSV e incluye el número de línea, los campos originales, los errores y las advertencias. Si la cantidad de campos es incorrecta, la fila incluye el error y un objeto `campos` vacío. En registros de varias líneas se indica la última línea del registro.

`superposiciones` contiene pares de números de línea. En el ejemplo, `[[2, 7]]` identifica un único cruce entre Aula y Robótica. Ambos formatos usan los mismos códigos de salida. Si falla la lectura del archivo, el modo JSON devuelve `error_entrada` y código 2.

## Revisar un plan con Codex

Al trabajar desde la carpeta del proyecto, puedes pedir «Usa `$revisar-plan-ip-vlan` para revisar `plan_ejemplo.csv` y explicar qué corregir». La [skill de revisión](.agents/skills/revisar-plan-ip-vlan/SKILL.md) ejecuta el validador y usa su informe para explicar cada hallazgo.

## Resultados esperados del ejemplo

| Línea | Segmento | Resultado | Motivo |
|---|---|---|---|
| 2 | Aula | ERROR | Superposición con Robótica (línea 7) |
| 3 | Taller | OK | Ninguno. Su subred empieza justo después de Aula |
| 4 | Biblioteca | ERROR | Gateway fuera de su subred |
| 5 | Archivo | ERROR | VLAN 0 fuera de rango |
| 6 | Patio | ERROR | VLAN 4095 fuera de rango |
| 7 | Robótica | ERROR | Mismo par de superposición con Aula (línea 2) |

El ejemplo termina con `Filas: 6 | OK: 1 | Errores: 5` y código 1.

## Repetir las pruebas

Desde esta carpeta, ejecutar con la biblioteca estándar de Python

```sh
python -m unittest -v
```
