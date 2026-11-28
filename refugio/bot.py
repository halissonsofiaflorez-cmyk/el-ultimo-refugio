"""Piloto automático de la protagonista: sirve para la demostración (F7) y para los experimentos sin
ventana. Juega con un guion fijo (objetos -> radio -> extracción) usando A* con costo extra
cerca de los infectados que ve en pantalla. No forma parte de la IA evaluada."""
from .busqueda import a_estrella, manhattan
from .config import IMPASABLE_HUMANO
from .jugador import Entrada


class PilotoAutomatico:
    def __init__(self, usar_senuelos=True):
        self.ruta = []
        self.meta = None
        self.t_plan = 0.0
        self.t_senuelo = -99.0
        self.usar_senuelos = usar_senuelos

    def _meta(self, mundo):
        m = mundo.protagonista
        if mundo.items:
            return min(mundo.items, key=lambda c: (manhattan(c, m.celda), c)), "objeto"
        if not mundo.radio_activa:
            return mundo.ciudad.radio, "radio"
        if mundo.porton_abierto:
            return mundo.ciudad.extraccion[0], "extraccion"
        p = mundo.ciudad.porton[0]
        for v in ((p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)):
            if mundo.grafo.transitable(v, IMPASABLE_HUMANO) and v not in mundo.ciudad.extraccion and mundo.grafo.terreno(v) != "_":
                return v, "esperar"
        return m.celda, "esperar"

    def entrada(self, mundo, dt):
        m = mundo.protagonista
        meta, tipo = self._meta(mundo)
        cerca = [z for z in mundo.infectados if manhattan(z.celda, m.celda) <= 7
                 and z.estado in ("PERSEGUIR", "INTERCEPTAR")]
        e = Entrada(modo="correr" if cerca else "caminar")
        if tipo == "radio" and max(abs(m.celda[0] - meta[0]), abs(m.celda[1] - meta[1])) <= 1:
            e.instalar = True
            asedio = [z for z in mundo.infectados if z.estado == "ASEDIAR"]
            if self.usar_senuelos and len(asedio) >= 2 and m.senuelos > 0 and mundo.t - self.t_senuelo > 8:
                self.t_senuelo = mundo.t
                e.senuelo_en = self._lejos(mundo, m.celda, meta)
            return e
        if self.usar_senuelos and len(cerca) >= 2 and m.senuelos > 0 and mundo.t - self.t_senuelo > 8:
            self.t_senuelo = mundo.t
            e.senuelo_en = self._lejos(mundo, m.celda, meta)
        self.t_plan -= dt
        if self.ruta and self.ruta[0] == m.celda:
            self.ruta.pop(0)
        bloqueo = bool(self.ruta) and mundo.ocupada(self.ruta[0])
        if self.t_plan <= 0 or not self.ruta or self.meta != meta or bloqueo:
            pen = {}
            for z in mundo.infectados:
                for dx in range(-3, 4):
                    for dy in range(-3, 4):
                        c = (z.celda[0] + dx, z.celda[1] + dy)
                        pen[c] = pen.get(c, 0) + max(0, 24 - 6 * (abs(dx) + abs(dy)))
            ocupadas = frozenset(z.celda for z in mundo.infectados) | frozenset(mundo.barricadas)
            vec = mundo.grafo.funcion_vecinos(IMPASABLE_HUMANO, ocupadas, pen)
            res = a_estrella(m.celda, meta, vec)
            self.ruta = res.camino[1:]
            self.meta = meta
            self.t_plan = 0.4
            if not self.ruta:                      # sin camino: huye del infectado más cercano
                opciones = [v for v, _ in vec(m.celda)]
                if opciones and mundo.infectados:
                    self.ruta = [max(opciones, key=lambda v: min(manhattan(v, z.celda) for z in mundo.infectados))]
        if self.ruta:
            sig = self.ruta[0]
            e.direccion = (sig[0] - m.celda[0], sig[1] - m.celda[1])
            if abs(e.direccion[0]) + abs(e.direccion[1]) != 1:
                self.ruta = []
                e.direccion = None
        return e

    @staticmethod
    def _lejos(mundo, desde, meta):
        """Lanza el señuelo en dirección opuesta a la meta, a ~8 celdas."""
        vx, vy = desde[0] - meta[0], desde[1] - meta[1]
        n = max(1.0, (vx * vx + vy * vy) ** 0.5)
        c = (int(desde[0] + 8 * vx / n), int(desde[1] + 8 * vy / n))
        g = mundo.grafo
        c = (min(max(c[0], 1), g.ancho - 2), min(max(c[1], 1), g.alto - 2))
        if g.es_opaco(c):
            alt = mundo.celda_libre_cercana(c, 4)
            c = alt if alt is not None else desde
        return c
