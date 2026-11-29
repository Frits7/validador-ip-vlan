import argparse
import csv
import sys
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path


COLUMNAS = ("segmento", "vlan_id", "subred", "gateway")


@dataclass
class ResultadoFila:
    etiqueta: str
    red: IPv4Network | None = None
    errores: list[str] = field(default_factory=list)
    superpuesta: bool = False


def leer_subred(subred: str) -> IPv4Network:
    prefijo = subred.partition("/")[2]
    if not (prefijo.isascii() and prefijo.isdecimal()):
        raise ValueError
    return IPv4Network(subred, strict=True)


def error_gateway(subred: str | IPv4Network, gateway: str) -> str | None:
    try:
        red = leer_subred(subred) if isinstance(subred, str) else subred
    except ValueError:
        return f"subred IPv4 CIDR inválida ({subred!r})"

    try:
        direccion = IPv4Address(gateway)
    except ValueError:
        return f"gateway IPv4 inválido ({gateway!r})"

    if direccion not in red:
        return f"gateway {direccion} fuera de {red}"
    return None


def validar_fila(fila: dict[str, str], resultado: ResultadoFila) -> None:
    vlan = fila["vlan_id"]
    digitos = vlan.lstrip("0")
    if not (vlan.isascii() and vlan.isdecimal() and 1 <= len(digitos) <= 4
            and int(digitos) <= 4094):
        resultado.errores.append(f"VLAN inválida ({vlan!r}), se espera un entero de 1 a 4094")

    try:
        resultado.red = leer_subred(fila["subred"])
    except ValueError:
        resultado.errores.append(f"subred IPv4 CIDR inválida ({fila['subred']!r})")
        return

    error = error_gateway(resultado.red, fila["gateway"])
    if error:
        resultado.errores.append(error)


def informar_superposiciones(filas: list[ResultadoFila]) -> None:
    # Ordenar por dirección y luego por prefijo sitúa cada bloque antes de los que contiene.
    redes = sorted((fila for fila in filas if fila.red is not None), key=lambda fila: fila.red)
    activas = []
    for fila in redes:
        while activas and not activas[-1].red.overlaps(fila.red):
            activas.pop()
        for anterior in activas:
            anterior.superpuesta = fila.superpuesta = True
            print(f"Superposición: {anterior.etiqueta} ({anterior.red})"
                  f" / {fila.etiqueta} ({fila.red})")
        activas.append(fila)


def validar_csv(ruta: Path) -> int:
    resultados = []
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.reader(archivo, strict=True)
        cabecera = [campo.strip() for campo in next(lector, [])]
        if sorted(cabecera) != sorted(COLUMNAS):
            raise ValueError("la cabecera debe contener una vez cada columna: "
                             + ", ".join(COLUMNAS))

        for campos in lector:
            if not campos:
                continue
            resultado = ResultadoFila(f"Línea {lector.line_num}")
            resultados.append(resultado)
            if len(campos) != len(cabecera):
                resultado.errores.append(f"se esperaban 4 campos y se encontraron {len(campos)}")
            else:
                fila = dict(zip(cabecera, (campo.strip() for campo in campos)))
                resultado.etiqueta += f" | {fila['segmento']}"
                validar_fila(fila, resultado)

    informar_superposiciones(resultados)
    errores = 0
    for resultado in resultados:
        if resultado.superpuesta:
            resultado.errores.append("subred superpuesta")
        if resultado.errores:
            errores += 1
            print(f"{resultado.etiqueta} | ERROR: {', '.join(resultado.errores)}")
        else:
            print(f"{resultado.etiqueta} | OK")

    total = len(resultados)
    print(f"Filas: {total} | OK: {total - errores} | Errores: {errores}")
    return 1 if errores else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida gateways, VLAN y superposiciones de un plan IPv4 en CSV.")
    parser.add_argument("csv", type=Path, help="ruta al plan en formato CSV")
    try:
        return validar_csv(parser.parse_args().csv)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error de entrada: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
