"""Grafo de costos de la ciudad.

Definición formal
-----------------
* Vértices V: celdas (x, y) cuyo terreno no pertenece al conjunto de impasables del perfil
  (un infectado no atraviesa la puerta reforzada del refugio; la protagonista sí) y que no están en el
  conjunto de bloqueos conocidos (barricadas que el agente ya percibió).
* Aristas E: pares de celdas 4-adyacentes (N, S, E, O) que son ambas vértices. |E| <= 4|V|.
* Costo c(u, v): costo de ENTRAR a v según el terreno (calle 1, vidrios 2, escombros 3) más
  una penalización opcional >= 0 (celdas ocupadas o reservadas por otros infectados).
  Todos los costos son >= COSTO_MINIMO = 1, por tanto no negativos (requisito de Dijkstra).

El grafo es implícito: la lista de adyacencia se genera bajo demanda con `funcion_vecinos`,
lo que equivale a una lista de adyacencia de grado <= 4 sin almacenarla.
"""
from .config import COSTO_TERRENO, OPACOS

DIRECCIONES = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Grafo:
    def __init__(self, filas):
        self.celdas = [list(f) for f in filas]
        self.alto = len(self.celdas)
        self.ancho = len(self.celdas[0])

    # ------------------------------------------------------------ consultas
    def dentro(self, c):
        return 0 <= c[0] < self.ancho and 0 <= c[1] < self.alto

    def terreno(self, c):
        return self.celdas[c[1]][c[0]]

    def fijar(self, c, t):
        self.celdas[c[1]][c[0]] = t

    def costo(self, c):
        return COSTO_TERRENO.get(self.terreno(c), 1)

    def es_opaco(self, c):
        return self.terreno(c) in OPACOS

    def transitable(self, c, impasables, bloqueadas=()):
        if not self.dentro(c) or c in bloqueadas:
            return False
        return self.terreno(c) not in impasables

    # ------------------------------------------------------------ adyacencia
    def funcion_vecinos(self, impasables, bloqueadas=frozenset(), penalizacion=None):
        """Devuelve vecinos(u) -> iterador de (v, c(u, v)). Es la lista de adyacencia."""
        celdas, ancho, alto, costos = self.celdas, self.ancho, self.alto, COSTO_TERRENO

        def vecinos(u):
            x, y = u
            for dx, dy in DIRECCIONES:
                nx, ny = x + dx, y + dy
                if 0 <= nx < ancho and 0 <= ny < alto:
                    t = celdas[ny][nx]
                    if t in impasables:
                        continue
                    v = (nx, ny)
                    if v in bloqueadas:
                        continue
                    c = costos.get(t, 1)
                    if penalizacion:
                        c += penalizacion.get(v, 0)
                    yield v, c
        return vecinos

    def contar(self, impasables, bloqueadas=frozenset()):
        """|V| y |E| (aristas dirigidas) del grafo para un perfil."""
        vec = self.funcion_vecinos(impasables, bloqueadas)
        v = e = 0
        for y in range(self.alto):
            for x in range(self.ancho):
                if self.celdas[y][x] in impasables or (x, y) in bloqueadas:
                    continue
                v += 1
                e += sum(1 for _ in vec((x, y)))
        return v, e

    def texto(self):
        return ["".join(f) for f in self.celdas]
