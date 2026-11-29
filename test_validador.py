import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


CARPETA = Path(__file__).resolve().parent
CABECERA = "segmento,vlan_id,subred,gateway\n"


def ejecutar(ruta):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(CARPETA / "validador.py"), str(ruta)],
        capture_output=True, encoding="utf-8",
    )


class PruebasPlan(unittest.TestCase):
    def ejecutar_csv(self, contenido):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "plan.csv"
            ruta.write_text(contenido, encoding="utf-8-sig")
            return ejecutar(ruta)

    def test_plan_de_ejemplo(self):
        salida = ejecutar(CARPETA / "plan_ejemplo.csv")
        self.assertEqual(salida.returncode, 1)
        self.assertIn("Filas: 6 | OK: 1 | Errores: 5", salida.stdout)
        self.assertIn("Línea 3 | Taller | OK", salida.stdout)
        self.assertIn("gateway 192.0.2.192 fuera de 192.0.2.128/26", salida.stdout)
        self.assertEqual(salida.stdout.count("Superposición:"), 1)

    def test_vlan(self):
        for valor in ("", "-1", "+1", "1.5", "１２", "0", "4095", "9" * 5000):
            with self.subTest(valor=valor[:10]):
                salida = self.ejecutar_csv(CABECERA + f"Sala,{valor},192.0.2.0/24,192.0.2.1\n")
                self.assertEqual(salida.returncode, 1)
                self.assertIn("VLAN inválida", salida.stdout)

    def test_limites_y_redes_contiguas(self):
        salida = self.ejecutar_csv(
            "vlan_id,gateway,subred,segmento\n"
            " 001 ,192.0.2.0,192.0.2.0/25,A\n"
            "4094,192.0.2.255,192.0.2.128/25,B\n"
        )
        self.assertEqual(salida.returncode, 0)
        self.assertIn("Filas: 2 | OK: 2 | Errores: 0", salida.stdout)

    def test_redes_identicas_contenidas_y_errores_simultaneos(self):
        salida = self.ejecutar_csv(
            CABECERA
            + "A,1,192.0.2.0/26,192.0.2.1\n"
            + "B,2,192.0.2.64/26,192.0.2.65\n"
            + "C,0,192.0.2.0/24,198.51.100.1\n"
            + "D,3,192.0.2.0/26,192.0.2.1\n"
        )
        self.assertEqual(salida.returncode, 1)
        pares = [linea for linea in salida.stdout.splitlines() if linea.startswith("Superposición:")]
        self.assertEqual(len(pares), 4)
        for a, b in (("A", "C"), ("A", "D"), ("B", "C"), ("C", "D")):
            self.assertTrue(any(f"| {a} (" in par and f"| {b} (" in par for par in pares))
        fila_c = next(linea for linea in salida.stdout.splitlines() if linea.startswith("Línea 4"))
        for error in ("VLAN inválida", "fuera de", "subred superpuesta"):
            self.assertIn(error, fila_c)
        self.assertIn("Filas: 4 | OK: 0 | Errores: 4", salida.stdout)

    def test_fila_invalida_permite_seguir(self):
        salida = self.ejecutar_csv(
            CABECERA + "A,0,192.0.2.1/24,192.0.2.1\nB,10,192.0.2.0/24,192.0.2.1\n"
        )
        self.assertEqual(salida.returncode, 1)
        self.assertIn("subred IPv4 CIDR inválida", salida.stdout)
        self.assertIn("VLAN inválida", salida.stdout)
        self.assertIn("Línea 3 | B | OK", salida.stdout)

    def test_cabecera_incompleta(self):
        salida = self.ejecutar_csv("segmento,subred\n")
        self.assertEqual(salida.returncode, 2)
        self.assertIn("cabecera", salida.stderr)
