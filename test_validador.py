import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


CARPETA = Path(__file__).resolve().parent
CABECERA = "segmento,vlan_id,subred,gateway\n"


def ejecutar(ruta, *opciones):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(CARPETA / "validador.py"), str(ruta), *opciones],
        capture_output=True, encoding="utf-8",
    )


class PruebasPlan(unittest.TestCase):
    def ejecutar_csv(self, contenido, *opciones):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "plan.csv"
            ruta.write_text(contenido, encoding="utf-8-sig")
            return ejecutar(ruta, *opciones)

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

    def test_informe_json_del_ejemplo(self):
        salida = ejecutar(CARPETA / "plan_ejemplo.csv", "--formato", "json")
        self.assertEqual(salida.returncode, 1)
        informe = json.loads(salida.stdout)
        self.assertEqual(informe["resumen"], {"total": 6, "ok": 1, "con_errores": 5, "con_advertencias": 0})
        self.assertEqual(informe["superposiciones"], [[2, 7]])
        self.assertEqual([f["linea"] for f in informe["filas"] if f["errores"]], [2, 4, 5, 6, 7])
        self.assertEqual(informe["filas"][-1]["campos"]["segmento"], "Robótica")

    def test_advertencias_y_excepciones_31_32(self):
        contenido = (CABECERA
                     + "Red,10,192.0.2.0/26,192.0.2.0\n"
                     + "Difusión, 020 ,192.0.2.64/26,192.0.2.127\n"
                     + "Enlace A,30,192.0.2.128/31,192.0.2.128\n"
                     + "Enlace B,40,192.0.2.130/31,192.0.2.131\n"
                     + "Host,50,192.0.2.132/32,192.0.2.132\n")
        salida = self.ejecutar_csv(contenido, "--formato", "json")
        self.assertEqual(salida.returncode, 0)
        informe = json.loads(salida.stdout)
        self.assertEqual(informe["resumen"]["con_advertencias"], 2)
        avisos = [fila["advertencias"] for fila in informe["filas"]]
        self.assertIn("dirección de red", avisos[0][0])
        self.assertIn("broadcast", avisos[1][0])
        self.assertEqual(avisos[2:], [[], [], []])
        self.assertEqual(informe["filas"][1]["campos"]["vlan_id"], " 020 ")
        texto = self.ejecutar_csv(contenido)
        self.assertEqual(texto.returncode, 0)
        self.assertEqual(texto.stdout.count("OK | ADVERTENCIA:"), 2)

    def test_json_fila_incompleta_y_error_de_entrada(self):
        salida = self.ejecutar_csv(CABECERA + "Corto,10\n", "--formato", "json")
        self.assertEqual(salida.returncode, 1)
        fila, = json.loads(salida.stdout)["filas"]
        self.assertEqual(fila["linea"], 2)
        self.assertTrue(fila["errores"])
        entrada = self.ejecutar_csv("segmento,subred\n", "--formato", "json")
        self.assertEqual(entrada.returncode, 2)
        self.assertIn("cabecera", json.loads(entrada.stdout)["error_entrada"])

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
