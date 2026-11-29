import argparse
import csv
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path


COLUMNAS = ("segmento", "vlan_id", "subred", "gateway")


@dataclass
class ResultadoFila:
    linea: int
    campos: dict[str, str] = field(default_factory=dict)
    red: IPv4Network | None = None
    errores: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)

    @property
    def etiqueta(self) -> str:
        etiqueta = f"Línea {self.linea}"
        if self.campos:
            etiqueta += f" | {self.campos['segmento'].strip()}"
        return etiqueta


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

    error, _ = revisar_gateway(red, gateway)
    return error


def revisar_gateway(red: IPv4Network, gateway: str) -> tuple[str | None, str | None]:
    """Devuelve el error de pertenencia y la advertencia de uso, si corresponde."""
    try:
        direccion = IPv4Address(gateway)
    except ValueError:
        return f"gateway IPv4 inválido ({gateway!r})", None

    if direccion not in red:
        return f"gateway {direccion} fuera de {red}", None
    if red.prefixlen < 31:
        if direccion == red.network_address:
            return None, f"el gateway {direccion} es la dirección de red de {red}"
        if direccion == red.broadcast_address:
            return None, f"el gateway {direccion} es la dirección de broadcast de {red}"
    return None, None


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

    error, advertencia = revisar_gateway(resultado.red, fila["gateway"])
    if error:
        resultado.errores.append(error)
    if advertencia:
        resultado.advertencias.append(advertencia)


def pares_superpuestos(filas: list[ResultadoFila]) -> Iterator[tuple[ResultadoFila, ResultadoFila]]:
    # Ordenar por dirección y luego por prefijo sitúa cada bloque antes de los que contiene.
    redes = sorted((fila for fila in filas if fila.red is not None), key=lambda fila: fila.red)
    activas = []
    for fila in redes:
        while activas and not activas[-1].red.overlaps(fila.red):
            activas.pop()
        for anterior in activas:
            yield anterior, fila
        activas.append(fila)


def leer_csv(ruta: Path) -> list[ResultadoFila]:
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
            resultado = ResultadoFila(lector.line_num)
            resultados.append(resultado)
            if len(campos) != len(cabecera):
                resultado.errores.append(f"se esperaban 4 campos y se encontraron {len(campos)}")
            else:
                resultado.campos = dict(zip(cabecera, campos))
                validar_fila({clave: valor.strip() for clave, valor in resultado.campos.items()}, resultado)
    return resultados

def validar_csv(ruta: Path, formato: str = "texto") -> int:
    filas = leer_csv(ruta)
    superpuestas = set()
    pares_json = []
    for primera, segunda in pares_superpuestos(filas):
        superpuestas.update((primera.linea, segunda.linea))
        if formato == "json":
            pares_json.append([primera.linea, segunda.linea])
        else:
            print(f"Superposición: {primera.etiqueta} ({primera.red})"
                  f" / {segunda.etiqueta} ({segunda.red})")

    for fila in filas:
        if fila.linea in superpuestas:
            fila.errores.append("subred superpuesta")
    total = len(filas)
    errores = sum(bool(fila.errores) for fila in filas)
    if formato == "json":
        print(json.dumps({
            "resumen": {"total": total, "ok": total - errores, "con_errores": errores,
                        "con_advertencias": sum(bool(fila.advertencias) for fila in filas)},
            "filas": [{"linea": fila.linea, "campos": fila.campos, "errores": fila.errores,
                       "advertencias": fila.advertencias} for fila in filas],
            "superposiciones": pares_json,
        }, indent=2))
    else:
        for fila in filas:
            estado = "ERROR: " + ", ".join(fila.errores) if fila.errores else "OK"
            if fila.advertencias:
                estado += " | ADVERTENCIA: " + ", ".join(fila.advertencias)
            print(f"{fila.etiqueta} | {estado}")
        print(f"Filas: {total} | OK: {total - errores} | Errores: {errores}")
    return 1 if errores else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida gateways, VLAN y superposiciones de un plan IPv4 en CSV.")
    parser.add_argument("csv", type=Path, help="ruta al plan en formato CSV")
    parser.add_argument("--formato", choices=("texto", "json"), default="texto",
                        help="formato del informe (por defecto: texto)")
    args = parser.parse_args()
    try:
        return validar_csv(args.csv, args.formato)
    except (OSError, ValueError, csv.Error) as error:
        if args.formato == "json":
            print(json.dumps({"error_entrada": str(error)}))
        print(f"Error de entrada: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
