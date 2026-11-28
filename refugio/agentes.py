"""Agentes autónomos.

Ciclo de cada infectado (cada PERIODO_PENSAR s):
  percepción -> memoria -> evaluación del objetivo actual -> decisión (utilidad) ->
  planificación (Dijkstra / A* sobre SU creencia del grafo) -> ejecución (movimiento por pasos)
El agente nunca lee la posición real de la protagonista ni la lista de señuelos/barricadas: solo lo que
ve (cono + línea de visión), lo que oye (radio de cada sonido) y lo que otros le transmiten.
"""
import random
from collections import deque
from dataclasses import dataclass

from .busqueda import ResultadoBusqueda, dijkstra_todos, manhattan
from .comunicacion import Mensaje
from .config import (AUTO, ENFRIAMIENTO_ALARMA, HISTERESIS, IMPASABLE_INFECTADO, PERIODO_PENSAR,
                     RADIO_COMUNICACION, SEMIANGULO_VISION, SENTIDO_CERCANO, SENUELOS_SUPERVIVIENTE,
                     TAU_PROTAGONISTA, TAU_SONIDO, UMBRAL_EVIDENCIA, VEL_INFECTADO, VISIBILIDAD_PROTAGONISTA, VISION)
from .memoria import Evidencia, Memoria
from .percepcion import alcance_auditivo, distancia, puede_ver

EXPLORAR, INVESTIGAR, PERSEGUIR, INTERCEPTAR, ASEDIAR = (
    "EXPLORAR", "INVESTIGAR", "PERSEGUIR", "INTERCEPTAR", "ASEDIAR")
GIROS = ((1, 0), (0, 1), (-1, 0), (0, -1))


@dataclass
class Opcion:
    estado: str
    objetivo: tuple
    utilidad: float
    motivo: str
    evidencia: Evidencia = None


