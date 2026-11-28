"""Prueba de aceptación del storyboard: un señuelo sonoro y una barricada cambian los objetivos
de los infectados SOLO a través de su percepción local y de mensajes locales (sin omnisciencia).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from refugio.agentes import EXPLORAR, INVESTIGAR
from refugio.busqueda import manhattan
from refugio.config import VISION
from refugio.mapa import Ciudad
from refugio.mundo import Mundo
from refugio.percepcion import distancia

DT = 1 / 30

MAPA_CALLES = ["########################################",
               "#......................................#",
               "#......................................#",
               "#.####################################.#",
               "#......................................#",
               "#......................................#",
               "########################################",
               "########################################"]

MAPA_CORREDOR = ["########################",
                 "#......................#",
                 "#.####################.#",
                 "#......................#",
                 "########################",
                 "########################",
                 "########################"]


def simular(mundo, segundos):
    fin = mundo.t + segundos
    while mundo.t < fin:
        mundo.actualizar(DT)


class TestSenuelo(unittest.TestCase):
    def setUp(self):
        # La protagonista queda encerrada en un muro lejano: nadie puede verla.
        ciudad = Ciudad.desde_texto(MAPA_CALLES, inicio=(20, 7), semilla=1)
        self.m = Mundo(semilla=1, ciudad=ciudad, poblar=False, coordinado=True)
        self.a = self.m.agregar_infectado((3, 1), "explorador")
        self.b = self.m.agregar_infectado((34, 5), "explorador")
        simular(self.m, 1.0)

    def test_quien_lo_oye_cambia_de_objetivo_y_quien_no_sigue_igual(self):
        self.assertEqual(self.a.estado, EXPLORAR)
        self.m.crear_senuelo((8, 2), "alarma", "prueba")
        simular(self.m, 1.0)
        self.assertEqual(self.a.estado, INVESTIGAR)
        self.assertEqual(self.a.objetivo, (8, 2))
        fuentes = {e.fuente for e in self.a.memoria.evidencias if e.tipo == "sonido"}
        self.assertEqual(fuentes, {"oido"})
        # B está fuera del radio auditivo y del radio de comunicación: no sabe nada.
        self.assertGreater(distancia(self.b.celda, (8, 2)), 12)
        self.assertEqual(self.b.estado, EXPLORAR)
        self.assertFalse([e for e in self.b.memoria.evidencias if e.tipo == "sonido"])
        # A investiga, llega y, al no hallar nada, registra el resultado y vuelve a explorar.
        simular(self.m, 8.0)
        self.assertTrue(any(c == (8, 2) or manhattan(c, (8, 2)) <= 2 for c, _, _ in self.a.memoria.descartes))
        self.assertEqual(self.a.estado, EXPLORAR)

    def test_alerta_local_por_mensaje(self):
        c = self.m.agregar_infectado((1, 5), "explorador")       # tras el muro, a 4.5 de A
        simular(self.m, 0.5)
        self.m.emitir_sonido((8, 1), 9, 1.0, "puerta metálica")  # radio >= 8: A avisa a vecinos
        simular(self.m, 0.7)
        oidas = [e for e in c.memoria.evidencias if e.tipo == "sonido" and e.fuente == "oido"]
        recibidas = [e for e in c.memoria.evidencias if e.tipo == "sonido" and e.fuente == "mensaje"]
        self.assertFalse(oidas)                                  # el muro atenúa: C no lo oye
        self.assertTrue(recibidas)                               # pero A se lo transmite
        self.assertEqual(recibidas[0].celda, (8, 1))
        self.assertFalse([e for e in self.b.memoria.evidencias if e.tipo == "sonido"])

    def test_sin_coordinacion_no_hay_mensajes(self):
        self.m.coordinado = False
        c = self.m.agregar_infectado((1, 5), "explorador")
        self.m.emitir_sonido((8, 1), 9, 1.0, "puerta metálica")
        simular(self.m, 0.7)
        self.assertFalse([e for e in c.memoria.evidencias if e.fuente == "mensaje"])


class TestBarricada(unittest.TestCase):
    def test_replanifica_solo_al_percibir_la_barricada(self):
        ciudad = Ciudad.desde_texto(MAPA_CORREDOR, inicio=(12, 6), semilla=2)
        m = Mundo(semilla=2, ciudad=ciudad, poblar=False, coordinado=True)
        z = m.agregar_infectado((1, 1), "explorador")
        z.orientacion = (1, 0)
        m.crear_senuelo((22, 1), "alarma", "prueba", radio=30, pulsos=25)
        simular(m, 0.7)
        self.assertEqual(z.estado, INVESTIGAR)
        barricada = (14, 1)
        self.assertIn(barricada, z.ruta)
        costo_inicial = z.ultima_busqueda.costo
        planes_antes = z.planes

        m.colocar_barricada(barricada)
        simular(m, 0.1)
        # El mundo cambió, pero el agente aún no lo sabe: sigue creyendo que el paso está libre.
        self.assertNotIn(barricada, z.memoria.barricadas)
        self.assertIn(barricada, z.ruta)

        descubierta_en = None
        while m.t < 15 and barricada not in z.memoria.barricadas:
            m.actualizar(DT)
            if barricada in z.memoria.barricadas:
                descubierta_en = z.celda
        self.assertIsNotNone(descubierta_en)
        self.assertLessEqual(distancia(descubierta_en, barricada), VISION + 1e-9)   # percepción local
        simular(m, 0.5)
        self.assertNotIn(barricada, z.ruta)
        self.assertGreater(z.planes, planes_antes)
        self.assertTrue(any("replanifica" in txt for _, tipo, txt in m.eventos_todos if tipo == "replan"))
        # Termina llegando al origen del sonido por el rodeo inferior.
        while m.t < 40 and manhattan(z.celda, (22, 1)) > 1:
            m.actualizar(DT)
        self.assertLessEqual(manhattan(z.celda, (22, 1)), 1)
        self.assertGreaterEqual(costo_inicial, 21)


if __name__ == "__main__":
    unittest.main()
