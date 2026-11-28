"""Comunicación multiagente: propagación recursiva y acotada de alertas.

Grafo de comunicación: vértices = infectados vivos; arista (a, b) si dist(a, b) <= RADIO_COMUNICACION
(señal local, no global). Cambia en cada instante porque los agentes se mueven.

propagar_alerta es recursiva:
* Caso base 1: el agente ya está en `visitados` -> devuelve 0 (evita ciclos y duplicados).
* Caso base 2: profundidad == 0 -> el agente recibe la alerta pero no la reenvía.
* Progreso: cada llamada recursiva usa profundidad - 1 y agrega un agente a `visitados`,
  por lo que termina en a lo sumo min(P, n) niveles.
* Pila: profundidad máxima de recursión <= min(P, n) + 1 marcos; con P = 3 es constante.
* Tiempo: cada agente se visita una vez y examina a los n agentes para hallar vecinos:
  O(n^2) en el peor caso (n <= MAX_INFECTADOS). Espacio: O(n) por `visitados`.
"""
from dataclasses import dataclass, replace
from itertools import count

_ids = count(1)


@dataclass(frozen=True)
class Mensaje:
    tipo: str              # "protagonista" | "sonido" | "barricada"
    celda: tuple
    t: float
    confianza: float
    emisor: int
    direccion: tuple = (0, 0)
    saltos: int = 0
    id: int = 0

    @staticmethod
    def nuevo(tipo, celda, t, confianza, emisor, direccion=(0, 0)):
        return Mensaje(tipo, celda, t, confianza, emisor, direccion, 0, next(_ids))

    def reenviado(self):
        return replace(self, saltos=self.saltos + 1, confianza=self.confianza * 0.8)


def propagar_alerta(agente, mensaje, profundidad, visitados, vecinos_de, enlaces):
    """Entrega `mensaje` a `agente` y lo reenvía recursivamente. Devuelve agentes alcanzados."""
    if agente.id in visitados:                      # caso base: ya visitado
        return 0
    visitados.add(agente.id)
    if mensaje.saltos > 0:
        agente.recibir_mensaje(mensaje)
    if profundidad == 0:                            # caso base: límite alcanzado
        return 1
    alcanzados = 1
    for vecino in vecinos_de(agente):
        if vecino.id not in visitados:
            enlaces.append((agente, vecino))
            alcanzados += propagar_alerta(vecino, mensaje.reenviado(), profundidad - 1,
                                          visitados, vecinos_de, enlaces)
    return alcanzados
