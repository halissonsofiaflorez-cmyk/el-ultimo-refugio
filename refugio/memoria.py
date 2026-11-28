"""Memoria de un agente: historial de evidencias, objetivos y resultados."""
import math
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Evidencia:
    tipo: str              # "protagonista" | "sonido"
    celda: tuple
    t: float               # instante en que ocurrió lo observado
    fuente: str            # "vista" | "oido" | "mensaje"
    confianza: float
    direccion: tuple = (0, 0)
    detalle: str = ""
    emisor: object = None  # quién la transmitió (si fuente == "mensaje")


@dataclass
class Memoria:
    evidencias: deque = field(default_factory=lambda: deque(maxlen=40))
    barricadas: set = field(default_factory=set)            # obstáculos conocidos (creencia)
    descartes: deque = field(default_factory=lambda: deque(maxlen=20))  # (celda, t, motivo)
    objetivos: deque = field(default_factory=lambda: deque(maxlen=12))  # historial de planes
    visitas: dict = field(default_factory=dict)             # sector -> último instante
    mensajes_vistos: set = field(default_factory=set)

    def registrar(self, ev):
        self.evidencias.append(ev)

    def descartar(self, celda, t, motivo):
        self.descartes.append((celda, t, motivo))

    def _descartada(self, ev):
        for celda, t, _ in self.descartes:
            if ev.t <= t and abs(ev.celda[0] - celda[0]) + abs(ev.celda[1] - celda[1]) <= 2:
                return True
        return False

    @staticmethod
    def puntaje(ev, ahora, tau):
        return ev.confianza * math.exp(-max(0.0, ahora - ev.t) / tau)

    def mejor(self, tipo, ahora, tau):
        mejor, mejor_p = None, 0.0
        for ev in self.evidencias:
            if ev.tipo != tipo or self._descartada(ev):
                continue
            p = self.puntaje(ev, ahora, tau)
            # a igual puntaje, la más reciente
            if p > mejor_p or (mejor is not None and p == mejor_p and ev.t > mejor.t):
                mejor, mejor_p = ev, p
        return mejor, mejor_p

    def ultimas(self, n=4):
        return list(self.evidencias)[-n:]
