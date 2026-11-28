"""Entorno del juego: reglas, eventos, escenas y registro. No depende de Pygame (se puede
simular sin ventana para pruebas y experimentos)."""
import csv
import json
import math
import os
import random
from collections import deque

from .agentes import (ASEDIAR, INTERCEPTAR, PERSEGUIR, Infectado, Superviviente,
                      vecinos_comunicacion)
from .busqueda import buscar as ejecutar_busqueda
from .busqueda import manhattan
from .comunicacion import propagar_alerta
from .config import (PERSONAJES, ALCANCE_LANZAMIENTO, DANO_MORDIDA, DANO_PUERTA, DURACION_PORTON,
                     ENFRIAMIENTO_MORDIDA, ESCOMBROS, IMPASABLE_HUMANO, IMPASABLE_INFECTADO,
                     INTEGRIDAD_REFUGIO, INTERIOR, CALLE, MAX_INFECTADOS, PERIODO_REFUERZOS,
                     PORTON, PORTON_ABIERTO, PROFUNDIDAD_ALERTA, PUERTA_METAL, PULSOS_SENUELO,
                     RADIO_COORDINACION, RADIO_SENUELO, RUIDO_BARRICADA, RUIDO_INSTALACION,
                     RUIDO_PROTAGONISTA, RUIDO_PUERTA_METAL, RUIDO_VIDRIOS, TIEMPO_INSTALACION, VEL_PROTAGONISTA,
                     VIDRIOS)
from .jugador import Entrada, Protagonista
from .mapa import generar_ciudad
from .percepcion import Sonido, distancia, linea_de_vision

SECTOR = 8
ESCENAS = {
    1: ("Ciudad silenciosa", "Muévete en silencio (Ctrl). Los infectados exploran sin saber dónde estás."),
    2: ("La farmacia", "La puerta metálica hace ruido: los cercanos investigan y transmiten alertas."),
    3: ("La horda", "Un grupo bloquea el cruce. Observa cómo reparten las aproximaciones."),
    4: ("El refugio", "Instala la batería (mantén E junto a la radio). Usa señuelos (Q) si asedian."),
    5: ("Extracción", "La señal abrió el portón por tiempo limitado. ¡Corre a la extracción!"),
}
OBJETOS = ("medicamentos", "combustible", "bateria")


class Acumulado:
    def __init__(self):
        self.n = 0
        self.nodos = 0
        self.ms = 0.0
        self.costo = 0.0
        self.reaperturas = 0

    def agregar(self, r):
        self.n += 1
        self.nodos += r.expandidos
        self.ms += r.tiempo_ms
        self.reaperturas += r.reaperturas
        if math.isfinite(r.costo):
            self.costo += r.costo

    def medias(self):
        if self.n == 0:
            return 0, 0.0, 0.0
        return self.nodos / self.n, self.ms / self.n, self.costo / self.n


