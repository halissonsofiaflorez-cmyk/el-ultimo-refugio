"""Generación procedural (reproducible por semilla) de la ciudad incomunicada."""
import random
from collections import deque

from .config import (AUTO, CALLE, ESCOMBROS, EXTRACCION, IMPASABLE_HUMANO, INTERIOR, MURO,
                     PORTON, PUERTA_METAL, PUERTA_REFUGIO, VIDRIOS)
from .grafo import DIRECCIONES, Grafo


class Ciudad:
    """Mapa + lugares de interés."""

    def __init__(self, grafo, inicio, semilla):
        self.grafo = grafo
        self.inicio = inicio
        self.semilla = semilla
        self.lugares = {}          # nombre -> dict(bloque, centro, puertas)
        self.items = {}            # celda -> nombre del objeto
        self.radio = None
        self.refugio_interior = set()
        self.puertas_refugio = []
        self.puntos_ataque = []    # celdas exteriores adyacentes a la puerta del refugio
        self.porton = []
        self.extraccion = []
        self.cruce_central = None
        self.calles = []
        self.alcanzables = set()

    @staticmethod
    def desde_texto(filas, inicio, semilla=0):
        return Ciudad(Grafo(filas), inicio, semilla)


def _cortes(n, rng):
    """Particiona [0, n) en manzanas separadas por calles de ancho 2-3."""
    cortes = []
    pos = 3
    while pos + 4 <= n - 3:
        w = rng.randint(4, 7)
        if pos + w > n - 3:
            w = n - 3 - pos
        if w < 3:
            break
        cortes.append((pos, pos + w))
        pos += w + rng.choice((2, 2, 3))
    return cortes


def _edificio_hueco(celdas, bloque, puerta_char, lado, rng):
    x0, y0, x1, y1 = bloque
    for y in range(y0, y1):
        for x in range(x0, x1):
            borde = x in (x0, x1 - 1) or y in (y0, y1 - 1)
            celdas[y][x] = MURO if borde else INTERIOR
    cx, cy = (x0 + x1 - 1) // 2, (y0 + y1 - 1) // 2
    puertas = {"N": [(cx, y0)], "S": [(cx, y1 - 1)], "O": [(x0, cy)], "E": [(x1 - 1, cy)]}[lado]
    for (x, y) in puertas:
        celdas[y][x] = puerta_char
    return puertas


def _lado_hacia(bloque, punto):
    x0, y0, x1, y1 = bloque
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = punto[0] - cx, punto[1] - cy
    if abs(dx) > abs(dy):
        return "E" if dx > 0 else "O"
    return "S" if dy > 0 else "N"


def _exterior(puerta, bloque):
    x0, y0, x1, y1 = bloque
    x, y = puerta
    if y == y0:
        return (x, y - 1)
    if y == y1 - 1:
        return (x, y + 1)
    if x == x0:
        return (x - 1, y)
    return (x + 1, y)


def _alcanzables(grafo, inicio, impasables):
    vec = grafo.funcion_vecinos(impasables)
    vistos = {inicio}
    cola = deque([inicio])
    while cola:
        u = cola.popleft()
        for v, _ in vec(u):
            if v not in vistos:
                vistos.add(v)
                cola.append(v)
    return vistos


def generar_ciudad(ancho, alto, semilla, con_lugares=True):
    for intento in range(60):
        ciudad = _intentar(ancho, alto, semilla, intento, con_lugares)
        if ciudad is not None:
            return ciudad
    raise RuntimeError("No se pudo generar una ciudad conexa")


