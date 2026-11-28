"""El último refugio — interfaz Pygame (vista cenital + panel de monitoreo).

Ejecutar:  python juego.py [--semilla 7] [--aislado] [--dijkstra] [--ancho 52 --alto 38]
"""
import argparse
import math
import os
import random
import sys

import pygame

from refugio import config as C
from refugio.agentes import Infectado
from refugio.bot import PilotoAutomatico
from refugio.jugador import Entrada
from refugio.mundo import ESCENAS, OBJETOS, Mundo

AQUI = os.path.dirname(os.path.abspath(__file__))

COL_TERRENO = {
    C.CALLE: (54, 58, 64), C.INTERIOR: (92, 82, 70), C.ESCOMBROS: (84, 76, 64), C.VIDRIOS: (96, 118, 128),
    C.MURO: (24, 26, 31), C.AUTO: (54, 58, 64), C.PUERTA_METAL: (150, 152, 168), C.PUERTA_REFUGIO: (60, 120, 210),
    C.PORTON: (190, 150, 40), C.PORTON_ABIERTO: (60, 170, 90), C.EXTRACCION: (40, 200, 130),
}
COL_ESTADO = {"EXPLORAR": (110, 170, 100), "INVESTIGAR": (230, 205, 70), "PERSEGUIR": (230, 60, 60),
              "INTERCEPTAR": (240, 130, 40), "ASEDIAR": (175, 80, 215)}
COL_OBJETO = {"medicamentos": (235, 80, 90), "combustible": (240, 170, 50), "bateria": (90, 200, 240)}
TEXTO = (225, 228, 232)
TENUE = (150, 156, 165)
ACENTO = (120, 200, 190)
FONDO_PANEL = (20, 23, 28)

AYUDA = [
    "CONTROLES",
    "WASD / flechas : mover",
    "Ctrl (mantener) : sigilo (lento, sin ruido)",
    "Shift (mantener): correr (rápido, ruidoso)",
    "Q o clic derecho: lanzar señuelo sonoro al cursor",
    "B               : barricada en la celda de enfrente",
    "E (mantener)    : instalar batería junto a la radio",
    "Clic izquierdo  : seleccionar agente   Tab: siguiente",
    "",
    "F2  algoritmo A* / Dijkstra     F3  coordinados / aislados",
    "F4  ver nodos expandidos        F5  comparar A* vs Dijkstra ahora",
    "F6  conos de visión (todos)     F7  piloto automático",
    "F8  comparación en sombra on/off",
    "P pausa   R reiniciar (misma semilla)   N nueva semilla",
    "F1 mostrar/ocultar esta ayuda   Esc salir",
]


