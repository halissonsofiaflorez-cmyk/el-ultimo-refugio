"""Dijkstra y A* sobre el mismo grafo de costos no negativos.

Ambos usan un montículo binario (heapq) con eliminación perezosa: una entrada es obsoleta si
su g es mayor que la mejor g conocida para ese vértice. Métricas registradas:
nodos expandidos, nodos generados, reaperturas, tamaño máximo de la frontera y tiempo (ms).

Heurística (A*): h(n) = c_min * (|x_n - x_d| + |y_n - y_d|), con c_min = 1.
* Admisible: todo camino 4-conexo de n a d tiene al menos |dx|+|dy| aristas y cada arista cuesta
  >= c_min, luego h(n) <= h*(n).
* Consistente: para una arista (n, m), |h(n) - h(m)| <= c_min <= c(n, m), luego
  h(n) <= c(n, m) + h(m). Con heurística consistente un nodo cerrado nunca mejora su g, así que
  no hace falta reabrir nodos; el código igualmente admite reaperturas y las cuenta (deben ser 0).
"""
import heapq
import math
from dataclasses import dataclass, field
from time import perf_counter

INF = math.inf


@dataclass
class ResultadoBusqueda:
    algoritmo: str
    heuristica: str
    origen: tuple
    destino: tuple
    camino: list
    costo: float
    expandidos: int
    generados: int
    reaperturas: int
    max_frontera: int
    tiempo_ms: float
    expandidas: list = field(default_factory=list, repr=False)

    @property
    def encontrado(self):
        return bool(self.camino)


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def heuristica_manhattan(destino, costo_minimo=1):
    dx, dy = destino

    def h(n):
        return costo_minimo * (abs(n[0] - dx) + abs(n[1] - dy))
    return h


def reconstruir(padre, destino):
    """Reconstrucción iterativa (evita recursión de profundidad |camino|)."""
    if destino not in padre:
        return []
    camino = []
    n = destino
    while n is not None:
        camino.append(n)
        n = padre[n]
    camino.reverse()
    return camino


def dijkstra(origen, destino, vecinos, guardar_expandidas=False):
    t0 = perf_counter()
    dist = {origen: 0}
    padre = {origen: None}
    cerrados = set()
    frontera = [(0, 0, origen)]
    contador = 1
    expandidos = generados = 0
    max_frontera = 1
    orden = [] if guardar_expandidas else None
    while frontera:
        g, _, u = heapq.heappop(frontera)
        if u in cerrados or g > dist[u]:
            continue                      # entrada obsoleta
        cerrados.add(u)
        expandidos += 1
        if orden is not None:
            orden.append(u)
        if u == destino:
            break
        for v, c in vecinos(u):
            ng = g + c
            if ng < dist.get(v, INF):
                dist[v] = ng
                padre[v] = u
                heapq.heappush(frontera, (ng, contador, v))
                contador += 1
                generados += 1
        if len(frontera) > max_frontera:
            max_frontera = len(frontera)
    camino = reconstruir(padre, destino) if destino in cerrados else []
    costo = dist.get(destino, INF) if camino else INF
    return ResultadoBusqueda("Dijkstra", "ninguna (h = 0)", origen, destino, camino, costo,
                             expandidos, generados, 0, max_frontera,
                             (perf_counter() - t0) * 1000, orden or [])


def dijkstra_todos(origen, vecinos, limite=INF):
    """Dijkstra de fuente única sin destino: distancias a todo vértice con dist <= limite."""
    t0 = perf_counter()
    dist = {origen: 0}
    cerrados = set()
    frontera = [(0, 0, origen)]
    contador = 1
    while frontera:
        g, _, u = heapq.heappop(frontera)
        if u in cerrados or g > dist[u]:
            continue
        cerrados.add(u)
        for v, c in vecinos(u):
            ng = g + c
            if ng <= limite and ng < dist.get(v, INF):
                dist[v] = ng
                heapq.heappush(frontera, (ng, contador, v))
                contador += 1
    return dist, len(cerrados), (perf_counter() - t0) * 1000


def a_estrella(origen, destino, vecinos, h=None, nombre_h="Manhattan (c_min=1)",
               guardar_expandidas=False):
    t0 = perf_counter()
    if h is None:
        h = heuristica_manhattan(destino)
    g_mejor = {origen: 0}
    padre = {origen: None}
    cerrados = set()
    h0 = h(origen)
    # (f, h, contador, g, nodo): desempate por menor h -> prefiere nodos más cercanos a la meta
    frontera = [(h0, h0, 0, 0, origen)]
    contador = 1
    expandidos = generados = reaperturas = 0
    max_frontera = 1
    orden = [] if guardar_expandidas else None
    while frontera:
        _, _, _, g, u = heapq.heappop(frontera)
        if g > g_mejor[u]:
            continue                      # entrada obsoleta
        if u in cerrados:
            continue
        cerrados.add(u)
        expandidos += 1
        if orden is not None:
            orden.append(u)
        if u == destino:
            break
        for v, c in vecinos(u):
            ng = g + c
            if ng < g_mejor.get(v, INF):
                if v in cerrados:         # solo ocurre si h no fuera consistente
                    cerrados.discard(v)
                    reaperturas += 1
                g_mejor[v] = ng
                padre[v] = u
                hv = h(v)
                heapq.heappush(frontera, (ng + hv, hv, contador, ng, v))
                contador += 1
                generados += 1
        if len(frontera) > max_frontera:
            max_frontera = len(frontera)
    camino = reconstruir(padre, destino) if destino in cerrados else []
    costo = g_mejor.get(destino, INF) if camino else INF
    return ResultadoBusqueda("A*", nombre_h, origen, destino, camino, costo,
                             expandidos, generados, reaperturas, max_frontera,
                             (perf_counter() - t0) * 1000, orden or [])


ALGORITMOS = ("A*", "Dijkstra")


def buscar(algoritmo, origen, destino, vecinos, guardar_expandidas=False):
    if algoritmo == "A*":
        return a_estrella(origen, destino, vecinos, guardar_expandidas=guardar_expandidas)
    return dijkstra(origen, destino, vecinos, guardar_expandidas=guardar_expandidas)


def costo_camino(camino, vecinos):
    """Verifica un camino: cada paso debe ser una arista del grafo. Devuelve su costo."""
    total = 0
    for a, b in zip(camino, camino[1:]):
        costos = dict(vecinos(a))
        if b not in costos:
            return INF
        total += costos[b]
    return total