def _intentar(ancho, alto, semilla, intento, con_lugares):
    rng = random.Random(semilla * 7919 + intento)
    celdas = [[CALLE] * ancho for _ in range(alto)]
    for x in range(ancho):
        celdas[0][x] = celdas[alto - 1][x] = MURO
    for y in range(alto):
        celdas[y][0] = celdas[y][ancho - 1] = MURO

    xs, ys = _cortes(ancho, rng), _cortes(alto, rng)
    bloques = [(a, b, c, d) for (b, d) in ys for (a, c) in xs]
    if con_lugares and len(bloques) < 6:
        return None

    especiales = {}
    if con_lugares:
        objetivos = [("extraccion", 0.93, 0.93), ("refugio", 0.70, 0.55), ("farmacia", 0.80, 0.15),
                     ("gasolinera", 0.15, 0.85), ("taller", 0.42, 0.40)]
        libres = list(bloques)
        for nombre, fx, fy in objetivos:
            grandes = [b for b in libres if b[2] - b[0] >= 5 and b[3] - b[1] >= 5]
            if not grandes:
                return None
            px, py = fx * ancho, fy * alto
            b = min(grandes, key=lambda q: ((q[0] + q[2]) / 2 - px) ** 2 + ((q[1] + q[3]) / 2 - py) ** 2)
            especiales[nombre] = b
            libres.remove(b)

    centro = (ancho // 2, alto // 2)
    for b in bloques:
        x0, y0, x1, y1 = b
        if b in especiales.values():
            continue
        r = rng.random()
        if r < 0.72:                            # edificio macizo
            for y in range(y0, y1):
                for x in range(x0, x1):
                    celdas[y][x] = MURO
        elif r < 0.88:                          # plaza con escombros y autos
            for y in range(y0, y1):
                for x in range(x0, x1):
                    q = rng.random()
                    celdas[y][x] = AUTO if q < 0.07 else ESCOMBROS if q < 0.35 else CALLE
        else:                                   # ruina parcialmente derrumbada
            for y in range(y0, y1):
                for x in range(x0, x1):
                    celdas[y][x] = MURO if rng.random() < 0.55 else ESCOMBROS

    # Decorado de calles
    for y in range(1, alto - 1):
        for x in range(1, ancho - 1):
            if celdas[y][x] == CALLE and not any(x0 <= x < x1 and y0 <= y < y1 for (x0, y0, x1, y1) in bloques):
                q = rng.random()
                if q < 0.035:
                    celdas[y][x] = AUTO
                elif q < 0.105:
                    celdas[y][x] = ESCOMBROS
                elif q < 0.125:
                    celdas[y][x] = VIDRIOS

    inicio = (2, 2)
    celdas[2][2] = CALLE
    ciudad = Ciudad(Grafo(celdas), inicio, semilla)

    if con_lugares:
        g = ciudad.grafo
        lugares = {}
        for nombre in ("farmacia", "taller", "refugio", "extraccion"):
            b = especiales[nombre]
            lado = _lado_hacia(b, centro)
            char = {"farmacia": PUERTA_METAL, "taller": INTERIOR, "refugio": PUERTA_REFUGIO,
                    "extraccion": PORTON}[nombre]
            puertas = _edificio_hueco(g.celdas, b, char, lado, rng)
            if nombre == "extraccion":       # portón de 2 celdas si cabe
                x, y = puertas[0]
                x0, y0, x1, y1 = b
                if lado in "NS":
                    extra, valido = (x + 1, y), x0 < x + 1 < x1 - 1
                else:
                    extra, valido = (x, y + 1), y0 < y + 1 < y1 - 1
                if valido:
                    g.fijar(extra, PORTON)
                    puertas.append(extra)
            lugares[nombre] = {"bloque": b, "puertas": puertas,
                               "centro": ((b[0] + b[2] - 1) // 2, (b[1] + b[3] - 1) // 2)}
            for p in puertas:            # despeja la calle frente a la puerta
                ex = _exterior(p, b)
                if g.terreno(ex) == AUTO:
                    g.fijar(ex, CALLE)
        b = especiales["gasolinera"]
        x0, y0, x1, y1 = b
        for y in range(y0, y1):
            for x in range(x0, x1):
                g.fijar((x, y), CALLE)
        for (x, y) in ((x0 + 1, y0 + 1), (x1 - 2, y0 + 1), (x0 + 1, y1 - 2), (x1 - 2, y1 - 2)):
            g.fijar((x, y), AUTO)                     # surtidores
        lugares["gasolinera"] = {"bloque": b, "puertas": [],
                                 "centro": ((x0 + x1 - 1) // 2, (y0 + y1 - 1) // 2)}
        ciudad.lugares = lugares
        ciudad.items = {lugares["farmacia"]["centro"]: "medicamentos",
                        lugares["gasolinera"]["centro"]: "combustible",
                        lugares["taller"]["centro"]: "bateria"}
        for c in ciudad.items:
            g.fijar(c, INTERIOR if g.terreno(c) == INTERIOR else CALLE)
        rb = lugares["refugio"]["bloque"]
        ciudad.refugio_interior = {(x, y) for x in range(rb[0] + 1, rb[2] - 1) for y in range(rb[1] + 1, rb[3] - 1)}
        ciudad.radio = lugares["refugio"]["centro"]
        ciudad.puertas_refugio = list(lugares["refugio"]["puertas"])
        ciudad.puntos_ataque = [_exterior(p, rb) for p in ciudad.puertas_refugio]
        ciudad.porton = list(lugares["extraccion"]["puertas"])
        eb = lugares["extraccion"]["bloque"]
        ciudad.extraccion = [lugares["extraccion"]["centro"]]
        g.fijar(ciudad.extraccion[0], EXTRACCION)
        for c in ciudad.puntos_ataque:
            if g.terreno(c) != CALLE:
                g.fijar(c, CALLE)
        _ = eb

    # Conectividad: todo lo transitable debe alcanzarse desde el inicio (perfil humano con
    # el portón abierto); lo inalcanzable se convierte en muro.
    g = ciudad.grafo
    abiertos = frozenset(IMPASABLE_HUMANO - {PORTON})
    alcanzables = _alcanzables(g, inicio, abiertos)
    requeridos = list(ciudad.items) + ([ciudad.radio] + ciudad.extraccion + ciudad.puntos_ataque if con_lugares else [])
    if any(r not in alcanzables for r in requeridos):
        return None
    for y in range(alto):
        for x in range(ancho):
            if g.celdas[y][x] not in abiertos and (x, y) not in alcanzables and g.celdas[y][x] != PORTON:
                g.celdas[y][x] = MURO
    if len(alcanzables) < 0.25 * ancho * alto:
        return None

    # Cruce central: intersección de calles más cercana al centro
    calles = [(x, y) for (x, y) in alcanzables if g.celdas[y][x] == CALLE
              and not any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in bloques)]
    def es_cruce(c):
        abiertos_h = sum(1 for dx in (-1, 1) if g.dentro((c[0] + dx, c[1])) and g.terreno((c[0] + dx, c[1])) in (CALLE, ESCOMBROS, VIDRIOS))
        abiertos_v = sum(1 for dy in (-1, 1) if g.dentro((c[0], c[1] + dy)) and g.terreno((c[0], c[1] + dy)) in (CALLE, ESCOMBROS, VIDRIOS))
        return abiertos_h == 2 and abiertos_v == 2
    cruces = [c for c in calles if es_cruce(c)] or calles
    ciudad.cruce_central = min(cruces, key=lambda c: (c[0] - centro[0]) ** 2 + (c[1] - centro[1]) ** 2)
    ciudad.calles = calles
    ciudad.alcanzables = alcanzables
    return ciudad


def celdas_transitables(grafo, impasables):
    return [(x, y) for y in range(grafo.alto) for x in range(grafo.ancho)
            if grafo.celdas[y][x] not in impasables]


def vecinas(c):
    return [(c[0] + dx, c[1] + dy) for dx, dy in DIRECCIONES]
