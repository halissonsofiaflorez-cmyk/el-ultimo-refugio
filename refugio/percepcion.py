"""Percepción local: visión en cono con línea de visión y audición de eventos sonoros."""
import math
from dataclasses import dataclass


@dataclass
class Sonido:
    id: int
    celda: tuple
    radio: float
    intensidad: float
    tipo: str          # descripción perceptible: "pasos", "puerta metálica", "alarma", ...
    t: float
    emisor: object = None


def distancia(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def linea(a, b):
    """Celdas de la recta de Bresenham entre a y b (incluidas)."""
    x0, y0 = a
    x1, y1 = b
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    celdas = []
    while True:
        celdas.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return celdas
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def linea_de_vision(grafo, a, b):
    for c in linea(a, b)[1:-1]:
        if grafo.es_opaco(c):
            return False
    return True


def en_cono(origen, orientacion, objetivo, semiangulo):
    vx, vy = objetivo[0] - origen[0], objetivo[1] - origen[1]
    if vx == 0 and vy == 0:
        return True
    ox, oy = orientacion
    if ox == 0 and oy == 0:
        return True
    cos = (vx * ox + vy * oy) / (math.hypot(vx, vy) * math.hypot(ox, oy))
    return cos >= math.cos(math.radians(semiangulo))


def puede_ver(grafo, origen, orientacion, objetivo, alcance, semiangulo, cercano):
    d = distancia(origen, objetivo)
    if d <= cercano:
        return linea_de_vision(grafo, origen, objetivo)
    if d > alcance:
        return False
    return en_cono(origen, orientacion, objetivo, semiangulo) and linea_de_vision(grafo, origen, objetivo)


def alcance_auditivo(grafo, oyente, sonido):
    """Radio efectivo: los muros atenúan el sonido al 60 %."""
    if linea_de_vision(grafo, oyente, sonido.celda):
        return sonido.radio
    return sonido.radio * 0.6