class Infectado:
    tipo_agente = "infectado"

    def __init__(self, id, celda, rol, mundo):
        self.id = id
        self.celda = celda
        self.rol = rol                      # "explorador" | "perseguidor"
        self.orientacion = GIROS[id % 4]
        self.memoria = Memoria()
        self.estado = EXPLORAR
        self.objetivo = None
        self.motivo = "inicio"
        self.utilidad = 0.0
        self.evidencia_actual = None
        self.ruta = []
        self.ultima_busqueda = None
        self.necesita_plan = True
        self.planes = 0
        self.cambios_plan = 0
        self.t_ultimo_plan = -99.0
        self.rng = random.Random(mundo.semilla * 1009 + id * 7919)
        self.t_pensar = self.rng.random() * PERIODO_PENSAR
        self.t_mov = 0.0
        self.frac = 0.0
        self.espera = 0.0
        self.evitar = frozenset()
        self.t_evitar = -99.0
        self.t_giro = 0.0
        self.t_emboscada = 0.0
        self.cooldown_mordida = 0.0
        self.cooldown_alerta = 0.0
        self.ultimo_sonido = -1
        self.zona_busqueda = None           # (celda, t) tras perder el rastro
        self.sector_casa = mundo.sector_de(celda)
        self.percepcion = {"ve_protagonista": False, "oye": [], "mensajes": deque(maxlen=4), "barricadas": []}
        self.memoria.visitas[self.sector_casa] = mundo.t

    @property
    def nombre(self):
        return f"Z{self.id}"

    def velocidad(self):
        return VEL_INFECTADO[self.rol][self.estado]

    # ================================================================ ciclo
    def actualizar(self, mundo, dt):
        self.cooldown_mordida -= dt
        self.cooldown_alerta -= dt
        self.t_pensar -= dt
        if self.t_pensar <= 0:
            self.t_pensar = PERIODO_PENSAR
            self.pensar(mundo)
        self.mover(mundo, dt)

    def pensar(self, mundo):
        self.percibir(mundo)
        self.evaluar(mundo)
        self.adoptar(mundo, self.decidir(mundo))
        self.planificar(mundo)

    # ================================================================ percepción
    def puede_ver(self, mundo, celda, alcance=VISION):
        return puede_ver(mundo.grafo, self.celda, self.orientacion, celda, alcance,
                         SEMIANGULO_VISION, SENTIDO_CERCANO)

    def percibir(self, mundo):
        t = mundo.t
        p = self.percepcion
        p["oye"] = []
        p["barricadas"] = []
        protagonista = mundo.protagonista
        alcance = VISION * VISIBILIDAD_PROTAGONISTA[protagonista.modo]
        p["ve_protagonista"] = self.puede_ver(mundo, protagonista.celda, alcance)
        if p["ve_protagonista"]:
            self.memoria.registrar(Evidencia("protagonista", protagonista.celda, t, "vista", 1.0, protagonista.direccion, "avistamiento"))
            if self.cooldown_alerta <= 0:
                self.cooldown_alerta = 1.5
                mundo.difundir(self, Mensaje.nuevo("protagonista", protagonista.celda, t, 0.9, self.id, protagonista.direccion))
        for b in mundo.barricadas:
            if b not in self.memoria.barricadas and self.puede_ver(mundo, b):
                self._descubrir_barricada(mundo, b, "la ve")
        for s in mundo.sonidos:
            if s.id <= self.ultimo_sonido or s.emisor is self:
                continue
            d = distancia(self.celda, s.celda)
            alcance_s = alcance_auditivo(mundo.grafo, self.celda, s)
            if d <= alcance_s:
                conf = min(1.0, s.intensidad * (1.0 - 0.5 * d / max(alcance_s, 1e-9)))
                self.memoria.registrar(Evidencia("sonido", s.celda, s.t, "oido", conf, detalle=s.tipo))
                p["oye"].append(f"{s.tipo} en {s.celda} (d={d:.1f})")
                if s.radio >= 8 and self.cooldown_alerta <= 0:     # ruido fuerte: avisa a vecinos
                    self.cooldown_alerta = 2.0
                    mundo.difundir(self, Mensaje.nuevo("sonido", s.celda, s.t, conf * 0.9, self.id))
        self.ultimo_sonido = mundo.ultimo_id_sonido

    def _descubrir_barricada(self, mundo, celda, como):
        self.memoria.barricadas.add(celda)
        self.percepcion["barricadas"].append(celda)
        if self.ruta and celda in self.ruta:
            self.necesita_plan = True
            mundo.registrar("replan", f"{self.nombre} {como} una barricada en {celda}: su ruta queda bloqueada, replanifica")
        else:
            mundo.registrar("percepcion", f"{self.nombre} {como} una barricada en {celda}")
        mundo.difundir(self, Mensaje.nuevo("barricada", celda, mundo.t, 1.0, self.id))

    def recibir_mensaje(self, m):
        if m.id in self.memoria.mensajes_vistos:
            return
        self.memoria.mensajes_vistos.add(m.id)
        self.percepcion["mensajes"].append(f"{'vio a la protagonista' if m.tipo == 'protagonista' else m.tipo} {m.celda} de Z{m.emisor} ({m.saltos} saltos)")
        if m.tipo == "barricada":
            if m.celda not in self.memoria.barricadas:
                self.memoria.barricadas.add(m.celda)
                if m.celda in self.ruta:
                    self.necesita_plan = True
        else:
            self.memoria.registrar(Evidencia(m.tipo, m.celda, m.t, "mensaje", m.confianza, m.direccion,
                                             f"alerta ({m.saltos} saltos)", m.emisor))

    # ================================================================ evaluación
    def evaluar(self, mundo):
        """Compara el resultado de la acción con lo esperado y actualiza la memoria."""
        if self.objetivo is None or manhattan(self.celda, self.objetivo) > 1:
            self.t_emboscada = 0.0
            return
        t = mundo.t
        ev = self.evidencia_actual
        if self.estado == INVESTIGAR and ev is not None:
            self.memoria.descartar(ev.celda, t, "sin hallazgos")
            mundo.registrar("evaluacion", f"{self.nombre} investigó {ev.celda}: no encontró nada")
            self.zona_busqueda = (self.objetivo, t)
        elif self.estado == PERSEGUIR and not self.percepcion["ve_protagonista"] and ev is not None:
            self.memoria.descartar(ev.celda, t, "rastro perdido")
            mundo.registrar("evaluacion", f"{self.nombre} perdió el rastro en {ev.celda}: busca alrededor")
            self.zona_busqueda = (self.objetivo, t)
        elif self.estado == INTERCEPTAR and not self.percepcion["ve_protagonista"] and ev is not None:
            self.t_emboscada += PERIODO_PENSAR
            if self.t_emboscada > 2.5:
                self.memoria.descartar(ev.celda, t, "emboscada fallida")
                mundo.registrar("evaluacion", f"{self.nombre}: emboscada en {self.objetivo} sin éxito")
                self.t_emboscada = 0.0
        elif self.estado == EXPLORAR:
            self.objetivo = None

    # ================================================================ decisión
    def decidir(self, mundo):
        t = mundo.t
        opciones = []
        ev_m, p_m = self.memoria.mejor("protagonista", t, TAU_PROTAGONISTA)
        if ev_m is not None and p_m >= UMBRAL_EVIDENCIA:
            opciones.append(self._opcion_protagonista(mundo, ev_m, p_m))
        ev_s, p_s = self.memoria.mejor("sonido", t, TAU_SONIDO)
        if ev_s is not None and p_s >= UMBRAL_EVIDENCIA:
            obj, en_refugio = mundo.objetivo_alcanzable(ev_s.celda)
            origen = "oyó" if ev_s.fuente == "oido" else f"alerta de Z{ev_s.emisor}:"
            opciones.append(Opcion(ASEDIAR if en_refugio else INVESTIGAR, obj,
                                   60 * p_s - 0.4 * distancia(self.celda, obj),
                                   f"{origen} {ev_s.detalle} en {ev_s.celda}", ev_s))
        opciones.append(Opcion(EXPLORAR, None, 10.0, "sin evidencias: explora su zona"))
        mejor = max(opciones, key=lambda o: o.utilidad)
        actual = next((o for o in opciones if o.estado == self.estado), None)
        if actual is not None and actual is not mejor and mejor.utilidad < actual.utilidad + HISTERESIS:
            return actual
        return mejor

    def _opcion_protagonista(self, mundo, ev, p):
        obj, en_refugio = mundo.objetivo_alcanzable(ev.celda)
        visible = ev.fuente == "vista" and ev.t >= mundo.t - 1e-6
        u = 90 * p + (10 if visible else 0) - 0.3 * distancia(self.celda, obj)
        hace = mundo.t - ev.t
        if visible:
            motivo = f"ve a {mundo.nombre_protagonista}"
        elif ev.fuente == "mensaje":
            motivo = f"alerta de Z{ev.emisor}: {mundo.nombre_protagonista} en {ev.celda} (hace {hace:.1f}s)"
        else:
            motivo = f"último avistamiento en {ev.celda} (hace {hace:.1f}s)"
        if en_refugio:
            return Opcion(ASEDIAR, obj, u, f"{mundo.nombre_protagonista} se refugió: asedia la puerta", ev)
        estado = PERSEGUIR
        if mundo.coordinado:
            rango, total = mundo.rango_aproximacion(self, ev.celda)
            if rango > 0 and distancia(self.celda, ev.celda) > 2.5:
                estado = INTERCEPTAR
                obj = mundo.celda_flanco(ev, rango, self)
                motivo += f" · coordina flanco {rango}/{total - 1}"
        return Opcion(estado, obj, u, motivo, ev)

    def adoptar(self, mundo, op):
        t = mundo.t
        obj = op.objetivo
        if op.estado == EXPLORAR:
            obj = self.objetivo if (self.estado == EXPLORAR and self.objetivo is not None) else self.elegir_exploracion(mundo)
        if op.estado != self.estado:
            self.cambios_plan += 1
            self.necesita_plan = True
            self.memoria.objetivos.append((round(t, 1), op.estado, obj, op.motivo))
            mundo.registrar("plan", f"{self.nombre}: {self.estado} → {op.estado} ({op.motivo})")
        elif obj != self.objetivo and (self.objetivo is None or obj is None or manhattan(obj, self.objetivo) >= 2):
            self.necesita_plan = True
        self.estado, self.objetivo, self.motivo = op.estado, obj, op.motivo
        self.utilidad, self.evidencia_actual = op.utilidad, op.evidencia

    def elegir_exploracion(self, mundo):
        t = mundo.t
        if self.zona_busqueda is not None and t - self.zona_busqueda[1] < 12:
            c = mundo.celda_cercana_aleatoria(self.zona_busqueda[0], 6, self.rng)
            if c is not None:
                return c
        radio = 2 if self.rol == "explorador" else 3
        sx, sy = self.sector_casa
        mi = mundo.sector_de(self.celda)
        mejor, mejor_p = None, -1e9
        for s in mundo.sectores:
            if abs(s[0] - sx) > radio or abs(s[1] - sy) > radio:
                continue
            antig = min(t - self.memoria.visitas.get(s, -60.0), 60.0)
            p = antig - 2.0 * (abs(s[0] - mi[0]) + abs(s[1] - mi[1])) + self.rng.random() * 5
            if p > mejor_p:
                mejor, mejor_p = s, p
        if mejor is None:
            return None
        return mundo.celda_en_sector(mejor, self.rng)

    # ================================================================ planificación
    def planificar(self, mundo):
        if self.objetivo is None or self.celda == self.objetivo:
            self.ruta = []
            return
        necesita = self.necesita_plan or not self.ruta
        if (not necesita and self.estado in (PERSEGUIR, INTERCEPTAR) and self.ruta[-1] != self.objetivo
                and mundo.t - self.t_ultimo_plan >= 0.8):
            necesita = True
        if not necesita:
            return
        bloqueadas = frozenset(self.memoria.barricadas)
        evitar = self.evitar if mundo.t - self.t_evitar < 2.0 else frozenset()
        if evitar:                     # atasco percibido: rodea a los vecinos detenidos
            bloqueadas = bloqueadas | evitar
        vecinos = mundo.grafo.funcion_vecinos(IMPASABLE_INFECTADO, bloqueadas,
                                              mundo.penalizacion_para(self))
        res = mundo.buscar(self, self.celda, self.objetivo, vecinos)
        self.ultima_busqueda = res
        self.t_ultimo_plan = mundo.t
        self.necesita_plan = False
        self.planes += 1
        if res.encontrado:
            self.ruta = res.camino[1:]
        elif evitar:                   # bloqueo temporal: no descarta la evidencia
            self.ruta = []
            if self.estado == EXPLORAR:
                self.objetivo = None
        else:
            self.ruta = []
            mundo.registrar("plan", f"{self.nombre}: {self.objetivo} inalcanzable según su mapa; descarta")
            if self.evidencia_actual is not None:
                self.memoria.descartar(self.evidencia_actual.celda, mundo.t, "inalcanzable")
            self.objetivo = None

    # ================================================================ ejecución
    def mover(self, mundo, dt):
        protagonista = mundo.protagonista
        if manhattan(self.celda, protagonista.celda) <= 1:
            self.orientacion = (protagonista.celda[0] - self.celda[0], protagonista.celda[1] - self.celda[1]) if protagonista.celda != self.celda else self.orientacion
            self.frac = 0.0
            return
        if not self.ruta:
            self.frac = 0.0
            self.t_giro += dt
            if self.t_giro > 1.2:                   # sin ruta: mira alrededor
                self.t_giro = 0.0
                self.orientacion = GIROS[(GIROS.index(self.orientacion) + 1) % 4] if self.orientacion in GIROS else GIROS[0]
            return
        sig = self.ruta[0]
        if sig in mundo.barricadas:                 # choque físico: percepción por contacto
            if sig not in self.memoria.barricadas:
                self._descubrir_barricada(mundo, sig, "choca con")
            self.ruta = []
            self.necesita_plan = True
            self.t_pensar = 0.0
            return
        if sig == protagonista.celda:
            return
        if mundo.coordinado and mundo.ocupada(sig, self):
            self.espera += dt
            if self.espera > 0.6:
                self.espera = 0.0
                self.evitar = frozenset(z.celda for z in mundo.infectados
                                        if z is not self and manhattan(z.celda, self.celda) <= 2)
                self.t_evitar = mundo.t
                self.ruta = []
                self.necesita_plan = True
                self.t_pensar = 0.0
            return
        self.espera = 0.0
        self.t_mov += dt
        necesario = (1 + 0.4 * (mundo.grafo.costo(sig) - 1)) / self.velocidad()
        self.frac = min(1.0, self.t_mov / necesario)
        if self.t_mov >= necesario:
            self.orientacion = (sig[0] - self.celda[0], sig[1] - self.celda[1])
            self.celda = sig
            self.ruta.pop(0)
            self.t_mov = 0.0
            self.frac = 0.0
            self.memoria.visitas[mundo.sector_de(sig)] = mundo.t


