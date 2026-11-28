"""El último refugio — interfaz gráfica (Pygame).

Ejecutar:  python juego.py [--semilla 7] [--aislado] [--dijkstra] [--ancho 52 --alto 38]

La lógica del juego y de los agentes está en el paquete `refugio` (independiente de Pygame);
este archivo solo dibuja, lee el ratón/teclado y traduce las órdenes de la protagonista.
"""
import argparse
import math
import os
import random
import sys

import pygame

from interfaz import graficos as G
from interfaz.estilo import (ACENTO, APAGADO, AVISO, AZUL, BORDE, COL_ESTADO, COL_EVENTO, COL_OBJETO,
                             DESC_ESTADO, FONDO, LUGAR_OBJETO, NOMBRE_OBJETO, OK, PANEL, PELIGRO,
                             ROSA, TENUE, TEXTO, Fuentes)
from interfaz.ui import UI
from refugio import config as C
from refugio.agentes import Infectado
from refugio.bot import PilotoAutomatico
from refugio.busqueda import a_estrella, manhattan
from refugio.config import IMPASABLE_HUMANO
from refugio.jugador import Entrada
from refugio.mundo import ESCENAS, OBJETOS, Mundo

if getattr(sys, "frozen", False):        # ejecutable de PyInstaller: logs junto al .exe
    AQUI = os.path.dirname(os.path.abspath(sys.executable))
else:
    AQUI = os.path.dirname(os.path.abspath(__file__))
PANEL_W = 400
BARRA_H = 98


class Navegador:
    """Mover a la protagonista con un clic: A* sobre el mapa real evitando infectados y barricadas."""

    def __init__(self):
        self.destino = None
        self.ruta = []
        self.t = 0.0

    def cancelar(self):
        self.destino = None
        self.ruta = []

    def fijar(self, mundo, celda):
        g = mundo.grafo
        if not g.transitable(celda, IMPASABLE_HUMANO, mundo.barricadas):
            cand = [(celda[0] + dx, celda[1] + dy) for dx in range(-2, 3) for dy in range(-2, 3)]
            cand = [c for c in cand if g.transitable(c, IMPASABLE_HUMANO, mundo.barricadas)]
            if not cand:
                return False
            celda = min(cand, key=lambda c: (manhattan(c, celda), c))
        self.destino = celda
        self._planificar(mundo)
        return bool(self.ruta)

    def _planificar(self, mundo):
        m = mundo.protagonista
        ocupadas = frozenset(z.celda for z in mundo.infectados)
        bloq = frozenset(mundo.barricadas)
        r = a_estrella(m.celda, self.destino, mundo.grafo.funcion_vecinos(IMPASABLE_HUMANO, bloq | ocupadas))
        if not r.encontrado:
            r = a_estrella(m.celda, self.destino, mundo.grafo.funcion_vecinos(IMPASABLE_HUMANO, bloq))
        self.ruta = r.camino[1:]
        self.t = 0.6

    def direccion(self, mundo, dt):
        if self.destino is None:
            return None
        m = mundo.protagonista
        while self.ruta and self.ruta[0] == m.celda:
            self.ruta.pop(0)
        if m.celda == self.destino:
            self.cancelar()
            return None
        self.t -= dt
        if not self.ruta or self.t <= 0 or mundo.ocupada(self.ruta[0]):
            self._planificar(mundo)
        if not self.ruta:
            return None
        sig = self.ruta[0]
        d = (sig[0] - m.celda[0], sig[1] - m.celda[1])
        if abs(d[0]) + abs(d[1]) != 1:
            self._planificar(mundo)
            return None
        return d