class Mundo:
    def __init__(self, semilla=7, ancho=52, alto=38, coordinado=True, algoritmo="A*",
                 poblar=True, ciudad=None, comparacion_sombra=True, protagonista="Luisa"):
        self.semilla = semilla
        self.rng = random.Random(semilla)
        self.ciudad = ciudad if ciudad is not None else generar_ciudad(ancho, alto, semilla)
        self.grafo = self.ciudad.grafo
        self.t = 0.0
        self.coordinado = coordinado
        self.algoritmo = algoritmo
        self.comparacion_sombra = comparacion_sombra
        self.seleccionado = None
        self.nombre_protagonista = protagonista
        self.nombre_superviviente = next((n for n in PERSONAJES if n != protagonista), "Iván")
        self.protagonista = Protagonista(self.ciudad.inicio, protagonista)
        self.items = dict(self.ciudad.items)
        self.infectados = []
        self._sig_id = 1
        self.superviviente = None
        if self.ciudad.radio is not None:
            self.superviviente = Superviviente(self._celda_superviviente(), self.nombre_superviviente)
        self.sonidos = []
        self._sig_sonido = 0
        self.ultimo_id_sonido = -1
        self.senuelos_activos = []
        self.barricadas = set()
        self.eventos = deque(maxlen=400)
        self.eventos_todos = []
        self.busquedas = []
        self.stats = {"A*": Acumulado(), "Dijkstra": Acumulado()}
        self.sombra = {"A*": Acumulado(), "Dijkstra": Acumulado()}
        self.comparaciones = 0
        self.discrepancias = 0
        self.ultima_comparacion = None
        self.enlaces = []
        self.mensajes_enviados = 0
        self.difusiones = 0
        self.integridad = INTEGRIDAD_REFUGIO
        self.radio_activa = False
        self.porton_abierto = False
        self.porton_hasta = 0.0
        self.reintento_senal = None
        self.estado = "jugando"
        self.motivo_fin = ""
        self.escena = 1
        self.horda_liberada = False
        self.t_refuerzos = PERIODO_REFUERZOS
        self.mensajes_radio = deque(maxlen=5)
        self._t_puerta = -9.0
        self._t_ruido_inst = 0.0
        self._t_aviso = -9.0
        self.metricas = {"t_primera_deteccion": None, "perseguidores": set(), "max_apilados": 1,
                         "t_compartido": 0.0, "cobertura_suma": 0.0, "cobertura_t": 0.0,
                         "mordidas": 0}
        self._calcular_zona()
        self.registrar("escena", f"Escena 1 · {ESCENAS[1][0]}")
        if poblar:
            self.poblar()
        if self.ciudad.radio is not None:
            self.radio_a_protagonista(f"{protagonista}, aquí {self.nombre_superviviente} desde el refugio. "
                                      "Necesito medicamentos, combustible y la batería del taller.")

    # ================================================================ utilidades de mapa
    def _celda_superviviente(self):
        rx, ry = self.ciudad.radio
        for c in ((rx, ry + 1), (rx + 1, ry), (rx - 1, ry), (rx, ry - 1)):
            if c in self.ciudad.refugio_interior:
                return c
        return self.ciudad.radio

    def _calcular_zona(self):
        """Componente del grafo transitable por infectados (con el estado actual del portón)."""
        g = self.grafo
        celdas = [(x, y) for y in range(g.alto) for x in range(g.ancho)
                  if g.celdas[y][x] not in IMPASABLE_INFECTADO]
        if self.ciudad.cruce_central is not None:
            vec = g.funcion_vecinos(IMPASABLE_INFECTADO)
            zona = {self.ciudad.cruce_central}
            pila = [self.ciudad.cruce_central]
            while pila:
                u = pila.pop()
                for v, _ in vec(u):
                    if v not in zona:
                        zona.add(v)
                        pila.append(v)
        else:
            zona = set(celdas)
        self.zona_infectados = zona
        self.sectores = {}
        for c in sorted(zona):
            self.sectores.setdefault(self.sector_de(c), []).append(c)

    @staticmethod
    def sector_de(c):
        return (c[0] // SECTOR, c[1] // SECTOR)

    def celda_en_sector(self, sector, rng):
        return rng.choice(self.sectores[sector])

    def celda_libre_cercana(self, celda, radio=6):
        if celda in self.zona_infectados:
            return celda
        for r in range(1, radio + 1):
            anillo = [(celda[0] + dx, celda[1] + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                      if max(abs(dx), abs(dy)) == r]
            anillo.sort(key=lambda c: (distancia(c, celda), c))
            for c in anillo:
                if c in self.zona_infectados and c not in self.ciudad.refugio_interior:
                    return c
        return None

    def celda_cercana_aleatoria(self, centro, radio, rng):
        for _ in range(25):
            c = (centro[0] + rng.randint(-radio, radio), centro[1] + rng.randint(-radio, radio))
            if c in self.zona_infectados:
                return c
        return None

    def objetivo_alcanzable(self, celda):
        """Traduce una evidencia a una celda que un infectado puede alcanzar.
        Si está dentro del refugio, el objetivo es la puerta (asedio)."""
        if celda in self.ciudad.refugio_interior or celda in self.ciudad.puertas_refugio:
            return min(self.ciudad.puntos_ataque, key=lambda p: (distancia(p, celda), p)), True
        c = self.celda_libre_cercana(celda)
        return (c if c is not None else celda), False

    def ocupada(self, celda, excepto=None):
        return any(z.celda == celda for z in self.infectados if z is not excepto)

    # ================================================================ coordinación
    def rango_aproximacion(self, agente, celda_protagonista):
        grupo = [z for z in self.infectados if z is agente or (
            z.estado in (PERSEGUIR, INTERCEPTAR)
            and distancia(z.celda, agente.celda) <= RADIO_COORDINACION)]
        grupo.sort(key=lambda z: (manhattan(z.celda, celda_protagonista), z.id))
        return grupo.index(agente), len(grupo)

    def celda_flanco(self, ev, rango, agente):
        d = ev.direccion
        if d == (0, 0):
            vx, vy = ev.celda[0] - agente.celda[0], ev.celda[1] - agente.celda[1]
            d = ((1 if vx > 0 else -1), 0) if abs(vx) >= abs(vy) else (0, (1 if vy > 0 else -1))
        p = (-d[1], d[0])
        desplazamientos = [(4 * d[0], 4 * d[1]), (2 * d[0] + 3 * p[0], 2 * d[1] + 3 * p[1]),
                           (2 * d[0] - 3 * p[0], 2 * d[1] - 3 * p[1]), (3 * p[0], 3 * p[1]),
                           (-3 * p[0], -3 * p[1]), (-3 * d[0], -3 * d[1])]
        o = desplazamientos[(rango - 1) % len(desplazamientos)]
        c = self.celda_libre_cercana((ev.celda[0] + o[0], ev.celda[1] + o[1]), 4)
        return c if c is not None else self.objetivo_alcanzable(ev.celda)[0]

    def penalizacion_para(self, agente):
        """Costo extra >= 0 en celdas ocupadas o reservadas por otros (evita concentrarse)."""
        if not self.coordinado:
            return None
        pen = {}
        for z in self.infectados:
            if z is agente or distancia(z.celda, agente.celda) > RADIO_COORDINACION:
                continue
            pen[z.celda] = pen.get(z.celda, 0) + 5
            if z.ruta:
                pen[z.ruta[0]] = pen.get(z.ruta[0], 0) + 3
        return pen

    def difundir(self, emisor, mensaje):
        if not self.coordinado or not isinstance(emisor, Infectado):
            return 0
        enlaces, visitados = [], set()
        alcanzados = propagar_alerta(emisor, mensaje, PROFUNDIDAD_ALERTA, visitados,
                                     vecinos_comunicacion(self), enlaces)
        for a, b in enlaces:
            self.enlaces.append((a.celda, b.celda, self.t))
        self.difusiones += 1
        self.mensajes_enviados += len(enlaces)
        if alcanzados > 1:
            self.registrar("mensaje", f"{emisor.nombre} difunde alerta de {self.nombre_protagonista if mensaje.tipo == 'protagonista' else mensaje.tipo} {mensaje.celda}: "
                                      f"{alcanzados - 1} receptores (prof. ≤ {PROFUNDIDAD_ALERTA})")
        return alcanzados - 1

    # ================================================================ búsqueda y registro
    def buscar(self, agente, origen, destino, vecinos):
        guardar = agente is self.seleccionado
        res = ejecutar_busqueda(self.algoritmo, origen, destino, vecinos, guardar)
        self.registrar_busqueda(agente, res, sombra=False)
        if self.comparacion_sombra:
            otro = "Dijkstra" if self.algoritmo == "A*" else "A*"
            r2 = ejecutar_busqueda(otro, origen, destino, vecinos)
            self.registrar_busqueda(agente, r2, sombra=True)
            self.comparaciones += 1
            if not (r2.costo == res.costo or abs(r2.costo - res.costo) < 1e-9):
                self.discrepancias += 1
            if agente is self.seleccionado:
                self.ultima_comparacion = (res, r2) if res.algoritmo == "A*" else (r2, res)
        return res

    def registrar_busqueda(self, agente, res, sombra):
        (self.sombra if sombra else self.stats)[res.algoritmo].agregar(res)
        if len(self.busquedas) < 60000:
            self.busquedas.append({
                "t": round(self.t, 2), "agente": agente.nombre, "estado": agente.estado,
                "algoritmo": res.algoritmo, "sombra": int(sombra), "origen": res.origen,
                "destino": res.destino, "costo": res.costo, "longitud": len(res.camino),
                "expandidos": res.expandidos, "generados": res.generados,
                "reaperturas": res.reaperturas, "max_frontera": res.max_frontera,
                "tiempo_ms": round(res.tiempo_ms, 4)})

    def comparar_ahora(self, agente):
        """Ejecuta Dijkstra y A* sobre la consulta actual del agente (mismo grafo, mismos costos)."""
        if not isinstance(agente, Infectado) or agente.objetivo is None or agente.celda == agente.objetivo:
            return None
        vec = self.grafo.funcion_vecinos(IMPASABLE_INFECTADO, frozenset(agente.memoria.barricadas),
                                         self.penalizacion_para(agente))
        a = ejecutar_busqueda("A*", agente.celda, agente.objetivo, vec)
        d = ejecutar_busqueda("Dijkstra", agente.celda, agente.objetivo, vec)
        self.ultima_comparacion = (a, d)
        self.registrar("comparacion", f"{agente.nombre}: A* {a.expandidos} nodos {a.tiempo_ms:.2f} ms costo {a.costo} | "
                                      f"Dijkstra {d.expandidos} nodos {d.tiempo_ms:.2f} ms costo {d.costo}")
        return a, d

    def registrar(self, tipo, texto):
        e = (round(self.t, 1), tipo, texto)
        self.eventos.append(e)
        if len(self.eventos_todos) < 30000:
            self.eventos_todos.append(e)

    def radio_a_protagonista(self, texto):
        self.mensajes_radio.append((self.t, texto))
        self.registrar("radio", texto)

    # ================================================================ sonidos y acciones
    def emitir_sonido(self, celda, radio, intensidad, tipo, emisor=None):
        s = Sonido(self._sig_sonido, celda, radio, intensidad, tipo, self.t, emisor)
        self._sig_sonido += 1
        self.ultimo_id_sonido = s.id
        self.sonidos.append(s)
        return s

    def crear_senuelo(self, celda, tipo, fuente, radio=RADIO_SENUELO, pulsos=PULSOS_SENUELO):
        self.senuelos_activos.append({"celda": celda, "pulsos": pulsos, "t_sig": self.t,
                                      "tipo": tipo, "radio": radio, "fuente": fuente})
        nombre = getattr(fuente, "nombre", str(fuente))
        self.registrar("senuelo", f"{nombre} activa un señuelo sonoro ({tipo}) en {celda}")

    def colocar_barricada(self, celda):
        self.barricadas.add(celda)
        self.emitir_sonido(celda, RUIDO_BARRICADA, 0.7, "golpes de madera")
        self.registrar("entorno", f"Barricada colocada en {celda} (los infectados aún no lo saben)")

    def agregar_infectado(self, celda, rol):
        z = Infectado(self._sig_id, celda, rol, self)
        self._sig_id += 1
        self.infectados.append(z)
        return z

    # ================================================================ población
    def _celdas_lejanas(self, minimo):
        m = self.protagonista.celda
        return [c for c in sorted(self.zona_infectados)
                if manhattan(c, m) >= minimo and self.grafo.terreno(c) in (CALLE, ESCOMBROS, VIDRIOS)
                and c not in self.ciudad.refugio_interior]

    def poblar(self):
        candidatos = self._celdas_lejanas(18)
        sectores = {}
        for c in candidatos:
            sectores.setdefault(self.sector_de(c), []).append(c)
        claves = sorted(sectores)
        self.rng.shuffle(claves)
        ocupadas = set()
        for i, s in enumerate(claves[:12]):
            c = self.rng.choice(sectores[s])
            if c in ocupadas:
                continue
            ocupadas.add(c)
            self.agregar_infectado(c, "perseguidor" if i % 3 == 2 else "explorador")
        cruce = self.ciudad.cruce_central
        if cruce is not None and manhattan(cruce, self.protagonista.celda) >= 16:
            for c in self._grupo_alrededor(cruce, 3, ocupadas):
                self.agregar_infectado(c, "explorador")

    def _grupo_alrededor(self, centro, n, ocupadas):
        res = []
        cola = deque([centro])
        vistos = {centro}
        while cola and len(res) < n:
            u = cola.popleft()
            if u in self.zona_infectados and u not in ocupadas and not self.ocupada(u) and u != self.protagonista.celda:
                res.append(u)
                ocupadas.add(u)
            for v in ((u[0] + 1, u[1]), (u[0] - 1, u[1]), (u[0], u[1] + 1), (u[0], u[1] - 1)):
                if v not in vistos and v in self.zona_infectados:
                    vistos.add(v)
                    cola.append(v)
        return res

    def liberar_horda(self):
        self.horda_liberada = True
        if not self.ciudad.puntos_ataque:
            return
        p = self.ciudad.puntos_ataque[0]
        medio = ((self.protagonista.celda[0] + p[0]) / 2, (self.protagonista.celda[1] + p[1]) / 2)
        candidatos = [c for c in self._celdas_lejanas(10)]
        if not candidatos:
            return
        centro = min(candidatos, key=lambda c: (distancia(c, medio), c))
        grupo = self._grupo_alrededor(centro, 6, set())
        for i, c in enumerate(grupo):
            self.agregar_infectado(c, "perseguidor" if i % 2 else "explorador")
        self.registrar("escena", f"Una horda de {len(grupo)} infectados ocupa el cruce {centro}")

    def _refuerzos(self, dt):
        if self.ciudad.radio is None:
            return
        self.t_refuerzos -= dt
        if self.t_refuerzos > 0 or len(self.infectados) >= MAX_INFECTADOS:
            return
        self.t_refuerzos = PERIODO_REFUERZOS
        candidatos = [c for c in self._celdas_lejanas(18) if not self.ocupada(c)
                      and not (distancia(c, self.protagonista.celda) < 10 and linea_de_vision(self.grafo, c, self.protagonista.celda))]
        if candidatos:
            c = self.rng.choice(candidatos)
            z = self.agregar_infectado(c, "perseguidor" if self.rng.random() < 0.4 else "explorador")
            self.registrar("entorno", f"Llega un infectado ({z.rol}) desde las afueras: {z.nombre}")

    # ================================================================ portón y radio
    def activar_radio(self):
        self.radio_activa = True
        self.registrar("escena", "¡Radio activada! La señal abre la ruta de escape.")
        self.radio_a_protagonista("¡Señal enviada! El portón de extracción se abre por 90 s. ¡Corre!")
        self.abrir_porton()

    def abrir_porton(self):
        for c in self.ciudad.porton:
            self.grafo.fijar(c, PORTON_ABIERTO)
        self.porton_abierto = True
        self.porton_hasta = self.t + DURACION_PORTON
        self.reintento_senal = None
        self._calcular_zona()
        if self.ciudad.porton:
            self.crear_senuelo(self.ciudad.porton[0], "sirena del portón", "Portón", radio=16, pulsos=3)

    def _porton(self):
        if self.porton_abierto and self.t >= self.porton_hasta:
            ocup = [c for c in self.ciudad.porton if c == self.protagonista.celda or self.ocupada(c)]
            if not ocup:
                for c in self.ciudad.porton:
                    self.grafo.fijar(c, PORTON)
                self.porton_abierto = False
                self.reintento_senal = self.t + 20
                self._calcular_zona()
                self.radio_a_protagonista("El portón se cerró. Reenviaré la señal en 20 s.")
        elif self.radio_activa and not self.porton_abierto and self.reintento_senal and self.t >= self.reintento_senal:
            self.radio_a_protagonista("Señal reenviada: el portón vuelve a abrirse.")
            self.abrir_porton()

    # ================================================================ paso de simulación
    def actualizar(self, dt, entrada=None):
        if self.estado != "jugando":
            return
        self.t += dt
        self._actualizar_protagonista(dt, entrada or Entrada())
        for s in self.senuelos_activos:
            if self.t >= s["t_sig"] and s["pulsos"] > 0:
                self.emitir_sonido(s["celda"], s["radio"], 1.0, s["tipo"], s["fuente"])
                s["pulsos"] -= 1
                s["t_sig"] += 1.0
        self.senuelos_activos = [s for s in self.senuelos_activos if s["pulsos"] > 0]
        for z in self.infectados:
            z.actualizar(self, dt)
        if self.superviviente is not None:
            self.superviviente.actualizar(self, dt)
        self._mordidas()
        self._asedio(dt)
        self._escenas()
        self._porton()
        self._refuerzos(dt)
        self.sonidos = [s for s in self.sonidos if self.t - s.t < 1.5]
        self.enlaces = [e for e in self.enlaces if self.t - e[2] < 1.0]
        self._metricas(dt)
        if self.protagonista.salud <= 0:
            self._fin("derrota", f"{self.nombre_protagonista} fue {'alcanzado' if self.nombre_protagonista == 'Iván' else 'alcanzada'} por los infectados.")
        elif self.integridad <= 0:
            self._fin("derrota", "Los infectados derribaron la puerta: el refugio quedó inutilizado.")
        elif self.protagonista.celda in self.ciudad.extraccion:
            self._fin("victoria", f"{self.nombre_protagonista} llegó al punto de extracción. ¡Sobrevivió!")

    def _fin(self, estado, motivo):
        self.estado = estado
        self.motivo_fin = motivo
        self.registrar("fin", motivo)

    def _actualizar_protagonista(self, dt, e):
        m = self.protagonista
        m.modo = e.modo
        m.espera = max(m.espera - dt, -1.0)
        m.instalando = False
        g = self.grafo
        if e.direccion and m.espera <= 0:
            m.orientacion = e.direccion
            dest = (m.celda[0] + e.direccion[0], m.celda[1] + e.direccion[1])
            if g.transitable(dest, IMPASABLE_HUMANO, self.barricadas) and not self.ocupada(dest):
                m.previa, m.celda, m.direccion = m.celda, dest, e.direccion
                m.pasos += 1
                m.duracion_paso = (1 + 0.4 * (g.costo(dest) - 1)) / VEL_PROTAGONISTA[m.modo]
                m.espera = m.duracion_paso
                terreno = g.terreno(dest)
                ruido = RUIDO_PROTAGONISTA[m.modo]
                tipo = "carrera" if m.modo == "correr" else "pasos"
                if terreno == VIDRIOS:
                    ruido += RUIDO_VIDRIOS
                    tipo = "vidrios rotos"
                if ruido > 0:
                    self.emitir_sonido(dest, ruido, 1.0 if m.modo == "correr" else 0.8, tipo, m)
                if terreno == PUERTA_METAL and self.t - self._t_puerta > 2:
                    self._t_puerta = self.t
                    self.emitir_sonido(dest, RUIDO_PUERTA_METAL, 1.0, "puerta metálica", m)
                    self.registrar("ruido", f"La puerta metálica chirría en {dest} (radio {RUIDO_PUERTA_METAL:.0f})")
                if dest in self.items:
                    obj = self.items.pop(dest)
                    m.inventario.add(obj)
                    self.registrar("objeto", f"{self.nombre_protagonista} recoge: {obj}")
                    faltan = [o for o in OBJETOS if o not in m.inventario]
                    self.radio_a_protagonista(f"¡Bien, {obj}! " + (f"Faltan: {', '.join(faltan)}." if faltan
                                                          else "Tienes todo: vuelve al refugio e instala la batería."))
        elif not e.direccion and m.espera <= 0:
            m.direccion = (0, 0)
            m.previa = m.celda

        if e.senuelo_en is not None and m.senuelos > 0:
            c = e.senuelo_en
            if g.dentro(c) and not g.es_opaco(c) and distancia(c, m.celda) <= ALCANCE_LANZAMIENTO:
                m.senuelos -= 1
                self.crear_senuelo(c, "alarma", self.nombre_protagonista)
        if e.barricada and m.barricadas > 0:
            c = (m.celda[0] + m.orientacion[0], m.celda[1] + m.orientacion[1])
            if (g.transitable(c, IMPASABLE_HUMANO, self.barricadas) and g.terreno(c) in (CALLE, ESCOMBROS, VIDRIOS, INTERIOR)
                    and not self.ocupada(c) and c not in self.items and c not in self.ciudad.puntos_ataque):
                m.barricadas -= 1
                self.colocar_barricada(c)
        if e.instalar and self.ciudad.radio is not None and not self.radio_activa:
            r = self.ciudad.radio
            if max(abs(m.celda[0] - r[0]), abs(m.celda[1] - r[1])) <= 1:
                if all(o in m.inventario for o in OBJETOS):
                    m.instalando = True
                    ayuda = 1.25 if self.superviviente is not None else 1.0
                    m.progreso_instalacion += dt * ayuda
                    self._t_ruido_inst -= dt
                    if self._t_ruido_inst <= 0:
                        self._t_ruido_inst = 1.5
                        self.emitir_sonido(r, RUIDO_INSTALACION, 0.7, "golpes metálicos", m)
                    if m.progreso_instalacion >= TIEMPO_INSTALACION:
                        self.activar_radio()
                elif self.t - self._t_aviso > 4:
                    self._t_aviso = self.t
                    faltan = [o for o in OBJETOS if o not in m.inventario]
                    self.radio_a_protagonista(f"Aún faltan: {', '.join(faltan)}.")

    def _mordidas(self):
        m = self.protagonista
        for z in self.infectados:
            if manhattan(z.celda, m.celda) <= 1 and z.cooldown_mordida <= 0:
                z.cooldown_mordida = ENFRIAMIENTO_MORDIDA
                m.salud -= DANO_MORDIDA
                m.dano_recibido += DANO_MORDIDA
                self.metricas["mordidas"] += 1
                self.registrar("ataque", f"{z.nombre} muerde a {self.nombre_protagonista} (salud {max(0, m.salud):.0f})")

    def _asedio(self, dt):
        puntos = self.ciudad.puntos_ataque
        if not puntos:
            return
        asediando = [z for z in self.infectados if z.estado == ASEDIAR and any(manhattan(z.celda, p) <= 1 for p in puntos)]
        if asediando:
            self.integridad = max(0.0, self.integridad - DANO_PUERTA * dt * len(asediando))

    def _escenas(self):
        if self.ciudad.radio is None:
            return
        m = self.protagonista
        nueva = self.escena
        far = self.ciudad.lugares.get("farmacia")
        if far and (any(manhattan(m.celda, p) <= 8 for p in far["puertas"]) or "medicamentos" in m.inventario):
            nueva = max(nueva, 2)
        if len(m.inventario) >= 2:
            nueva = max(nueva, 3)
        if len(m.inventario) >= 3:
            nueva = max(nueva, 4)
        if self.radio_activa:
            nueva = 5
        if nueva > self.escena:
            for e in range(self.escena + 1, nueva + 1):
                self.registrar("escena", f"Escena {e} · {ESCENAS[e][0]}")
                if e == 3 and not self.horda_liberada:
                    self.liberar_horda()
            self.escena = nueva

    def _metricas(self, dt):
        mt = self.metricas
        persiguiendo = [z for z in self.infectados if z.estado in (PERSEGUIR, INTERCEPTAR)]
        for z in persiguiendo:
            mt["perseguidores"].add(z.id)
        if mt["t_primera_deteccion"] is None and any(z.percepcion["ve_protagonista"] for z in self.infectados):
            mt["t_primera_deteccion"] = round(self.t, 2)
        conteo = {}
        for z in self.infectados:
            conteo[z.celda] = conteo.get(z.celda, 0) + 1
        if conteo:
            mt["max_apilados"] = max(mt["max_apilados"], max(conteo.values()))
            mt["t_compartido"] += dt * sum(n - 1 for n in conteo.values())
        cerca = [z for z in persiguiendo if manhattan(z.celda, self.protagonista.celda) <= 6]
        if len(cerca) >= 2:
            dirs = set()
            for z in cerca:
                dx, dy = z.celda[0] - self.protagonista.celda[0], z.celda[1] - self.protagonista.celda[1]
                dirs.add(("E" if dx > 0 else "O") if abs(dx) >= abs(dy) else ("S" if dy > 0 else "N"))
            mt["cobertura_suma"] += len(dirs) * dt
            mt["cobertura_t"] += dt

    def resumen_metricas(self):
        mt = self.metricas
        a_n, a_ms, _ = self.stats["A*"].medias()
        d_n, d_ms, _ = self.stats["Dijkstra"].medias()
        return {
            "semilla": self.semilla, "modo": "coordinado" if self.coordinado else "aislado",
            "t_simulado": round(self.t, 1), "estado": self.estado,
            "t_primera_deteccion": mt["t_primera_deteccion"],
            "perseguidores_unicos": len(mt["perseguidores"]),
            "max_infectados_misma_celda": mt["max_apilados"],
            "tiempo_celda_compartida_s": round(mt["t_compartido"], 2),
            "direcciones_aproximacion_media": round(mt["cobertura_suma"] / mt["cobertura_t"], 3) if mt["cobertura_t"] else 0,
            "mordidas": mt["mordidas"], "dano_recibido": self.protagonista.dano_recibido,
            "mensajes": self.mensajes_enviados, "difusiones": self.difusiones,
            "cambios_plan": sum(z.cambios_plan for z in self.infectados),
            "busquedas": self.stats["A*"].n + self.stats["Dijkstra"].n,
            "astar_nodos_medios": round(a_n, 1), "astar_ms_medio": round(a_ms, 4),
            "dijkstra_nodos_medios": round(d_n, 1), "dijkstra_ms_medio": round(d_ms, 4),
            "objetos": len(self.protagonista.inventario), "radio_activa": self.radio_activa,
            "integridad": round(self.integridad, 1),
        }

    # ================================================================ persistencia
    def guardar_registros(self, carpeta, etiqueta=""):
        os.makedirs(carpeta, exist_ok=True)
        base = os.path.join(carpeta, f"partida_s{self.semilla}{etiqueta}")
        if self.busquedas:
            with open(base + "_busquedas.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(self.busquedas[0].keys()))
                w.writeheader()
                w.writerows(self.busquedas)
        with open(base + "_eventos.txt", "w", encoding="utf-8") as f:
            for t, tipo, texto in self.eventos_todos:
                f.write(f"[{t:7.1f}] {tipo:<11} {texto}\n")
        with open(base + "_resumen.json", "w", encoding="utf-8") as f:
            json.dump(self.resumen_metricas(), f, ensure_ascii=False, indent=2)
        return base
