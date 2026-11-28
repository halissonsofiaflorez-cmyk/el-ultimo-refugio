"""Pruebas de Dijkstra y A* sobre el mismo grafo de costos no negativos."""
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from refugio.busqueda import (a_estrella, costo_camino, dijkstra, dijkstra_todos,
                              heuristica_manhattan)
from refugio.config import IMPASABLE_HUMANO, IMPASABLE_INFECTADO
from refugio.grafo import Grafo
from refugio.mapa import celdas_transitables, generar_ciudad


def pares(ciudad, n, semilla):
    rng = random.Random(semilla)
    celdas = sorted(ciudad.alcanzables)
    return [(rng.choice(celdas), rng.choice(celdas)) for _ in range(n)]


class TestBusqueda(unittest.TestCase):
    def test_mismo_costo_optimo_y_camino_valido(self):
        for tam in (20, 40, 60):
            for semilla in range(1, 6):
                ciudad = generar_ciudad(tam, tam, semilla, con_lugares=False)
                vec = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO)
                for o, d in pares(ciudad, 8, semilla):
                    rd = dijkstra(o, d, vec)
                    ra = a_estrella(o, d, vec)
                    self.assertEqual(rd.costo, ra.costo, (tam, semilla, o, d))
                    self.assertEqual(costo_camino(ra.camino, vec), ra.costo)
                    self.assertEqual(costo_camino(rd.camino, vec), rd.costo)
                    self.assertEqual(ra.camino[0], o)
                    self.assertEqual(ra.camino[-1], d)
                    self.assertEqual(ra.reaperturas, 0)          # h consistente
                    self.assertLessEqual(ra.expandidos, rd.expandidos)

    def test_costos_con_penalizacion_siguen_iguales(self):
        ciudad = generar_ciudad(40, 40, 3, con_lugares=False)
        rng = random.Random(9)
        celdas = sorted(ciudad.alcanzables)
        pen = {rng.choice(celdas): rng.randint(1, 6) for _ in range(150)}
        vec = ciudad.grafo.funcion_vecinos(IMPASABLE_INFECTADO, frozenset(), pen)
        for o, d in pares(ciudad, 15, 4):
            self.assertEqual(dijkstra(o, d, vec).costo, a_estrella(o, d, vec).costo)

    def test_heuristica_consistente_en_todas_las_aristas(self):
        ciudad = generar_ciudad(40, 40, 5, con_lugares=False)
        g = ciudad.grafo
        vec = g.funcion_vecinos(IMPASABLE_HUMANO)
        meta = sorted(ciudad.alcanzables)[len(ciudad.alcanzables) // 2]
        h = heuristica_manhattan(meta)
        for u in celdas_transitables(g, IMPASABLE_HUMANO):
            for v, c in vec(u):
                self.assertLessEqual(h(u), c + h(v))              # h(u) <= c(u,v) + h(v)
        self.assertEqual(h(meta), 0)

    def test_heuristica_admisible(self):
        ciudad = generar_ciudad(30, 30, 2, con_lugares=False)
        vec = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO)
        meta = sorted(ciudad.alcanzables)[7]
        h = heuristica_manhattan(meta)
        for n in sorted(ciudad.alcanzables)[::9]:
            self.assertLessEqual(h(n), dijkstra(n, meta, vec).costo)   # h(n) <= h*(n)

    def test_destino_inalcanzable(self):
        g = Grafo(["#######",
                   "#..#..#",
                   "#..#..#",
                   "#######"])
        vec = g.funcion_vecinos(IMPASABLE_HUMANO)
        for r in (dijkstra((1, 1), (5, 2), vec), a_estrella((1, 1), (5, 2), vec)):
            self.assertFalse(r.encontrado)
            self.assertTrue(math.isinf(r.costo))

    def test_terreno_costoso_se_evita(self):
        # Ir recto cruza escombros (costo 3 cada uno); el rodeo por calle es más barato.
        g = Grafo(["#######",
                   "#.,,,.#",
                   "#.....#",
                   "#######"])
        vec = g.funcion_vecinos(IMPASABLE_HUMANO)
        r = a_estrella((1, 1), (5, 1), vec)
        self.assertEqual(r.costo, 6)
        self.assertNotIn((3, 1), r.camino)
        self.assertEqual(dijkstra((1, 1), (5, 1), vec).costo, 6)

    def test_dijkstra_todos_coincide(self):
        ciudad = generar_ciudad(30, 30, 8, con_lugares=False)
        vec = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO)
        o = sorted(ciudad.alcanzables)[0]
        dist, _, _ = dijkstra_todos(o, vec)
        for d in sorted(ciudad.alcanzables)[::23]:
            self.assertEqual(dist[d], dijkstra(o, d, vec).costo)


if __name__ == "__main__":
    unittest.main()