class Juego:
    def __init__(self, args):
        pygame.init()
        pygame.display.set_caption("El último refugio · IA agéntica")
        self.args = args
        self.ancho, self.alto = args.ancho, args.alto
        self.celda = max(8, min(C.CELDA_PX, 900 // self.ancho, 660 // self.alto))
        self.mapa_w = self.ancho * self.celda
        self.mapa_h = self.alto * self.celda
        self.w = self.mapa_w + C.PANEL_PX
        self.h = max(self.mapa_h + C.BARRA_INFERIOR_PX, 720)
        self.pantalla = pygame.display.set_mode((self.w, self.h))
        self.reloj = pygame.time.Clock()
        self.f = pygame.font.SysFont("consolas", 13)
        self.fb = pygame.font.SysFont("consolas", 14, bold=True)
        self.fg = pygame.font.SysFont("consolas", 26, bold=True)
        self.fp = pygame.font.SysFont("consolas", 10)
        self.semilla = args.semilla
        self.coordinado = not args.aislado
        self.algoritmo = "Dijkstra" if args.dijkstra else "A*"
        self.ver_expandidos = True
        self.ver_conos = False
        self.ayuda = True
        self.pausa = False
        self.piloto = None
        self.sombra = True
        self.nuevo_mundo()

    # ------------------------------------------------------------------ estado
    def nuevo_mundo(self):
        if getattr(self, "mundo", None) is not None:
            self.guardar()
        self.mundo = Mundo(self.semilla, self.ancho, self.alto, self.coordinado, self.algoritmo,
                           comparacion_sombra=self.sombra)
        self.mundo.seleccionado = self.mundo.infectados[0] if self.mundo.infectados else None
        self.fondo = self.pintar_fondo()
        self.acum = 0.0
        if self.piloto is not None:
            self.piloto = PilotoAutomatico()

    def guardar(self):
        m = self.mundo
        if m.t > 1:
            etiqueta = f"_{'coord' if m.coordinado else 'aisl'}_{m.algoritmo.replace('*', 'estrella')}"
            base = m.guardar_registros(os.path.join(AQUI, "logs"), etiqueta)
            print(f"Registros guardados en {base}_*")

    # ------------------------------------------------------------------ dibujo base
    def rect(self, c):
        return pygame.Rect(c[0] * self.celda, c[1] * self.celda, self.celda, self.celda)

    def centro(self, c):
        return (c[0] * self.celda + self.celda / 2, c[1] * self.celda + self.celda / 2)

    def pintar_fondo(self):
        sup = pygame.Surface((self.mapa_w, self.mapa_h))
        g = self.mundo.grafo
        rng = random.Random(self.semilla)
        for y in range(g.alto):
            for x in range(g.ancho):
                t = g.celdas[y][x]
                r = self.rect((x, y))
                pygame.draw.rect(sup, COL_TERRENO.get(t, (60, 60, 60)), r)
                if t == C.ESCOMBROS:
                    for _ in range(3):
                        px = r.x + rng.randint(2, self.celda - 3)
                        py = r.y + rng.randint(2, self.celda - 3)
                        pygame.draw.circle(sup, (120, 108, 90), (px, py), 2)
                elif t == C.VIDRIOS:
                    pygame.draw.line(sup, (170, 200, 210), r.topleft, r.bottomright, 1)
                    pygame.draw.line(sup, (170, 200, 210), (r.x + 4, r.bottom - 2), (r.right - 2, r.y + 6), 1)
                elif t == C.AUTO:
                    pygame.draw.rect(sup, (130, 45, 45), r.inflate(-3, -5), border_radius=3)
                    pygame.draw.rect(sup, (170, 190, 200), r.inflate(-9, -9))
                elif t == C.MURO:
                    pygame.draw.rect(sup, (34, 37, 43), r, 1)
                elif t == C.EXTRACCION:
                    pygame.draw.circle(sup, (240, 240, 240), r.center, self.celda // 2 - 2, 2)
                    sup.blit(self.fp.render("H", True, (240, 240, 240)), (r.x + self.celda // 2 - 3, r.y + 2))
        for nombre, info in self.mundo.ciudad.lugares.items():
            x0, y0, x1, _ = info["bloque"]
            etiqueta = {"farmacia": "FARMACIA", "gasolinera": "GASOLINERA", "taller": "TALLER",
                        "refugio": "REFUGIO", "extraccion": "EXTRACCIÓN"}[nombre]
            txt = self.fp.render(etiqueta, True, (235, 235, 210))
            sup.blit(txt, (x0 * self.celda + 2, y0 * self.celda - 11))
        return sup

    # ------------------------------------------------------------------ bucle
    def ejecutar(self):
        while True:
            dt_real = self.reloj.tick(C.FPS) / 1000.0
            entrada = self.leer_entrada()
            if entrada is None:
                self.guardar()
                pygame.quit()
                return
            if not self.pausa and not self.ayuda_bloquea():
                self.acum += min(dt_real, 0.1)
                primera = True
                while self.acum >= C.DT_SIM:
                    e = entrada if primera else Entrada(entrada.direccion, entrada.modo, entrada.instalar)
                    if self.piloto is not None:
                        e = self.piloto.entrada(self.mundo, C.DT_SIM)
                    self.mundo.actualizar(C.DT_SIM, e)
                    self.acum -= C.DT_SIM
                    primera = False
            self.dibujar()
            pygame.display.flip()

    def ayuda_bloquea(self):
        return self.ayuda and self.mundo.t < 0.01

    def celda_mouse(self):
        mx, my = pygame.mouse.get_pos()
        if mx >= self.mapa_w or my >= self.mapa_h:
            return None
        return (mx // self.celda, my // self.celda)

    def leer_entrada(self):
        e = Entrada()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return None
            if ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_ESCAPE:
                    return None
                if k == pygame.K_F1:
                    self.ayuda = not self.ayuda
                elif k == pygame.K_p:
                    self.pausa = not self.pausa
                elif k == pygame.K_r:
                    self.nuevo_mundo()
                elif k == pygame.K_n:
                    self.semilla = random.randint(1, 99999)
                    self.nuevo_mundo()
                elif k == pygame.K_F2:
                    self.algoritmo = "Dijkstra" if self.algoritmo == "A*" else "A*"
                    self.mundo.algoritmo = self.algoritmo
                    self.mundo.registrar("config", f"Algoritmo de planificación: {self.algoritmo}")
                elif k == pygame.K_F3:
                    self.coordinado = not self.coordinado
                    self.nuevo_mundo()
                    self.mundo.registrar("config", "Modo: " + ("coordinados" if self.coordinado else "aislados"))
                elif k == pygame.K_F4:
                    self.ver_expandidos = not self.ver_expandidos
                elif k == pygame.K_F5:
                    if self.mundo.seleccionado is not None:
                        self.mundo.comparar_ahora(self.mundo.seleccionado)
                elif k == pygame.K_F6:
                    self.ver_conos = not self.ver_conos
                elif k == pygame.K_F7:
                    self.piloto = None if self.piloto else PilotoAutomatico()
                elif k == pygame.K_F8:
                    self.sombra = not self.sombra
                    self.mundo.comparacion_sombra = self.sombra
                elif k == pygame.K_TAB:
                    self.ciclar_seleccion()
                elif k == pygame.K_q:
                    e.senuelo_en = self.celda_mouse()
                elif k == pygame.K_b:
                    e.barricada = True
                if self.ayuda and k not in (pygame.K_F1,):
                    self.ayuda = False
            if ev.type == pygame.MOUSEBUTTONDOWN:
                c = self.celda_mouse()
                if c is not None:
                    if ev.button == 1:
                        self.seleccionar(c)
                    elif ev.button == 3:
                        e.senuelo_en = c
        teclas = pygame.key.get_pressed()
        if teclas[pygame.K_w] or teclas[pygame.K_UP]:
            e.direccion = (0, -1)
        elif teclas[pygame.K_s] or teclas[pygame.K_DOWN]:
            e.direccion = (0, 1)
        elif teclas[pygame.K_a] or teclas[pygame.K_LEFT]:
            e.direccion = (-1, 0)
        elif teclas[pygame.K_d] or teclas[pygame.K_RIGHT]:
            e.direccion = (1, 0)
        mods = pygame.key.get_mods()
        if mods & pygame.KMOD_CTRL:
            e.modo = "sigilo"
        elif mods & pygame.KMOD_SHIFT:
            e.modo = "correr"
        e.instalar = bool(teclas[pygame.K_e])
        return e

    def seleccionar(self, c):
        m = self.mundo
        candidatos = list(m.infectados) + ([m.superviviente] if m.superviviente else [])
        mejor = min(candidatos, key=lambda a: math.hypot(a.celda[0] - c[0], a.celda[1] - c[1]), default=None)
        if mejor is not None and math.hypot(mejor.celda[0] - c[0], mejor.celda[1] - c[1]) <= 1.5:
            m.seleccionado = mejor

    def ciclar_seleccion(self):
        m = self.mundo
        lista = list(m.infectados) + ([m.superviviente] if m.superviviente else [])
        if not lista:
            return
        i = lista.index(m.seleccionado) if m.seleccionado in lista else -1
        m.seleccionado = lista[(i + 1) % len(lista)]

    # ------------------------------------------------------------------ dibujo dinámico
    def dibujar(self):
        p = self.pantalla
        m = self.mundo
        p.fill((12, 14, 17))
        p.blit(self.fondo, (0, 0))
        capa = pygame.Surface((self.mapa_w, self.mapa_h), pygame.SRCALPHA)
        # portón dinámico
        for c in m.ciudad.porton:
            pygame.draw.rect(p, COL_TERRENO[m.grafo.terreno(c)], self.rect(c))
        # barricadas
        for b in m.barricadas:
            r = self.rect(b)
            pygame.draw.rect(p, (120, 80, 40), r)
            pygame.draw.line(p, (60, 35, 15), r.topleft, r.bottomright, 3)
            pygame.draw.line(p, (60, 35, 15), r.topright, r.bottomleft, 3)
        # objetos y radio
        for c, nombre in m.items.items():
            cx, cy = self.centro(c)
            s = self.celda * 0.45
            pygame.draw.polygon(p, COL_OBJETO[nombre], [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)])
            p.blit(self.fp.render(nombre[0].upper(), True, (20, 20, 20)), (cx - 3, cy - 6))
        if m.ciudad.radio:
            r = self.rect(m.ciudad.radio).inflate(-3, -3)
            pygame.draw.rect(p, (90, 200, 120) if m.radio_activa else (200, 200, 90), r, border_radius=3)
            p.blit(self.fp.render("((·))", True, (20, 20, 20)), (r.x - 4, r.y + 2))
        sel = m.seleccionado
        # nodos expandidos de la última búsqueda del seleccionado
        if self.ver_expandidos and isinstance(sel, Infectado) and sel.ultima_busqueda and sel.ultima_busqueda.expandidas:
            col = (80, 160, 255, 55) if sel.ultima_busqueda.algoritmo == "A*" else (255, 120, 220, 55)
            for c in sel.ultima_busqueda.expandidas:
                pygame.draw.rect(capa, col, self.rect(c).inflate(-4, -4))
        # conos de visión
        agentes_cono = m.infectados if self.ver_conos else ([sel] if isinstance(sel, Infectado) else [])
        for z in agentes_cono:
            self.dibujar_cono(capa, z)
        # sonidos
        for s in m.sonidos:
            edad = m.t - s.t
            if edad > 1.0:
                continue
            radio_px = int(s.radio * self.celda * min(1.0, 0.3 + edad * 1.5))
            alfa = int(160 * (1 - edad))
            col = (250, 220, 80, alfa) if s.tipo in ("alarma", "alarma de auto", "sirena del portón") else (230, 230, 230, alfa)
            if radio_px > 2:
                pygame.draw.circle(capa, col, self.centro(s.celda), radio_px, 2)
        # mensajes entre agentes
        for a, b, t in m.enlaces:
            alfa = int(220 * max(0.0, 1 - (m.t - t)))
            pygame.draw.line(capa, (255, 150, 40, alfa), self.centro(a), self.centro(b), 2)
        p.blit(capa, (0, 0))
        # ruta del seleccionado
        if sel is not None and getattr(sel, "ruta", None):
            pts = [self.centro(sel.celda)] + [self.centro(c) for c in sel.ruta]
            if len(pts) > 1:
                pygame.draw.lines(p, (255, 255, 255), False, pts, 2)
        if sel is not None and sel.objetivo is not None:
            cx, cy = self.centro(sel.objetivo)
            d = self.celda * 0.4
            pygame.draw.line(p, (255, 255, 255), (cx - d, cy - d), (cx + d, cy + d), 2)
            pygame.draw.line(p, (255, 255, 255), (cx - d, cy + d), (cx + d, cy - d), 2)
        # infectados
        for z in m.infectados:
            self.dibujar_infectado(p, z, z is sel)
        # superviviente
        if m.superviviente:
            sv = m.superviviente
            pos = self.centro(sv.celda)
            pygame.draw.circle(p, (250, 220, 90), pos, self.celda * 0.4)
            pygame.draw.circle(p, (255, 255, 255) if sv is sel else (40, 40, 40), pos, self.celda * 0.4, 2)
        # Mara
        self.dibujar_mara(p)
        # cursor de lanzamiento
        c = self.celda_mouse()
        if c is not None and m.mara.senuelos > 0:
            d = math.hypot(c[0] - m.mara.celda[0], c[1] - m.mara.celda[1])
            col = (250, 220, 80) if d <= C.ALCANCE_LANZAMIENTO else (120, 120, 120)
            pygame.draw.rect(p, col, self.rect(c), 1)
        self.dibujar_panel()
        self.dibujar_barra()
        if self.ayuda:
            self.dibujar_ayuda()
        if m.estado != "jugando":
            self.dibujar_fin()
        elif self.pausa:
            self.cartel("PAUSA", (230, 230, 230))

    def dibujar_cono(self, capa, z):
        cx, cy = self.centro(z.celda)
        ang = math.atan2(z.orientacion[1], z.orientacion[0])
        r = C.VISION * self.celda
        pts = [(cx, cy)]
        for i in range(13):
            a = ang - math.radians(C.SEMIANGULO_VISION) + i * math.radians(2 * C.SEMIANGULO_VISION) / 12
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        col = (230, 60, 60, 40) if z.percepcion["ve_mara"] else (255, 255, 200, 22)
        pygame.draw.polygon(capa, col, pts)

    def posicion_animada(self, z):
        if z.ruta and z.frac > 0:
            a, b = z.celda, z.ruta[0]
            return (a[0] + (b[0] - a[0]) * z.frac, a[1] + (b[1] - a[1]) * z.frac)
        return z.celda

    def dibujar_infectado(self, p, z, seleccionado):
        x, y = self.posicion_animada(z)
        pos = (x * self.celda + self.celda / 2, y * self.celda + self.celda / 2)
        radio = self.celda * (0.44 if z.rol == "perseguidor" else 0.36)
        pygame.draw.circle(p, COL_ESTADO[z.estado], pos, radio)
        pygame.draw.circle(p, (255, 255, 255) if seleccionado else (25, 25, 25), pos, radio, 2 if seleccionado else 1)
        if z.rol == "perseguidor":
            pygame.draw.circle(p, (60, 10, 10), pos, radio * 0.35)
        ox, oy = z.orientacion
        pygame.draw.line(p, (20, 20, 20), pos, (pos[0] + ox * radio, pos[1] + oy * radio), 2)
        p.blit(self.fp.render(str(z.id), True, (240, 240, 240)), (pos[0] + radio - 2, pos[1] - radio - 6))

    def dibujar_mara(self, p):
        m = self.mundo.mara
        f = m.fraccion_paso()
        x = m.previa[0] + (m.celda[0] - m.previa[0]) * f
        y = m.previa[1] + (m.celda[1] - m.previa[1]) * f
        pos = (x * self.celda + self.celda / 2, y * self.celda + self.celda / 2)
        col = {"sigilo": (90, 150, 170), "caminar": (80, 220, 240), "correr": (160, 245, 255)}[m.modo]
        pygame.draw.circle(p, col, pos, self.celda * 0.45)
        pygame.draw.circle(p, (255, 255, 255), pos, self.celda * 0.45, 2)
        ox, oy = m.orientacion
        pygame.draw.line(p, (10, 40, 50), pos, (pos[0] + ox * self.celda * 0.45, pos[1] + oy * self.celda * 0.45), 3)
        w = self.celda * 1.4
        barra = pygame.Rect(pos[0] - w / 2, pos[1] - self.celda * 0.9, w, 3)
        pygame.draw.rect(p, (90, 20, 20), barra)
        pygame.draw.rect(p, (90, 230, 100), (barra.x, barra.y, w * max(0, m.salud) / C.SALUD_MARA, 3))
        if m.instalando:
            prog = m.progreso_instalacion / C.TIEMPO_INSTALACION
            pygame.draw.arc(p, (250, 220, 80), pygame.Rect(pos[0] - 12, pos[1] - 12, 24, 24), 0, prog * 2 * math.pi, 3)

    # ------------------------------------------------------------------ panel de monitoreo
    def texto(self, s, x, y, col=TEXTO, fuente=None):
        self.pantalla.blit((fuente or self.f).render(s, True, col), (x, y))

    def dibujar_panel(self):
        m = self.mundo
        x0 = self.mapa_w
        pygame.draw.rect(self.pantalla, FONDO_PANEL, (x0, 0, C.PANEL_PX, self.h))
        x = x0 + 12
        y = 8
        L = 15
        self.texto("PANEL DE MONITOREO", x, y, ACENTO, self.fb)
        y += L + 2
        self.texto(f"Semilla {m.semilla}  ·  t = {m.t:6.1f} s  ·  {len(m.infectados)} infectados", x, y, TENUE)
        y += L
        modo = "COORDINADOS" if m.coordinado else "AISLADOS"
        self.texto(f"Algoritmo: {m.algoritmo:<8} Agentes: {modo}", x, y)
        y += L
        self.texto("h(n) = Manhattan × c_min(1) · admisible y consistente", x, y, TENUE)
        y += L + 4
        sel = m.seleccionado
        if sel is not None:
            titulo = f"{sel.nombre} · {sel.rol}" if isinstance(sel, Infectado) else "Superviviente de la radio"
            self.texto(titulo, x, y, (255, 255, 255), self.fb)
            y += L + 1
            col = COL_ESTADO.get(sel.estado, (250, 220, 90))
            self.texto(f"Estado:   {sel.estado}", x, y, col)
            y += L
            self.texto(f"Objetivo: {sel.objetivo if sel.objetivo is not None else '—'}", x, y)
            y += L
            for linea in self.partir(f"Motivo:   {sel.motivo}", 52):
                self.texto(linea, x, y, TENUE)
                y += L
            if isinstance(sel, Infectado):
                pc = sel.percepcion
                self.texto(f"Percepción: ve a Mara: {'SÍ' if pc['ve_mara'] else 'no'}   "
                           f"barricadas conocidas: {len(sel.memoria.barricadas)}", x, y)
                y += L
                for s in pc["oye"][-1:]:
                    self.texto(f"  oye: {s}"[:56], x, y, TENUE)
                    y += L
                for s in list(pc["mensajes"])[-1:]:
                    self.texto(f"  msg: {s}"[:56], x, y, TENUE)
                    y += L
                ev = sel.memoria.ultimas(2)
                for e in ev:
                    self.texto(f"  mem: {e.tipo} {e.celda} {e.fuente} c={e.confianza:.2f} t={e.t:.0f}"[:56], x, y, TENUE)
                    y += L
            else:
                pc = sel.percepcion
                self.texto(f"Percepción: {pc['infectados_en_puerta']} infectados en la puerta · "
                           f"alarmas: {sel.senuelos}", x, y)
                y += L
            r = sel.ultima_busqueda
            if r is not None:
                self.texto(f"Ruta: {len(sel.ruta)} pasos · algoritmo {r.algoritmo}", x, y)
                y += L
                self.texto(f"Costo {r.costo:.0f} · expandidos {r.expandidos} · "
                           f"generados {r.generados} · {r.tiempo_ms:.3f} ms", x, y, (200, 220, 255))
                y += L
                self.texto(f"Heurística: {r.heuristica} · reaperturas {r.reaperturas}", x, y, TENUE)
                y += L
            self.texto(f"Planes: {sel.planes} · cambios de plan: {sel.cambios_plan}", x, y, TENUE)
            y += L
        y += 4
        # comparación
        self.texto("DIJKSTRA vs A* (datos de esta partida)", x, y, ACENTO, self.fb)
        y += L + 1
        self.texto(f"{'':10}{'búsq.':>7}{'nodos/b':>10}{'ms/b':>9}{'costo/b':>9}", x, y, TENUE)
        y += L
        for alg in ("A*", "Dijkstra"):
            acc = m.stats[alg]
            sh = m.sombra[alg]
            n = acc.n + sh.n
            nodos = (acc.nodos + sh.nodos) / n if n else 0
            ms = (acc.ms + sh.ms) / n if n else 0
            costo = (acc.costo + sh.costo) / n if n else 0
            self.texto(f"{alg:<10}{n:>7}{nodos:>10.1f}{ms:>9.3f}{costo:>9.1f}", x, y)
            y += L
        sombra = "ON" if m.comparacion_sombra else "OFF"
        self.texto(f"Sombra {sombra}: {m.comparaciones} consultas idénticas, "
                   f"{m.discrepancias} difieren en costo", x, y, TENUE)
        y += L
        if m.ultima_comparacion:
            a, d = m.ultima_comparacion
            ahorro = 100 * (1 - a.expandidos / d.expandidos) if d.expandidos else 0
            self.texto(f"Última ({self.mundo.seleccionado.nombre if self.mundo.seleccionado else ''}): "
                       f"A* {a.expandidos} vs D {d.expandidos} nodos ({ahorro:.0f}% menos)", x, y, (200, 220, 255))
            y += L
        y += 4
        # registro
        self.texto("REGISTRO: planes, mensajes y eventos", x, y, ACENTO, self.fb)
        y += L + 1
        colores = {"plan": (235, 200, 120), "mensaje": (255, 160, 70), "replan": (255, 110, 110),
                   "radio": (250, 220, 90), "senuelo": (250, 230, 120), "ataque": (255, 90, 90),
                   "escena": ACENTO, "evaluacion": (170, 200, 170), "percepcion": (200, 170, 255),
                   "comparacion": (200, 220, 255), "objeto": (120, 230, 140)}
        lineas = []
        for t, tipo, txt in reversed(m.eventos):
            for i, linea in enumerate(self.partir(f"{t:6.1f} {txt}", 54)):
                lineas.append((linea if i == 0 else "       " + linea, colores.get(tipo, TENUE)))
            if len(lineas) > 40:
                break
        disponible = (self.h - y - 6) // 14
        for linea, col in lineas[:disponible]:
            self.texto(linea, x, y, col)
            y += 14

    @staticmethod
    def partir(s, n):
        palabras = s.split(" ")
        lineas, actual = [], ""
        for p in palabras:
            if len(actual) + len(p) + 1 > n and actual:
                lineas.append(actual)
                actual = p
            else:
                actual = (actual + " " + p) if actual else p
        if actual:
            lineas.append(actual)
        return lineas

    def dibujar_barra(self):
        m = self.mundo
        y0 = self.mapa_h
        pygame.draw.rect(self.pantalla, (16, 18, 22), (0, y0, self.mapa_w, self.h - y0))
        nombre, desc = ESCENAS[m.escena]
        titulo = f"Escena {m.escena} · {nombre}"
        self.texto(titulo, 10, y0 + 5, ACENTO, self.fb)
        self.texto(desc, 24 + self.fb.size(titulo)[0], y0 + 6, TENUE)
        mara = m.mara
        inv = "  ".join(("■ " if o in mara.inventario else "□ ") + o for o in OBJETOS)
        self.texto(f"Salud {max(0, mara.salud):3.0f}   {inv}   señuelos {mara.senuelos}   barricadas {mara.barricadas}"
                   f"   modo {mara.modo}", 10, y0 + 24)
        extra = f"Integridad del refugio {m.integridad:5.1f}%"
        if m.porton_abierto:
            extra += f"   ·   portón abierto: {max(0, m.porton_hasta - m.t):4.0f} s"
        if self.piloto:
            extra += "   ·   PILOTO AUTOMÁTICO (F7)"
        self.texto(extra, 10, y0 + 42, (250, 220, 90) if m.integridad < 50 else TEXTO)
        if m.mensajes_radio:
            t, txt = m.mensajes_radio[-1]
            if m.t - t < 8:
                caja = pygame.Surface((self.mapa_w - 20, 22), pygame.SRCALPHA)
                caja.fill((0, 0, 0, 170))
                self.pantalla.blit(caja, (10, 8))
                self.texto("RADIO: " + txt, 16, 12, (250, 220, 90))

    def cartel(self, s, col, sub=None):
        caja = pygame.Surface((self.mapa_w, 110), pygame.SRCALPHA)
        caja.fill((0, 0, 0, 190))
        y = self.mapa_h // 2 - 55
        self.pantalla.blit(caja, (0, y))
        t = self.fg.render(s, True, col)
        self.pantalla.blit(t, (self.mapa_w // 2 - t.get_width() // 2, y + 18))
        if sub:
            for i, linea in enumerate(sub):
                u = self.f.render(linea, True, TEXTO)
                self.pantalla.blit(u, (self.mapa_w // 2 - u.get_width() // 2, y + 58 + i * 16))

    def dibujar_fin(self):
        m = self.mundo
        ok = m.estado == "victoria"
        self.cartel("¡EXTRACCIÓN COMPLETADA!" if ok else "FIN DE LA PARTIDA", (120, 230, 140) if ok else (240, 90, 90),
                    [m.motivo_fin, f"t = {m.t:.1f} s · R reiniciar · N nueva semilla · Esc salir"])

    def dibujar_ayuda(self):
        w, h = 560, 22 + 17 * len(AYUDA)
        caja = pygame.Surface((w, h), pygame.SRCALPHA)
        caja.fill((0, 0, 0, 215))
        x, y = (self.mapa_w - w) // 2, (self.mapa_h - h) // 2
        self.pantalla.blit(caja, (x, y))
        for i, linea in enumerate(AYUDA):
            self.texto(linea, x + 16, y + 10 + i * 17, ACENTO if i == 0 else TEXTO, self.fb if i == 0 else self.f)


def main():
    ap = argparse.ArgumentParser(description="El último refugio")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--aislado", action="store_true", help="agentes sin comunicación ni coordinación")
    ap.add_argument("--dijkstra", action="store_true", help="planificar con Dijkstra en lugar de A*")
    ap.add_argument("--ancho", type=int, default=C.ANCHO_MAPA)
    ap.add_argument("--alto", type=int, default=C.ALTO_MAPA)
    args = ap.parse_args()
    Juego(args).ejecutar()


if __name__ == "__main__":
    sys.exit(main())