class Superviviente:
    """Superviviente de la radio: vigila la puerta, distrae a la horda y guía a la protagonista."""
    tipo_agente = "superviviente"
    id = 0
    rol = "superviviente"

    def __init__(self, celda, nombre="Iván"):
        self.nombre = nombre
        self.celda = celda
        self.orientacion = (0, 1)
        self.estado = "VIGILAR"
        self.objetivo = None
        self.motivo = "vigila la puerta del refugio"
        self.ultima_busqueda = None
        self.ruta = []
        self.memoria = Memoria()
        self.senuelos = SENUELOS_SUPERVIVIENTE
        self.enfriamiento = 0.0
        self.t_pensar = 0.0
        self.planes = 0
        self.cambios_plan = 0
        self.percepcion = {"infectados_en_puerta": 0, "integridad": 100}

    def actualizar(self, mundo, dt):
        self.enfriamiento -= dt
        self.t_pensar -= dt
        if self.t_pensar <= 0:
            self.t_pensar = 0.5
            self.pensar(mundo)

    def pensar(self, mundo):
        puntos = mundo.ciudad.puntos_ataque
        amenaza = [z for z in mundo.infectados if any(manhattan(z.celda, p) <= 3 for p in puntos)]
        self.percepcion = {"infectados_en_puerta": len(amenaza), "integridad": round(mundo.integridad)}
        anterior = self.estado
        if amenaza and (len(amenaza) >= 2 or mundo.integridad < 70):
            self.estado = "DEFENDER"
            self.motivo = f"oye golpes de {len(amenaza)} infectados en la puerta"
            if self.senuelos > 0 and self.enfriamiento <= 0:
                celda = self.elegir_alarma(mundo)
                if celda is not None:
                    self.senuelos -= 1
                    self.enfriamiento = ENFRIAMIENTO_ALARMA
                    mundo.crear_senuelo(celda, "alarma de auto", self)
                    mundo.radio_a_protagonista(f"Activé la alarma de un auto en {celda} para alejarlos. Me quedan {self.senuelos}.")
        elif mundo.protagonista.instalando:
            self.estado = "ASISTIR"
            self.motivo = "ayuda a instalar la batería"
        else:
            self.estado = "VIGILAR"
            self.motivo = "vigila la puerta del refugio"
        if anterior != self.estado:
            self.cambios_plan += 1
            mundo.registrar("plan", f"{self.nombre} (superviviente): {anterior} → {self.estado} ({self.motivo})")

    def elegir_alarma(self, mundo):
        """Dijkstra de fuente única desde la puerta: elige un auto lejano (en costo de ruta) de la
        puerta y de la protagonista, para que la horda se aleje sin ir hacia ella."""
        origen = mundo.ciudad.puntos_ataque[0]
        vecinos = mundo.grafo.funcion_vecinos(IMPASABLE_INFECTADO, frozenset(mundo.barricadas))
        dist, n, ms = dijkstra_todos(origen, vecinos, limite=30)
        self.planes += 1
        candidatos = [c for c, d in dist.items() if 12 <= d <= 30]
        con_auto = [c for c in candidatos
                    if any(mundo.grafo.dentro(v) and mundo.grafo.terreno(v) == AUTO
                           for v in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)))]
        pool = con_auto or candidatos
        if not pool:
            return None
        protagonista = mundo.protagonista.celda

        def puntaje(c):
            cerca = sum(1 for z in mundo.infectados if manhattan(z.celda, c) <= 4)
            return (dist[c] + 0.8 * manhattan(c, protagonista) - 3 * cerca, -c[0], -c[1])
        mejor = max(pool, key=puntaje)
        self.objetivo = mejor
        self.ultima_busqueda = ResultadoBusqueda("Dijkstra", "fuente única, sin destino", origen, mejor, [],
                                                 dist[mejor], n, n, 0, 0, ms)
        mundo.registrar_busqueda(self, self.ultima_busqueda, sombra=False)
        return mejor


def vecinos_comunicacion(mundo):
    def vecinos_de(agente):
        return [z for z in mundo.infectados
                if z is not agente and distancia(z.celda, agente.celda) <= RADIO_COMUNICACION]
    return vecinos_de