class Juego:
    def __init__(self, args):
        pygame.init()
        pygame.display.set_caption("El último refugio · IA agéntica")
        self.ancho, self.alto = args.ancho, args.alto
        self.celda = max(8, min(C.CELDA_PX, 900 // self.ancho, 660 // self.alto))
        self.mapa_w = self.ancho * self.celda
        self.mapa_h = self.alto * self.celda
        self.w = self.mapa_w + PANEL_W
        self.h = self.mapa_h + BARRA_H
        # Todo se dibuja en una superficie de tamaño fijo y luego se escala a la ventana:
        # así el juego cabe en cualquier pantalla (portátiles 1366x768, escalado de Windows al
        # 125-150 %) y no depende de un renderizador por hardware.
        self.pantalla = pygame.Surface((self.w, self.h))
        self.ventana = self.crear_ventana()
        self.ox, self.oy, self.esc = 0, 0, 1.0
        self.reloj = pygame.time.Clock()
        self.f = Fuentes()
        self.ui = UI(self.pantalla, self.f)
        self.semilla = args.semilla
        self.coordinado = not args.aislado
        self.personaje = args.personaje
        self.algoritmo = "Dijkstra" if args.dijkstra else "A*"
        self.ver_expandidos = True
        self.ver_conos = False
        self.sombra = True
        self.modo_base = "caminar"
        self.pestana = "Agente"
        self.escena_ui = "menu"            # "menu" | "juego"
        self.pausa = False
        self.ayuda = False
        self.apuntando = False
        self.auto_instalar = False
        self.pend_senuelo = None
        self.pend_barricada = False
        self.piloto = None
        self.nav = Navegador()
        self.toasts = []
        self.t_real = 0.0
        self.flash = 0.0
        self.scroll_log = 0
        self.idx_evento = 0
        self.salud_previa = C.SALUD_PROTAGONISTA
        self.salir = False
        self.mundo = None
        self.vineta = G.crear_vineta(self.mapa_w, self.mapa_h)
        self.foco = G.crear_foco(self.mapa_w, self.mapa_h, self.celda * 10)
        self.ver_leyenda = None          # None: visible los primeros 20 s
        self.semilla_demo = 3
        self.iniciar_demo_menu()

    # ================================================================ partidas
    def iniciar_demo_menu(self):
        self.mundo = Mundo(self.semilla_demo, self.ancho, self.alto, True, "A*", comparacion_sombra=False)
        self.piloto_menu = PilotoAutomatico()
        self.fondo = G.pintar_mapa(self.mundo, self.celda, self.f)

    def empezar(self, demo=False):
        if self.escena_ui == "juego":
            self.guardar()
        self.mundo = Mundo(self.semilla, self.ancho, self.alto, self.coordinado, self.algoritmo,
                           comparacion_sombra=self.sombra, protagonista=self.personaje)
        self.mundo.seleccionado = self.mundo.infectados[0] if self.mundo.infectados else None
        self.fondo = G.pintar_mapa(self.mundo, self.celda, self.f)
        self.piloto = PilotoAutomatico() if demo else None
        self.nav.cancelar()
        self.toasts = []
        self.idx_evento = 0
        self.salud_previa = C.SALUD_PROTAGONISTA
        self.pausa = False
        self.apuntando = False
        self.auto_instalar = False
        self.escena_ui = "juego"
        self.acum = 0.0
        self.toast(f"Escena 1 · {ESCENAS[1][0]}", ACENTO, grande=True)
        if not demo:
            self.toast("Haz clic en el mapa para caminar · F1 ayuda", TEXTO)

    def ir_al_menu(self):
        self.guardar()
        self.escena_ui = "menu"
        self.pausa = False
        self.piloto = None
        self.iniciar_demo_menu()

    def crear_ventana(self):
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError, AttributeError):
            dw, dh = 1280, 720
        escala = min(1.0, dw * 0.96 / self.w, dh * 0.88 / self.h)
        return pygame.display.set_mode((int(self.w * escala), int(self.h * escala)), pygame.RESIZABLE)

    def presentar(self):
        """Copia la superficie lógica a la ventana, escalada y centrada."""
        self.ventana = pygame.display.get_surface()
        vw, vh = self.ventana.get_size()
        self.esc = min(vw / self.w, vh / self.h) or 1.0
        tw, th = max(1, int(self.w * self.esc)), max(1, int(self.h * self.esc))
        self.ox, self.oy = (vw - tw) // 2, (vh - th) // 2
        if (tw, th) == (self.w, self.h):
            self.ventana.blit(self.pantalla, (self.ox, self.oy))
        else:
            self.ventana.fill((0, 0, 0))
            self.ventana.blit(pygame.transform.smoothscale(self.pantalla, (tw, th)), (self.ox, self.oy))
        pygame.display.flip()

    def a_logico(self, pos):
        """Coordenadas de la ventana -> coordenadas de la superficie lógica."""
        return (int((pos[0] - self.ox) / self.esc), int((pos[1] - self.oy) / self.esc))

    def guardar(self):
        m = self.mundo
        if m is not None and self.escena_ui == "juego" and m.t > 1:
            etiqueta = f"_{'coord' if m.coordinado else 'aisl'}_{m.algoritmo.replace('*', 'estrella')}"
            try:
                base = m.guardar_registros(os.path.join(AQUI, "logs"), etiqueta)
                print(f"Registros guardados en {base}_*")
            except OSError as e:          # carpeta de solo lectura: el juego sigue igual
                print(f"No se pudieron guardar los registros: {e}")

    def toast(self, texto, col, grande=False):
        self.toasts.append({"texto": texto, "col": col, "t0": self.t_real, "grande": grande})
        self.toasts = self.toasts[-4:]

    # ================================================================ bucle
    def ejecutar(self):
        while not self.salir:
            dt = min(self.reloj.tick(C.FPS) / 1000.0, 0.1)
            self.t_real += dt
            click = None
            click_der = None
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.salir = True
                elif ev.type == pygame.KEYDOWN:
                    self.tecla(ev.key)
                elif ev.type == pygame.MOUSEBUTTONDOWN:
                    if ev.button == 1:
                        click = self.a_logico(ev.pos)
                    elif ev.button == 3:
                        click_der = self.a_logico(ev.pos)
                elif ev.type == pygame.MOUSEWHEEL:
                    self.scroll_log = max(0, self.scroll_log - ev.y * 3)
            self.ui.nuevo_frame(click, self.a_logico(pygame.mouse.get_pos()))
            if self.escena_ui == "menu":
                self.frame_menu(dt)
            else:
                self.frame_juego(dt, click_der)
            self.presentar()
        self.guardar()
        pygame.quit()

    # ================================================================ teclado
    def tecla(self, k):
        if self.escena_ui == "menu":
            if k == pygame.K_RETURN:
                self.empezar()
            elif k == pygame.K_ESCAPE:
                self.salir = True
            return
        m = self.mundo
        if k == pygame.K_ESCAPE:
            if self.apuntando:
                self.apuntando = False
            elif self.ayuda:
                self.ayuda = False
            elif m.estado == "jugando":
                self.pausa = not self.pausa
        elif k in (pygame.K_p, pygame.K_SPACE):
            if m.estado == "jugando":
                self.pausa = not self.pausa
        elif k in (pygame.K_F1, pygame.K_h):
            self.ayuda = not self.ayuda
        elif k == pygame.K_l:
            visible = self.ver_leyenda or (self.ver_leyenda is None and m.t < 20)
            self.ver_leyenda = not visible
        elif k == pygame.K_1:
            self.modo_base = "sigilo"
        elif k == pygame.K_2:
            self.modo_base = "caminar"
        elif k == pygame.K_3:
            self.modo_base = "correr"
        elif k == pygame.K_q:
            self.alternar_apuntar()
        elif k == pygame.K_b:
            self.pend_barricada = True
        elif k == pygame.K_TAB:
            self.ciclar_seleccion()
        elif k == pygame.K_r:
            self.empezar(demo=self.piloto is not None)
        elif k == pygame.K_n:
            self.semilla = random.randint(1, 99999)
            self.empezar(demo=self.piloto is not None)
        elif k == pygame.K_F2:
            self.cambiar_algoritmo("Dijkstra" if self.algoritmo == "A*" else "A*")
        elif k == pygame.K_F3:
            self.coordinado = not self.coordinado
            self.empezar(demo=self.piloto is not None)
        elif k == pygame.K_F4:
            self.ver_expandidos = not self.ver_expandidos
        elif k == pygame.K_F5:
            self.comparar()
        elif k == pygame.K_F6:
            self.ver_conos = not self.ver_conos
        elif k == pygame.K_F7:
            self.piloto = None if self.piloto else PilotoAutomatico()
        elif k == pygame.K_F8:
            self.sombra = not self.sombra
            m.comparacion_sombra = self.sombra

    def cambiar_algoritmo(self, alg):
        self.algoritmo = alg
        if self.mundo is not None:
            self.mundo.algoritmo = alg
            self.mundo.registrar("config", f"Algoritmo de planificación: {alg}")
        self.toast(f"Los infectados ahora planifican con {alg}", AZUL)

    def comparar(self):
        sel = self.mundo.seleccionado
        if sel is not None and self.mundo.comparar_ahora(sel):
            self.pestana = "Algoritmos"
        else:
            self.toast("Selecciona un infectado con objetivo para comparar", TENUE)

    def alternar_apuntar(self):
        if self.mundo.protagonista.senuelos <= 0:
            self.toast("No te quedan señuelos", PELIGRO)
            return
        self.apuntando = not self.apuntando

    def ciclar_seleccion(self):
        m = self.mundo
        lista = list(m.infectados) + ([m.superviviente] if m.superviviente else [])
        if lista:
            i = lista.index(m.seleccionado) if m.seleccionado in lista else -1
            m.seleccionado = lista[(i + 1) % len(lista)]
            self.pestana = "Agente"

    # ================================================================ entrada → mundo
    def construir_entrada(self):
        e = Entrada()
        teclas = pygame.key.get_pressed()
        d = None
        if teclas[pygame.K_w] or teclas[pygame.K_UP]:
            d = (0, -1)
        elif teclas[pygame.K_s] or teclas[pygame.K_DOWN]:
            d = (0, 1)
        elif teclas[pygame.K_a] or teclas[pygame.K_LEFT]:
            d = (-1, 0)
        elif teclas[pygame.K_d] or teclas[pygame.K_RIGHT]:
            d = (1, 0)
        if d is not None:
            self.nav.cancelar()
            self.auto_instalar = False
        e.direccion = d
        mods = pygame.key.get_mods()
        e.modo = "sigilo" if mods & pygame.KMOD_CTRL else "correr" if mods & pygame.KMOD_SHIFT else self.modo_base
        e.instalar = bool(teclas[pygame.K_e]) or self.auto_instalar
        e.senuelo_en, self.pend_senuelo = self.pend_senuelo, None
        e.barricada, self.pend_barricada = self.pend_barricada, False
        return e

    # ================================================================ frames
    def frame_menu(self, dt):
        m = self.mundo
        for _ in range(2):
            m.actualizar(C.DT_SIM, self.piloto_menu.entrada(m, C.DT_SIM))
        if m.estado != "jugando":
            self.semilla_demo += 1
            self.iniciar_demo_menu()
        self.pantalla.fill(FONDO)
        self.dibujar_mundo(decorado=False)
        velo = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        velo.fill((8, 10, 14, 165))
        self.pantalla.blit(velo, (0, 0))
        self.dibujar_menu()

    def frame_juego(self, dt, click_der):
        m = self.mundo
        bloqueado = self.pausa or self.ayuda or m.estado != "jugando"
        if not bloqueado:
            entrada = self.construir_entrada()
            self.acum += dt
            primera = True
            while self.acum >= C.DT_SIM:
                if self.piloto is not None:
                    e = self.piloto.entrada(m, C.DT_SIM)
                else:
                    e = entrada if primera else Entrada(entrada.direccion, entrada.modo, entrada.instalar)
                    if e.direccion is None:
                        e.direccion = self.nav.direccion(m, C.DT_SIM)
                m.actualizar(C.DT_SIM, e)
                self.acum -= C.DT_SIM
                primera = False
            if m.radio_activa or not m.protagonista.instalando and self.auto_instalar and not self.cerca_radio():
                self.auto_instalar = False
        self.procesar_eventos()
        self.pantalla.fill(FONDO)
        self.dibujar_mundo(decorado=True)
        self.dibujar_hud_mapa()
        self.dibujar_panel()
        self.dibujar_barra()
        if self.ayuda:
            self.dibujar_ayuda()
        elif m.estado != "jugando":
            self.dibujar_fin()
        elif self.pausa:
            self.dibujar_pausa()
        else:
            self.clic_en_mapa(self.ui.click, click_der)

    def procesar_eventos(self):
        m = self.mundo
        nuevos = m.eventos_todos[self.idx_evento:]
        self.idx_evento = len(m.eventos_todos)
        for _, tipo, txt in nuevos:
            if tipo == "escena" and txt.startswith("Escena") and not txt.startswith("Escena 1"):
                self.toast(txt, ACENTO, grande=True)
            elif tipo == "objeto":
                self.toast(txt, OK)
            elif tipo == "senuelo" and txt.startswith(m.nombre_superviviente):
                self.toast(f"{m.nombre_superviviente} activó una alarma para distraer a la horda", AVISO)
            elif tipo == "escena" and "horda" in txt.lower():
                self.toast(txt, PELIGRO)
        if m.protagonista.salud < self.salud_previa:
            self.flash = 0.35
        self.salud_previa = m.protagonista.salud

    def cerca_radio(self):
        r = self.mundo.ciudad.radio
        c = self.mundo.protagonista.celda
        return r is not None and max(abs(c[0] - r[0]), abs(c[1] - r[1])) <= 1

    def puede_instalar(self):
        m = self.mundo
        return (not m.radio_activa and self.cerca_radio() and all(o in m.protagonista.inventario for o in OBJETOS))

    # ================================================================ ratón sobre el mapa
    def celda_en(self, pos):
        if pos is None or pos[0] >= self.mapa_w or pos[1] >= self.mapa_h:
            return None
        return (pos[0] // self.celda, pos[1] // self.celda)

    def agente_en(self, pos, radio=0.9):
        if pos is None:
            return None
        m = self.mundo
        cx, cy = pos[0] / self.celda - 0.5, pos[1] / self.celda - 0.5
        cand = list(m.infectados) + ([m.superviviente] if m.superviviente else [])
        mejor = min(cand, key=lambda a: math.hypot(a.celda[0] - cx, a.celda[1] - cy), default=None)
        if mejor is not None and math.hypot(mejor.celda[0] - cx, mejor.celda[1] - cy) <= radio:
            return mejor
        return None

    def clic_en_mapa(self, click, click_der):
        m = self.mundo
        if click_der is not None:
            c = self.celda_en(click_der)
            if c is not None:
                self.lanzar(c)
        c = self.celda_en(click)
        if c is None:
            return
        if self.apuntando:
            self.lanzar(c)
            return
        ag = self.agente_en(click)
        if ag is not None:
            m.seleccionado = ag
            self.pestana = "Agente"
            return
        if self.piloto is None:
            if not self.nav.fijar(m, c):
                self.toast("No hay camino hasta ahí", TENUE)

    def lanzar(self, c):
        m = self.mundo
        if m.protagonista.senuelos <= 0:
            self.toast("No te quedan señuelos", PELIGRO)
            return
        if math.hypot(c[0] - m.protagonista.celda[0], c[1] - m.protagonista.celda[1]) > C.ALCANCE_LANZAMIENTO or m.grafo.es_opaco(c):
            self.toast("Fuera de alcance (máx. 10 casillas, no sobre muros)", PELIGRO)
            return
        self.pend_senuelo = c
        self.apuntando = False
        self.toast("Señuelo lanzado: los infectados que lo oigan irán a investigar", AVISO)

    # ================================================================ dibujo del mundo
    def rect(self, c):
        return pygame.Rect(c[0] * self.celda, c[1] * self.celda, self.celda, self.celda)

    def centro(self, c):
        return (c[0] * self.celda + self.celda / 2, c[1] * self.celda + self.celda / 2)

    def pos_animada(self, z):
        if z.ruta and z.frac > 0:
            a, b = z.celda, z.ruta[0]
            return ((a[0] + (b[0] - a[0]) * z.frac + 0.5) * self.celda, (a[1] + (b[1] - a[1]) * z.frac + 0.5) * self.celda)
        return self.centro(z.celda)

    def pos_protagonista(self):
        protagonista = self.mundo.protagonista
        f = protagonista.fraccion_paso()
        x = protagonista.previa[0] + (protagonista.celda[0] - protagonista.previa[0]) * f
        y = protagonista.previa[1] + (protagonista.celda[1] - protagonista.previa[1]) * f
        return ((x + 0.5) * self.celda, (y + 0.5) * self.celda)

    def dibujar_mundo(self, decorado):
        p = self.pantalla
        m = self.mundo
        t = self.t_real
        p.blit(self.fondo, (0, 0))
        for c in m.ciudad.porton:
            r = self.rect(c)
            if m.porton_abierto:
                pygame.draw.rect(p, (52, 150, 84), r)
                pygame.draw.rect(p, (130, 240, 160), r, 1)
            else:
                pygame.draw.rect(p, (196, 154, 40), r)
                for i in range(2, self.celda, 4):
                    pygame.draw.line(p, (120, 90, 20), (r.x + i, r.y), (r.x + i, r.bottom), 1)
        for b in m.barricadas:
            G.icono_barricada(p, self.rect(b).inflate(-1, -1))
        for c, nombre in m.items.items():
            cx, cy = self.centro(c)
            cy += math.sin(t * 3 + c[0]) * 2
            pulso = 0.5 + 0.5 * math.sin(t * 4)
            halo = pygame.Surface((self.celda * 3, self.celda * 3), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*COL_OBJETO[nombre], int(60 + 60 * pulso)), (self.celda * 1.5, self.celda * 1.5), self.celda * (0.9 + 0.2 * pulso))
            p.blit(halo, (cx - self.celda * 1.5, cy - self.celda * 1.5))
            G.icono_objeto(p, nombre, (cx, cy), int(self.celda * 0.95))
        if m.ciudad.radio:
            G.icono_radio(p, self.centro(m.ciudad.radio), self.celda * 0.9, m.radio_activa, t)
        capa = pygame.Surface((self.mapa_w, self.mapa_h), pygame.SRCALPHA)
        sel = m.seleccionado if decorado else None
        if decorado and self.ver_expandidos and isinstance(sel, Infectado) and sel.ultima_busqueda and sel.ultima_busqueda.expandidas:
            col = (96, 170, 255, 60) if sel.ultima_busqueda.algoritmo == "A*" else (245, 120, 210, 60)
            for c in sel.ultima_busqueda.expandidas:
                pygame.draw.rect(capa, col, self.rect(c).inflate(-3, -3), border_radius=2)
        if decorado:
            conos = m.infectados if self.ver_conos else ([sel] if isinstance(sel, Infectado) else [])
            for z in conos:
                self.dibujar_cono(capa, z)
        for s in m.sonidos:
            edad = m.t - s.t
            if edad > 1.0:
                continue
            radio_px = int(s.radio * self.celda * min(1.0, 0.25 + edad * 1.6))
            alfa = int(170 * (1 - edad))
            alarma = s.tipo in ("alarma", "alarma de auto", "sirena del portón")
            col = (250, 214, 80, alfa) if alarma else (235, 235, 235, int(alfa * 0.8))
            if radio_px > 2:
                pygame.draw.circle(capa, col, self.centro(s.celda), radio_px, 2)
        for a, b, tt in m.enlaces:
            alfa = int(230 * max(0.0, 1 - (m.t - tt)))
            pygame.draw.line(capa, (255, 150, 40, alfa), self.centro(a), self.centro(b), 2)
            pygame.draw.circle(capa, (255, 190, 90, alfa), self.centro(b), 3)
        p.blit(capa, (0, 0))
        for s in m.senuelos_activos:
            cx, cy = self.centro(s["celda"])
            esc = 1 + 0.15 * math.sin(t * 10)
            pygame.draw.circle(p, (40, 34, 10), (cx, cy), self.celda * 0.6 * esc)
            G.icono_altavoz(p, (cx, cy), self.celda * 0.9 * esc, AVISO)
        if decorado and sel is not None and getattr(sel, "ruta", None):
            pts = [self.pos_animada(sel) if isinstance(sel, Infectado) else self.centro(sel.celda)] + [self.centro(c) for c in sel.ruta]
            if len(pts) > 1:
                pygame.draw.lines(p, (0, 0, 0), False, [(x + 1, y + 1) for x, y in pts], 3)
                pygame.draw.lines(p, COL_ESTADO.get(sel.estado, (255, 255, 255)), False, pts, 2)
        if decorado and sel is not None and sel.objetivo is not None:
            cx, cy = self.centro(sel.objetivo)
            d = self.celda * 0.4
            for col, w in (((0, 0, 0), 4), ((255, 255, 255), 2)):
                pygame.draw.line(p, col, (cx - d, cy - d), (cx + d, cy + d), w)
                pygame.draw.line(p, col, (cx - d, cy + d), (cx + d, cy - d), w)
        if decorado and self.nav.destino is not None and self.piloto is None:
            pts = [self.pos_protagonista()] + [self.centro(c) for c in self.nav.ruta]
            for i in range(len(pts) - 1):
                if i % 2 == 0:
                    pygame.draw.line(p, (120, 230, 255), pts[i], pts[i + 1], 2)
            fx, fy = self.centro(self.nav.destino)
            pygame.draw.line(p, (230, 230, 230), (fx - 3, fy + 6), (fx - 3, fy - 8), 2)
            pygame.draw.polygon(p, (120, 230, 255), [(fx - 2, fy - 8), (fx + 7, fy - 5), (fx - 2, fy - 2)])
        mpos = self.pos_protagonista()
        p.blit(self.vineta, (0, 0))
        if decorado:                       # la zona alrededor de la protagonista queda iluminada
            p.blit(self.foco, (mpos[0] - self.mapa_w, mpos[1] - self.mapa_h))
        hover = self.agente_en(self.ui.mouse) if decorado else None
        for z in m.infectados:
            G.dibujar_infectado(p, self.pos_animada(z), z, self.celda, z is sel, z is hover, self.f, t)
        if m.superviviente:
            G.dibujar_superviviente(p, self.centro(m.superviviente.celda), self.celda, m.superviviente is sel, t,
                                    self.f if decorado else None, m.superviviente.nombre)
        G.dibujar_protagonista(p, mpos, m.protagonista, self.celda, t, self.f if decorado else None)
        if decorado:
            w = self.celda * 1.8
            barra = pygame.Rect(mpos[0] - w / 2, mpos[1] + self.celda * 0.95, w, 4)
            pygame.draw.rect(p, (60, 16, 16), barra, border_radius=2)
            pygame.draw.rect(p, OK if m.protagonista.salud > 40 else PELIGRO,
                             (barra.x, barra.y, w * max(0, m.protagonista.salud) / C.SALUD_PROTAGONISTA, 4), border_radius=2)
            if m.protagonista.instalando:
                prog = m.protagonista.progreso_instalacion / C.TIEMPO_INSTALACION
                pygame.draw.arc(p, AVISO, pygame.Rect(mpos[0] - 18, mpos[1] - 18, 36, 36), math.pi / 2, math.pi / 2 + prog * 2 * math.pi, 4)
            if self.ver_leyenda or (self.ver_leyenda is None and m.t < 20):
                self.dibujar_leyenda()
        if decorado and self.flash > 0:
            self.flash -= 1 / C.FPS
            rojo = pygame.Surface((self.mapa_w, self.mapa_h), pygame.SRCALPHA)
            alfa = max(0, min(255, int(400 * self.flash)))
            pygame.draw.rect(rojo, (220, 30, 30, alfa), rojo.get_rect(), 14)
            p.blit(rojo, (0, 0))

    def dibujar_leyenda(self):
        """Leyenda fija en la esquina inferior derecha del mapa (L para ocultar)."""
        from types import SimpleNamespace
        ui = self.ui
        p = self.pantalla
        t = self.t_real
        r = pygame.Rect(0, 0, 236, 234)
        r.bottomright = (self.mapa_w - 10, self.mapa_h - 10)
        ui.caja(r, (10, 12, 16), radio=12, alfa=225, borde=BORDE)
        ui.texto("LEYENDA", r.x + 12, r.y + 8, ACENTO, self.f.xs)
        if ui.boton((r.right - 58, r.y + 5, 50, 18), "ocultar", fuente=self.f.xs, tecla=None):
            self.ver_leyenda = False
        x = r.x + 26
        y = r.y + 40
        protagonista = SimpleNamespace(orientacion=(1, 0), modo="caminar", direccion=(0, 0),
                                       nombre=self.mundo.nombre_protagonista)
        G.dibujar_protagonista(p, (x, y), protagonista, self.celda, t)
        ui.texto(f"{self.mundo.nombre_protagonista}: la manejas tú", x + 24, y - 9, (120, 230, 255), self.f.b)
        y += 32
        filas = [("explorador", "EXPLORAR", "Infectado explorando"), ("perseguidor", "PERSEGUIR", "Infectado persiguiéndote"),
                 ("explorador", "INVESTIGAR", "Infectado investigando un ruido")]
        for i, (rol, est, txt) in enumerate(filas):
            z = SimpleNamespace(rol=rol, estado=est, orientacion=(1, 0), ruta=[], id=i, nombre="")
            G.dibujar_infectado(p, (x, y), z, self.celda, False, False, self.f, t)
            ui.texto(txt, x + 24, y - 9, TEXTO, self.f.s)
            y += 28
        G.dibujar_superviviente(p, (x, y), self.celda, False, t)
        ui.texto(f"{self.mundo.nombre_superviviente}: superviviente (aliado)", x + 24, y - 9, TEXTO, self.f.s)
        y += 26
        G.icono_objeto(p, "bateria", (x, y), 16)
        ui.texto("Objeto que debes recoger", x + 24, y - 9, TEXTO, self.f.s)
        y += 24
        pygame.draw.circle(p, (120, 230, 255), (x - 5, y), 2)
        pygame.draw.line(p, (120, 230, 255), (x - 9, y), (x + 9, y), 2)
        ui.texto("Tu ruta (clic en el mapa)", x + 24, y - 9, TEXTO, self.f.s)

    def dibujar_cono(self, capa, z):
        cx, cy = self.pos_animada(z)
        ang = math.atan2(z.orientacion[1], z.orientacion[0])
        r = C.VISION * self.celda
        pts = [(cx, cy)]
        for i in range(15):
            a = ang - math.radians(C.SEMIANGULO_VISION) + i * math.radians(2 * C.SEMIANGULO_VISION) / 14
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        col = (240, 70, 70, 46) if z.percepcion["ve_protagonista"] else (255, 250, 210, 26)
        pygame.draw.polygon(capa, col, pts)

    # ================================================================ HUD sobre el mapa
    def objetivo_actual(self):
        m = self.mundo
        protagonista = m.protagonista
        if m.items:
            c, n = min(m.items.items(), key=lambda kv: (manhattan(kv[0], protagonista.celda), kv[0]))
            return c, f"Consigue {NOMBRE_OBJETO[n].lower()} en {LUGAR_OBJETO[n]}"
        if not m.radio_activa:
            if self.cerca_radio():
                return m.ciudad.radio, "Mantén E (o pulsa Instalar) para instalar la batería"
            return m.ciudad.radio, "Vuelve al refugio (puerta azul) e instala la batería"
        if m.porton_abierto:
            return m.ciudad.extraccion[0], f"¡Corre a la extracción! El portón cierra en {max(0, m.porton_hasta - m.t):.0f} s"
        return m.ciudad.porton[0], "El portón se cerró: espera, el superviviente reenviará la señal"

    def dibujar_hud_mapa(self):
        m = self.mundo
        ui = self.ui
        t = self.t_real
        if m.ciudad.radio is None:
            return
        celda_obj, texto = self.objetivo_actual()
        # marcador del objetivo y flecha desde la protagonista
        cx, cy = self.centro(celda_obj)
        pulso = (t * 1.2) % 1
        capa = pygame.Surface((self.celda * 6, self.celda * 6), pygame.SRCALPHA)
        pygame.draw.circle(capa, (*ACENTO, int(220 * (1 - pulso))), (self.celda * 3, self.celda * 3), self.celda * (0.8 + 2 * pulso), 3)
        self.pantalla.blit(capa, (cx - self.celda * 3, cy - self.celda * 3))
        mx, my = self.pos_protagonista()
        dist = math.hypot(cx - mx, cy - my)
        if dist > self.celda * 4:
            G.flecha(self.pantalla, (mx + (cx - mx) / dist * self.celda * 1.1, my + (cy - my) / dist * self.celda * 1.1),
                     math.atan2(cy - my, cx - mx), self.celda * 0.9, ACENTO)
        # píldora de objetivo
        etiqueta = f"OBJETIVO  ·  {texto}"
        ancho = self.f.b.size(etiqueta)[0] + 28
        # si la protagonista está bajo los carteles de arriba a la izquierda, se dibujan abajo
        abajo = my < 120 and mx < max(ancho, 560) + 30
        y_obj = self.mapa_h - 120 if abajo else 8
        caja = pygame.Rect(10, y_obj, ancho, 28)
        ui.caja(caja, (10, 12, 16), radio=14, alfa=215, borde=ACENTO)
        pygame.draw.circle(self.pantalla, ACENTO, (caja.x + 14, caja.centery), 4)
        ui.texto(etiqueta, caja.x + 24, caja.y + 5, TEXTO, self.f.b)
        # mensaje de radio
        y = y_obj + 34
        if m.mensajes_radio:
            tr, txt = m.mensajes_radio[-1]
            if m.t - tr < 7:
                lineas = ui.partir("Radio: " + txt, self.mapa_w - 60, self.f.s)
                caja = pygame.Rect(10, y, max(self.f.s.size(l)[0] for l in lineas) + 36, 8 + 17 * len(lineas))
                ui.caja(caja, (24, 20, 6), radio=10, alfa=220, borde=AVISO)
                G.icono_radio(self.pantalla, (caja.x + 14, caja.y + 13), 12, False, t)
                for i, l in enumerate(lineas):
                    ui.texto(l, caja.x + 28, caja.y + 4 + i * 17, AVISO, self.f.s)
                y = caja.bottom + 6
        if abajo:
            y = 8
        # avisos
        for i, ts in enumerate(self.toasts):
            edad = t - ts["t0"]
            if edad > 3.6:
                continue
            alfa = int(255 * min(1.0, (3.6 - edad) / 0.6))
            fuente = self.f.t if ts["grande"] else self.f.m
            img = fuente.render(ts["texto"], True, ts["col"])
            img.set_alpha(alfa)
            caja = img.get_rect()
            caja.inflate_ip(30, 14)
            caja.midtop = (self.mapa_w // 2, y + 4)
            ui.caja(caja, (8, 10, 14), radio=12, alfa=int(200 * alfa / 255))
            self.pantalla.blit(img, img.get_rect(center=caja.center))
            y = caja.bottom + 4
        self.toasts = [ts for ts in self.toasts if t - ts["t0"] <= 3.6]
        # apuntado del señuelo
        if self.apuntando:
            alc = C.ALCANCE_LANZAMIENTO * self.celda
            capa = pygame.Surface((alc * 2 + 4, alc * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(capa, (250, 214, 80, 30), (alc + 2, alc + 2), alc)
            pygame.draw.circle(capa, (250, 214, 80, 160), (alc + 2, alc + 2), alc, 2)
            self.pantalla.blit(capa, (mx - alc - 2, my - alc - 2))
            c = self.celda_en(self.ui.mouse)
            if c is not None:
                ok = math.hypot(c[0] - m.protagonista.celda[0], c[1] - m.protagonista.celda[1]) <= C.ALCANCE_LANZAMIENTO and not m.grafo.es_opaco(c)
                pygame.draw.circle(self.pantalla, OK if ok else PELIGRO, self.centro(c), self.celda * 0.7, 2)
                pygame.draw.circle(self.pantalla, (250, 214, 80, 70), self.centro(c), C.RADIO_SENUELO * self.celda, 1)
            self.ui.caja((self.mapa_w // 2 - 210, self.mapa_h - 40, 420, 30), (10, 12, 16), radio=14, alfa=215, borde=AVISO)
            ui.texto("Clic: lanzar señuelo  ·  Esc o Q: cancelar", self.mapa_w // 2, self.mapa_h - 25, AVISO, self.f.b, centro=True)
        elif self.piloto is not None:
            ui.caja((self.mapa_w // 2 - 170, self.mapa_h - 40, 340, 30), (10, 12, 16), radio=14, alfa=215, borde=AZUL)
            ui.texto(f"DEMOSTRACIÓN · la IA controla a {m.nombre_protagonista} (F7)", self.mapa_w // 2, self.mapa_h - 25, AZUL, self.f.b, centro=True)
        else:
            c = self.celda_en(self.ui.mouse)
            if c is not None and not self.ui.sobre_ui:
                pygame.draw.rect(self.pantalla, (255, 255, 255), self.rect(c), 1)

    # ================================================================ panel lateral
    def dibujar_panel(self):
        m = self.mundo
        ui = self.ui
        x0 = self.mapa_w
        pygame.draw.rect(self.pantalla, PANEL, (x0, 0, PANEL_W, self.h))
        pygame.draw.line(self.pantalla, BORDE, (x0, 0), (x0, self.h))
        ui.consumir_area((x0, 0, PANEL_W, self.h))
        x = x0 + 14
        ancho = PANEL_W - 28
        ui.texto("PANEL DE MONITOREO", x, 10, ACENTO, self.f.b)
        ui.texto(f"semilla {m.semilla}  ·  t {m.t:5.1f} s  ·  {len(m.infectados)} infectados", x0 + PANEL_W - 14, 12, TENUE, self.f.s, derecha=True)
        # controles rápidos
        y = 36
        ui.texto("Planificación", x, y + 6, TENUE, self.f.s)
        op = ui.segmentado((x + 92, y, ancho - 92, 26), ["A*", "Dijkstra"], self.algoritmo, AZUL)
        if op and op != self.algoritmo:
            self.cambiar_algoritmo(op)
        y += 32
        ui.texto("Infectados", x, y + 6, TENUE, self.f.s)
        actual = "Coordinados" if self.coordinado else "Aislados"
        op = ui.segmentado((x + 92, y, ancho - 92, 26), ["Coordinados", "Aislados"], actual, ROSA)
        if op and op != actual:
            self.coordinado = op == "Coordinados"
            self.empezar(demo=self.piloto is not None)
            self.toast(f"Reiniciado con infectados {op.lower()} (misma semilla)", ROSA)
            return
        y += 32
        bw = (ancho - 9) / 4
        if ui.boton((x, y, bw, 26), "Nodos", marcado=self.ver_expandidos, tecla="F4", fuente=self.f.s):
            self.ver_expandidos = not self.ver_expandidos
        if ui.boton((x + bw + 3, y, bw, 26), "Visión", marcado=self.ver_conos, tecla="F6", fuente=self.f.s):
            self.ver_conos = not self.ver_conos
        if ui.boton((x + 2 * (bw + 3), y, bw, 26), "Sombra", marcado=m.comparacion_sombra, tecla="F8", fuente=self.f.s):
            self.sombra = not self.sombra
            m.comparacion_sombra = self.sombra
        if ui.boton((x + 3 * (bw + 3), y, bw, 26), "Demo IA", marcado=self.piloto is not None, tecla="F7", fuente=self.f.s, color=AZUL):
            self.piloto = None if self.piloto else PilotoAutomatico()
            self.nav.cancelar()
        y += 38
        # pestañas
        tw = ancho / 3
        for i, nombre in enumerate(("Agente", "Algoritmos", "Registro")):
            r = pygame.Rect(x + i * tw, y, tw - 2, 28)
            activa = self.pestana == nombre
            if ui.boton(r, nombre, marcado=activa, fuente=self.f.b):
                self.pestana = nombre
                self.scroll_log = 0
        y += 36
        pygame.draw.line(self.pantalla, BORDE, (x, y - 4), (x + ancho, y - 4))
        if self.pestana == "Agente":
            self.tab_agente(x, y, ancho)
        elif self.pestana == "Algoritmos":
            self.tab_algoritmos(x, y, ancho)
        else:
            self.tab_registro(x, y, ancho)

    def tab_agente(self, x, y, ancho):
        m = self.mundo
        ui = self.ui
        sel = m.seleccionado
        bw = (ancho - 6) / 2
        if ui.boton((x, y, bw, 26), "Siguiente agente", tecla="Tab", fuente=self.f.s):
            self.ciclar_seleccion()
        if ui.boton((x + bw + 6, y, bw, 26), "Comparar A* vs Dijkstra", tecla="F5", fuente=self.f.s,
                    activo=isinstance(sel, Infectado) and sel.objetivo is not None):
            self.comparar()
        y += 36
        if sel is None:
            ui.texto("Haz clic sobre un infectado para inspeccionarlo.", x, y, TENUE, self.f.s)
            return
        col = COL_ESTADO.get(sel.estado, AVISO)
        tarjeta = pygame.Rect(x, y, ancho, 60)
        ui.caja(tarjeta, (30, 34, 43), radio=10, borde=col)
        titulo = f"{sel.nombre}" + (f"  ·  {sel.rol}" if isinstance(sel, Infectado) else "  ·  radio")
        ui.texto(titulo, x + 12, y + 8, TEXTO, self.f.t)
        badge = self.f.b.render(sel.estado, True, (20, 20, 20))
        br = badge.get_rect()
        br.inflate_ip(16, 6)
        br.topright = (tarjeta.right - 10, y + 9)
        pygame.draw.rect(self.pantalla, col, br, border_radius=10)
        self.pantalla.blit(badge, badge.get_rect(center=br.center))
        ui.texto(DESC_ESTADO.get(sel.estado, sel.motivo)[:60], x + 12, y + 36, TENUE, self.f.s)
        y += 70
        y = self.par("Objetivo", str(sel.objetivo) if sel.objetivo is not None else "—", x, y, ancho)
        y = self.par("Motivo", sel.motivo, x, y, ancho)
        y += 4
        ui.texto("PERCEPCIÓN", x, y, ACENTO, self.f.xs)
        y += 16
        if isinstance(sel, Infectado):
            pc = sel.percepcion
            ve = pc["ve_protagonista"]
            ui.texto("●", x, y - 1, PELIGRO if ve else APAGADO, self.f.m)
            ui.texto(f"Ve a {m.nombre_protagonista}" if ve else f"No ve a {m.nombre_protagonista}", x + 16, y, TEXTO if ve else TENUE, self.f.s)
            ui.texto(f"Barricadas conocidas: {len(sel.memoria.barricadas)}", x + ancho, y, TENUE, self.f.s, derecha=True)
            y += 18
            for etiqueta, lista in (("Oye", pc["oye"][-1:]), ("Mensaje", list(pc["mensajes"])[-1:])):
                for s in lista:
                    y = ui.parrafo(f"{etiqueta}: {s}", x, y, ancho, TENUE, self.f.s, 16)
            y += 4
            ui.texto("MEMORIA (últimas evidencias)", x, y, ACENTO, self.f.xs)
            y += 16
            evs = sel.memoria.ultimas(3)
            if not evs:
                ui.texto("sin evidencias", x, y, APAGADO, self.f.s)
                y += 16
            for e in reversed(evs):
                tipo = m.nombre_protagonista if e.tipo == "protagonista" else e.tipo
                ui.texto(f"{tipo:<6} {str(e.celda):<9} {e.fuente:<7} conf {e.confianza:.2f}  t={e.t:.0f}s",
                         x, y, TENUE, self.f.mono_s)
                y += 15
        else:
            pc = sel.percepcion
            ui.texto(f"Infectados golpeando la puerta: {pc['infectados_en_puerta']}", x, y, TEXTO, self.f.s)
            y += 17
            ui.texto(f"Alarmas de auto disponibles: {sel.senuelos}", x, y, TEXTO, self.f.s)
            y += 17
        y += 6
        ui.texto("PLANIFICACIÓN", x, y, ACENTO, self.f.xs)
        y += 16
        r = sel.ultima_busqueda
        if r is None:
            ui.texto("todavía no ha planificado", x, y, APAGADO, self.f.s)
            y += 18
        else:
            colalg = AZUL if r.algoritmo == "A*" else ROSA
            filas = [("Algoritmo", r.algoritmo, colalg), ("Heurística", r.heuristica, TEXTO),
                     ("Costo de la ruta", f"{r.costo:.0f}", TEXTO), ("Pasos restantes", f"{len(sel.ruta)}", TEXTO),
                     ("Nodos expandidos", f"{r.expandidos}  (generados {r.generados})", TEXTO),
                     ("Tiempo de búsqueda", f"{r.tiempo_ms:.3f} ms", TEXTO),
                     ("Reaperturas", f"{r.reaperturas}", TEXTO),
                     ("Planes / cambios", f"{sel.planes} / {sel.cambios_plan}", TEXTO)]
            for k, v, c in filas:
                ui.texto(k, x, y, TENUE, self.f.s)
                ui.texto(v, x + ancho, y, c, self.f.s, derecha=True)
                y += 17
        hist = list(sel.memoria.objetivos)[-3:]
        if hist and y < self.h - 60:
            y += 6
            ui.texto("HISTORIAL DE PLANES", x, y, ACENTO, self.f.xs)
            y += 16
            for tt, est, obj, motivo in reversed(hist):
                if y > self.h - 20:
                    break
                ui.texto(f"{tt:6.1f}s", x, y, TENUE, self.f.mono_s)
                ui.texto(est, x + 58, y, COL_ESTADO.get(est, TEXTO), self.f.mono_s)
                ui.texto(motivo[:34], x + 150, y, TENUE, self.f.xs)
                y += 15

    def par(self, k, v, x, y, ancho):
        self.ui.texto(k, x, y, TENUE, self.f.s)
        return self.ui.parrafo(v, x + 70, y, ancho - 70, TEXTO, self.f.s, 16) + 2

    def tab_algoritmos(self, x, y, ancho):
        m = self.mundo
        ui = self.ui
        ui.texto("¿Qué algoritmo trabaja menos? (datos reales de esta partida)", x, y, TEXTO, self.f.s)
        y += 18
        pygame.draw.rect(self.pantalla, AZUL, (x, y + 4, 12, 9), border_radius=3)
        ui.texto("A*", x + 17, y, AZUL, self.f.s)
        pygame.draw.rect(self.pantalla, ROSA, (x + 46, y + 4, 12, 9), border_radius=3)
        ui.texto("Dijkstra", x + 63, y, ROSA, self.f.s)
        ui.texto("barra más corta = menos trabajo", x + ancho, y, TENUE, self.f.s, derecha=True)
        y += 24
        datos = {}
        for alg in ("A*", "Dijkstra"):
            a, s = m.stats[alg], m.sombra[alg]
            n = a.n + s.n
            datos[alg] = (n, (a.nodos + s.nodos) / n if n else 0, (a.ms + s.ms) / n if n else 0,
                          (a.costo + s.costo) / n if n else 0)
        for titulo, idx, fmt in (("Nodos expandidos por búsqueda", 1, "{:.1f}"), ("Tiempo por búsqueda (ms)", 2, "{:.3f}"),
                                 ("Costo medio de la ruta", 3, "{:.1f}")):
            ui.texto(titulo, x, y, TEXTO, self.f.b)
            y += 20
            maximo = max(datos["A*"][idx], datos["Dijkstra"][idx], 1e-9)
            for alg, col in (("A*", AZUL), ("Dijkstra", ROSA)):
                v = datos[alg][idx]
                ui.texto(alg, x, y, col, self.f.s)
                ui.barra((x + 66, y + 4, ancho - 140, 11), v / maximo, col)
                ui.texto(fmt.format(v), x + ancho, y, TEXTO, self.f.s, derecha=True)
                y += 18
            y += 8
        ui.texto(f"Búsquedas: A* {datos['A*'][0]} · Dijkstra {datos['Dijkstra'][0]}", x, y, TENUE, self.f.s)
        y += 17
        col = OK if m.discrepancias == 0 else PELIGRO
        ui.texto(f"Consultas idénticas comparadas: {m.comparaciones} · con distinto costo: {m.discrepancias}", x, y, col, self.f.s)
        y += 24
        if m.ultima_comparacion:
            a, d = m.ultima_comparacion
            caja = pygame.Rect(x, y, ancho, 92)
            ui.caja(caja, (30, 34, 43), radio=10, borde=BORDE)
            nombre = m.seleccionado.nombre if m.seleccionado else ""
            ui.texto(f"Última comparación directa ({nombre}): {a.origen} → {a.destino}", x + 10, y + 6, TEXTO, self.f.s)
            for i, (k, va, vd) in enumerate((("Nodos expandidos", a.expandidos, d.expandidos),
                                             ("Tiempo (ms)", f"{a.tiempo_ms:.3f}", f"{d.tiempo_ms:.3f}"),
                                             ("Costo", f"{a.costo:.0f}", f"{d.costo:.0f}"))):
                yy = y + 26 + i * 20
                ui.texto(k, x + 10, yy, TENUE, self.f.s)
                ui.texto(f"A* {va}", x + 210, yy, AZUL, self.f.s, derecha=True)
                ui.texto(f"Dijkstra {vd}", x + ancho - 10, yy, ROSA, self.f.s, derecha=True)
            y = caja.bottom + 10
        else:
            ui.parrafo("Selecciona un infectado y pulsa «Comparar» para ejecutar ambos algoritmos sobre su consulta actual.",
                       x, y, ancho, TENUE, self.f.s, 16)
            y += 40
        ui.texto("Cómo leerlo", x, y, ACENTO, self.f.xs)
        y += 16
        texto = ("Ambos buscan sobre el mismo grafo: celdas = vértices, vecinas = aristas, costo = terreno "
                 "(calle 1, vidrios 2, escombros 3) + penalización por ocupación. A* usa h = distancia Manhattan, "
                 "que nunca sobreestima (admisible) y es consistente: por eso da el mismo costo que Dijkstra "
                 "expandiendo menos nodos. Con F4 ves en el mapa los nodos expandidos (azul A*, rosa Dijkstra).")
        ui.parrafo(texto, x, y, ancho, TENUE, self.f.s, 16)

    def tab_registro(self, x, y, ancho):
        m = self.mundo
        ui = self.ui
        ui.texto("Cambios de plan, mensajes entre agentes y eventos (rueda para desplazar)", x, y, TENUE, self.f.xs)
        y += 20
        lineas = []
        eventos = list(m.eventos)[::-1]
        for t, tipo, txt in eventos[self.scroll_log:self.scroll_log + 60]:
            partes = ui.partir(txt, ancho - 58, self.f.s)
            for i, l in enumerate(partes):
                lineas.append((t if i == 0 else None, tipo, l))
        for t, tipo, l in lineas:
            if y > self.h - 18:
                break
            col = COL_EVENTO.get(tipo, TENUE)
            if t is not None:
                ui.texto(f"{t:5.1f}", x, y, APAGADO, self.f.mono_s)
                pygame.draw.circle(self.pantalla, col, (x + 46, y + 8), 4)
            ui.texto(l, x + 56, y, col, self.f.s)
            y += 16

    # ================================================================ barra inferior
    def dibujar_barra(self):
        m = self.mundo
        ui = self.ui
        protagonista = m.protagonista
        y0 = self.mapa_h
        pygame.draw.rect(self.pantalla, PANEL, (0, y0, self.mapa_w, BARRA_H))
        pygame.draw.line(self.pantalla, BORDE, (0, y0), (self.mapa_w, y0))
        ui.consumir_area((0, y0, self.mapa_w, BARRA_H))
        nombre, desc = ESCENAS[m.escena]
        pill = self.f.xs.render(f"ESCENA {m.escena}/5", True, (16, 20, 20))
        pr = pill.get_rect()
        pr.inflate_ip(14, 6)
        pr.topleft = (10, y0 + 8)
        pygame.draw.rect(self.pantalla, ACENTO, pr, border_radius=9)
        self.pantalla.blit(pill, pill.get_rect(center=pr.center))
        r = ui.texto(nombre, pr.right + 8, y0 + 6, TEXTO, self.f.b)
        ui.texto(desc, r.right + 12, y0 + 7, TENUE, self.f.s)
        y = y0 + 34
        # salud e integridad
        ui.texto("Salud", 10, y, TENUE, self.f.s)
        ui.texto(f"{max(0, protagonista.salud):.0f}", 160, y, TEXTO, self.f.s, derecha=True)
        ui.barra((10, y + 18, 150, 9), protagonista.salud / C.SALUD_PROTAGONISTA, OK if protagonista.salud > 40 else PELIGRO)
        ui.texto("Puerta refugio", 10, y + 32, TENUE, self.f.s)
        ui.texto(f"{m.integridad:.0f}%", 160, y + 32, TEXTO, self.f.s, derecha=True)
        ui.barra((10, y + 50, 150, 7), m.integridad / C.INTEGRIDAD_REFUGIO, AZUL if m.integridad > 40 else PELIGRO)
        # inventario
        x = 172
        for o in OBJETOS:
            tiene = o in protagonista.inventario
            caja = pygame.Rect(x, y, 60, 46)
            ui.caja(caja, (34, 38, 48) if tiene else (26, 29, 36), radio=8, borde=COL_OBJETO[o] if tiene else BORDE)
            G.icono_objeto(self.pantalla, o, (caja.centerx, caja.y + 18), 20, apagado=not tiene)
            ui.texto(NOMBRE_OBJETO[o], caja.centerx, caja.bottom - 8, TEXTO if tiene else APAGADO, self.f.xs, centro=True)
            if caja.collidepoint(ui.mouse):
                ui.sobre_ui = True
            x += 63
        # modos de movimiento
        x += 8
        modo = protagonista.modo
        for i, (clave, etiqueta, ayuda_col) in enumerate((("sigilo", "Sigilo", (140, 180, 200)), ("caminar", "Caminar", ACENTO),
                                                          ("correr", "Correr", AVISO))):
            if ui.boton((x, y, 62, 46), etiqueta, marcado=(modo == clave), color=ayuda_col, tecla=str(i + 1), fuente=self.f.s):
                self.modo_base = clave
            x += 64
        # acciones
        x += 8
        bw = (self.mapa_w - x - 10 - 8) / 3
        if ui.boton((x, y, bw, 46), f"Señuelo ×{protagonista.senuelos}", activo=protagonista.senuelos > 0, marcado=self.apuntando,
                    color=AVISO, tecla="Q", fuente=self.f.s,
                    icono=lambda s, c, a: G.icono_altavoz(s, c, 14, AVISO if a else APAGADO)):
            self.alternar_apuntar()
        x += bw + 4
        if ui.boton((x, y, bw, 46), f"Barricada ×{protagonista.barricadas}", activo=protagonista.barricadas > 0, tecla="B", fuente=self.f.s,
                    icono=lambda s, c, a: G.icono_barricada(s, pygame.Rect(c[0] - 6, c[1] - 6, 12, 12))):
            self.pend_barricada = True
        x += bw + 4
        puede = self.puede_instalar()
        r_inst = pygame.Rect(x, y, bw, 46)
        if ui.boton(r_inst, "Instalar", activo=puede, marcado=protagonista.instalando or self.auto_instalar, color=OK,
                    tecla="E", fuente=self.f.s, icono=lambda s, c, a: G.icono_objeto(s, "bateria", c, 13, apagado=not a)):
            self.auto_instalar = not self.auto_instalar
        if protagonista.progreso_instalacion > 0 and not m.radio_activa:
            ui.barra((r_inst.x + 6, r_inst.bottom - 8, r_inst.w - 12, 4), protagonista.progreso_instalacion / C.TIEMPO_INSTALACION, OK)

    # ================================================================ superposiciones
    def tarjeta_central(self, w, h, borde=ACENTO):
        velo = pygame.Surface((self.mapa_w, self.mapa_h), pygame.SRCALPHA)
        velo.fill((6, 8, 12, 170))
        self.pantalla.blit(velo, (0, 0))
        r = pygame.Rect(0, 0, w, h)
        r.center = (self.mapa_w // 2, self.mapa_h // 2)
        self.ui.caja(r.move(0, 4), (0, 0, 0), radio=16, alfa=120)
        self.ui.caja(r, PANEL, radio=16, borde=borde)
        return r

    def dibujar_pausa(self):
        r = self.tarjeta_central(320, 300)
        ui = self.ui
        ui.texto("PAUSA", r.centerx, r.y + 30, TEXTO, self.f.g, centro=True)
        y = r.y + 62
        for etiqueta, accion in (("Continuar", lambda: setattr(self, "pausa", False)),
                                 ("Reiniciar (misma semilla)", lambda: self.empezar(demo=self.piloto is not None)),
                                 ("Nueva ciudad", self.nueva_semilla),
                                 ("Ver controles", lambda: setattr(self, "ayuda", True)),
                                 ("Menú principal", self.ir_al_menu)):
            if ui.boton((r.x + 30, y, r.w - 60, 36), etiqueta):
                accion()
            y += 44
        self.ui.click = None

    def nueva_semilla(self):
        self.semilla = random.randint(1, 99999)
        self.empezar(demo=self.piloto is not None)

    def dibujar_fin(self):
        m = self.mundo
        ui = self.ui
        ok = m.estado == "victoria"
        r = self.tarjeta_central(470, 330, OK if ok else PELIGRO)
        ui.texto("¡EXTRACCIÓN COMPLETADA!" if ok else "FIN DE LA PARTIDA", r.centerx, r.y + 34,
                 OK if ok else PELIGRO, self.f.g, centro=True)
        ui.parrafo(m.motivo_fin, r.x + 30, r.y + 62, r.w - 60, TEXTO, self.f.m)
        res = m.resumen_metricas()
        filas = [("Tiempo", f"{m.t:.1f} s"), ("Objetos reunidos", f"{len(m.protagonista.inventario)}/3"),
                 ("Mordidas recibidas", res["mordidas"]), ("Infectados que te persiguieron", res["perseguidores_unicos"]),
                 ("Mensajes entre infectados", res["mensajes"]), ("Búsquedas de rutas", res["busquedas"])]
        y = r.y + 104
        for k, v in filas:
            ui.texto(k, r.x + 40, y, TENUE, self.f.m)
            ui.texto(str(v), r.right - 40, y, TEXTO, self.f.b, derecha=True)
            y += 22
        bw = (r.w - 80) / 3
        if ui.boton((r.x + 30, r.bottom - 54, bw, 36), "Reintentar"):
            self.empezar(demo=self.piloto is not None)
        if ui.boton((r.x + 40 + bw, r.bottom - 54, bw, 36), "Nueva ciudad"):
            self.nueva_semilla()
        if ui.boton((r.x + 50 + 2 * bw, r.bottom - 54, bw, 36), "Menú"):
            self.ir_al_menu()
        self.ui.click = None

    def dibujar_ayuda(self):
        r = self.tarjeta_central(640, 430)
        ui = self.ui
        ui.texto("CÓMO SE JUEGA", r.centerx, r.y + 26, ACENTO, self.f.t, centro=True)
        ui.parrafo("Reúne medicinas, combustible y la batería, vuelve al refugio, instala la batería en la radio "
                   "y escapa por el portón de extracción antes de que se cierre.", r.x + 30, r.y + 48, r.w - 60, TEXTO, self.f.s)
        col1 = [("RATÓN", None), ("Clic en el mapa", "caminar hasta ahí"), ("Clic en un infectado", "ver qué piensa"),
                ("Clic derecho", "lanzar señuelo ahí"), ("Botones de abajo", "modo y acciones"),
                ("Botones del panel", "algoritmo, modo y vistas")]
        col2 = [("TECLADO", None), ("WASD / flechas", "mover"), ("1 / 2 / 3", "sigilo / caminar / correr"),
                ("Ctrl / Shift", "mantener: sigilo / correr"), ("Q", "apuntar señuelo"), ("B", "barricada al frente"),
                ("E", "instalar batería"), ("Tab", "siguiente agente"), ("F2 / F3", "A*-Dijkstra / coordinados"),
                ("F4 F5 F6", "nodos · comparar · visión"), ("F7 / F8", "demo IA / sombra"), ("L", "mostrar/ocultar leyenda"), ("Esc / P", "pausa")]
        for col_items, cx in ((col1, r.x + 30), (col2, r.x + 330)):
            y = r.y + 96
            for k, v in col_items:
                if v is None:
                    ui.texto(k, cx, y, ACENTO, self.f.xs)
                else:
                    ui.texto(k, cx, y, TEXTO, self.f.b)
                    ui.texto(v, cx + 130, y + 1, TENUE, self.f.s)
                y += 22
        ui.texto("Consejo: en sigilo eres casi invisible y silenciosa; correr hace ruido y atrae a la horda.",
                 r.centerx, r.bottom - 64, AVISO, self.f.s, centro=True)
        if ui.boton((r.centerx - 80, r.bottom - 46, 160, 34), "Entendido"):
            self.ayuda = False
        self.ui.click = None

    # ================================================================ menú principal
    def dibujar_menu(self):
        ui = self.ui
        cx = self.w // 2
        ui.texto("EL ÚLTIMO REFUGIO", cx + 2, 92, (0, 0, 0), self.f.xl, centro=True)
        ui.texto("EL ÚLTIMO REFUGIO", cx, 90, TEXTO, self.f.xl, centro=True)
        ui.texto("Apocalipsis zombi  ·  agentes inteligentes autónomos  ·  Dijkstra y A*", cx, 134, ACENTO, self.f.m, centro=True)
        r = pygame.Rect(0, 0, 460, 410)
        r.midtop = (cx, 170)
        ui.caja(r.move(0, 5), (0, 0, 0), radio=18, alfa=120)
        ui.caja(r, PANEL, radio=18, borde=BORDE)
        y = r.y + 22
        if ui.boton((r.x + 30, y, r.w - 60, 46), "JUGAR", color=OK, marcado=True, fuente=self.f.t):
            self.empezar()
            return
        y += 56
        if ui.boton((r.x + 30, y, r.w - 60, 38), "Ver demostración (la IA juega por ti)", color=AZUL):
            self.empezar(demo=True)
            return
        y += 54
        ui.texto("OPCIONES", r.x + 30, y, ACENTO, self.f.xs)
        y += 20
        ui.texto("Personaje", r.x + 30, y + 7, TENUE, self.f.s)
        op = ui.segmentado((r.x + 150, y, r.w - 180, 30), ["Luisa", "Iván"], self.personaje, (120, 230, 255))
        if op:
            self.personaje = op
        y += 38
        ui.texto("Planificación", r.x + 30, y + 7, TENUE, self.f.s)
        op = ui.segmentado((r.x + 150, y, r.w - 180, 30), ["A*", "Dijkstra"], self.algoritmo, AZUL)
        if op:
            self.algoritmo = op
        y += 38
        ui.texto("Infectados", r.x + 30, y + 7, TENUE, self.f.s)
        op = ui.segmentado((r.x + 150, y, r.w - 180, 30), ["Coordinados", "Aislados"],
                           "Coordinados" if self.coordinado else "Aislados", ROSA)
        if op:
            self.coordinado = op == "Coordinados"
        y += 38
        ui.texto("Ciudad (semilla)", r.x + 30, y + 7, TENUE, self.f.s)
        if ui.boton((r.x + 150, y, 34, 30), "−"):
            self.semilla = max(1, self.semilla - 1)
        ui.caja((r.x + 188, y, 90, 30), (26, 29, 36), radio=7, borde=BORDE)
        ui.texto(str(self.semilla), r.x + 233, y + 15, TEXTO, self.f.b, centro=True)
        if ui.boton((r.x + 282, y, 34, 30), "+"):
            self.semilla += 1
        if ui.boton((r.x + 322, y, r.w - 352, 30), "Aleatoria", fuente=self.f.s):
            self.semilla = random.randint(1, 99999)
        y += 50
        bw = (r.w - 70) / 2
        if ui.boton((r.x + 30, y, bw, 36), "Controles"):
            self.empezar()
            self.ayuda = True
            return
        if ui.boton((r.x + 40 + bw, y, bw, 36), "Salir", color=PELIGRO):
            self.salir = True
        y += 52
        ui.texto("Enter: jugar  ·  Esc: salir", cx, y, APAGADO, self.f.s, centro=True)
        # leyenda
        ley = pygame.Rect(0, 0, 640, 40)
        ley.midtop = (cx, r.bottom + 18)
        ui.caja(ley, PANEL, radio=12, alfa=220, borde=BORDE)
        xx = ley.x + 16
        for est in ("EXPLORAR", "INVESTIGAR", "PERSEGUIR", "INTERCEPTAR", "ASEDIAR"):
            pygame.draw.circle(self.pantalla, COL_ESTADO[est], (xx + 6, ley.centery), 6)
            rr = ui.texto(est.capitalize(), xx + 16, ley.centery - 9, TEXTO, self.f.s)
            xx = rr.right + 18


def main():
    ap = argparse.ArgumentParser(description="El último refugio")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--aislado", action="store_true", help="agentes sin comunicación ni coordinación")
    ap.add_argument("--dijkstra", action="store_true", help="planificar con Dijkstra en lugar de A*")
    ap.add_argument("--personaje", choices=["Luisa", "Iván"], default="Luisa",
                    help="a quién manejas; el otro personaje es el superviviente de la radio")
    ap.add_argument("--ancho", type=int, default=C.ANCHO_MAPA)
    ap.add_argument("--alto", type=int, default=C.ALTO_MAPA)
    args = ap.parse_args()
    if os.name == "nt":
        try:                               # nitidez con el escalado de pantalla de Windows
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    try:
        Juego(args).ejecutar()
    except Exception:
        informar_error()
        raise


def informar_error():
    """El .exe no tiene consola: guarda el error en un archivo y lo muestra en una ventana."""
    import tempfile
    import traceback
    detalle = traceback.format_exc()
    ruta = None
    for carpeta in (AQUI, tempfile.gettempdir()):
        try:
            ruta = os.path.join(carpeta, "error_el_ultimo_refugio.txt")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(detalle)
            break
        except OSError:
            ruta = None
    if os.name == "nt":
        try:
            import ctypes
            texto = ("El juego se cerró por un error.\n\n" + (f"Detalle guardado en:\n{ruta}\n\n" if ruta else "")
                     + detalle[-700:])
            ctypes.windll.user32.MessageBoxW(0, texto, "El último refugio", 0x10)
        except (AttributeError, OSError):
            pass


if __name__ == "__main__":
    sys.exit(main())
