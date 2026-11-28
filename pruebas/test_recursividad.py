"""Pruebas de la propagación recursiva y acotada de alertas."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from refugio.comunicacion import Mensaje, propagar_alerta
from refugio.percepcion import distancia


class Agente:
    def __init__(self, id, celda):
        self.id = id
        self.celda = celda
        self.recibidos = []

    def recibir_mensaje(self, m):
        self.recibidos.append(m)


def vecinos_en(agentes, radio):
    def vecinos_de(a):
        return [b for b in agentes if b is not a and distancia(a.celda, b.celda) <= radio]
    return vecinos_de


class TestRecursividad(unittest.TestCase):
    def test_limite_de_profundidad_en_cadena(self):
        cadena = [Agente(i, (i * 5, 0)) for i in range(8)]          # vecinos solo consecutivos
        enlaces = []
        n = propagar_alerta(cadena[0], Mensaje.nuevo("protagonista", (0, 0), 0, 0.9, 0), 3, set(),
                            vecinos_en(cadena, 6), enlaces)
        self.assertEqual(n, 4)                                       # emisor + 3 saltos
        self.assertEqual([len(a.recibidos) for a in cadena], [0, 1, 1, 1, 0, 0, 0, 0])
        self.assertEqual(cadena[3].recibidos[0].saltos, 3)
        self.assertAlmostEqual(cadena[3].recibidos[0].confianza, 0.9 * 0.8 ** 3)

    def test_ciclos_no_duplican_gracias_a_visitados(self):
        grupo = [Agente(i, (i % 3, i // 3)) for i in range(9)]       # todos conectados entre sí
        n = propagar_alerta(grupo[0], Mensaje.nuevo("sonido", (1, 1), 0, 1.0, 0), 5, set(),
                            vecinos_en(grupo, 6), [])
        self.assertEqual(n, 9)
        self.assertTrue(all(len(a.recibidos) == 1 for a in grupo[1:]))

    def test_caso_base_profundidad_cero(self):
        a, b = Agente(1, (0, 0)), Agente(2, (1, 0))
        n = propagar_alerta(a, Mensaje.nuevo("protagonista", (0, 0), 0, 1, 1), 0, set(), vecinos_en([a, b], 6), [])
        self.assertEqual(n, 1)
        self.assertEqual(b.recibidos, [])

    def test_caso_base_ya_visitado(self):
        a = Agente(1, (0, 0))
        self.assertEqual(propagar_alerta(a, Mensaje.nuevo("protagonista", (0, 0), 0, 1, 1), 3, {1},
                                         vecinos_en([a], 6), []), 0)

    def test_agente_aislado_fuera_de_radio(self):
        a, b, lejos = Agente(1, (0, 0)), Agente(2, (4, 0)), Agente(3, (40, 0))
        propagar_alerta(a, Mensaje.nuevo("protagonista", (0, 0), 0, 1, 1), 3, set(), vecinos_en([a, b, lejos], 6), [])
        self.assertEqual(len(b.recibidos), 1)
        self.assertEqual(lejos.recibidos, [])


if __name__ == "__main__":
    unittest.main()
