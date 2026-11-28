"""Widgets en modo inmediato: botones, barras, textos y tarjetas."""
import pygame

from .estilo import ACENTO, APAGADO, BORDE, PANEL2, PANEL3, TEXTO, TENUE, aclarar, mezclar


class UI:
    def __init__(self, pantalla, fuentes):
        self.p = pantalla
        self.f = fuentes
        self.click = None          # posición del clic izquierdo pendiente de consumir
        self.mouse = (0, 0)
        self.sobre_ui = False      # el ratón está sobre algún control

    def nuevo_frame(self, click, mouse=None):
        self.click = click
        self.mouse = mouse if mouse is not None else pygame.mouse.get_pos()
        self.sobre_ui = False

    # ------------------------------------------------------------ texto
    def texto(self, s, x, y, col=TEXTO, fuente=None, centro=False, derecha=False):
        img = (fuente or self.f.m).render(str(s), True, col)
        r = img.get_rect()
        if centro:
            r.center = (x, y)
        elif derecha:
            r.topright = (x, y)
        else:
            r.topleft = (x, y)
        self.p.blit(img, r)
        return r

    def partir(self, s, ancho_px, fuente=None):
        fuente = fuente or self.f.m
        lineas, actual = [], ""
        for p in str(s).split(" "):
            prueba = (actual + " " + p) if actual else p
            if fuente.size(prueba)[0] > ancho_px and actual:
                lineas.append(actual)
                actual = p
            else:
                actual = prueba
        if actual:
            lineas.append(actual)
        return lineas

    def parrafo(self, s, x, y, ancho, col=TEXTO, fuente=None, interlinea=None):
        fuente = fuente or self.f.m
        h = interlinea or fuente.get_linesize()
        for linea in self.partir(s, ancho, fuente):
            self.texto(linea, x, y, col, fuente)
            y += h
        return y

    # ------------------------------------------------------------ formas
    def caja(self, rect, color, radio=8, borde=None, alfa=None):
        rect = pygame.Rect(rect)
        if alfa is not None:
            s = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(s, (*color, alfa), s.get_rect(), border_radius=radio)
            self.p.blit(s, rect)
        else:
            pygame.draw.rect(self.p, color, rect, border_radius=radio)
        if borde:
            pygame.draw.rect(self.p, borde, rect, 1, border_radius=radio)
        return rect

    def barra(self, rect, frac, col, fondo=(50, 56, 66)):
        rect = pygame.Rect(rect)
        pygame.draw.rect(self.p, fondo, rect, border_radius=rect.h // 2)
        llena = rect.copy()
        llena.w = max(0, int(rect.w * max(0.0, min(1.0, frac))))
        if llena.w > 0:
            pygame.draw.rect(self.p, col, llena, border_radius=rect.h // 2)

    # ------------------------------------------------------------ botones
    def boton(self, rect, texto, activo=True, marcado=False, color=ACENTO, tecla=None, fuente=None,
              ayuda=None, icono=None):
        """Dibuja un botón y devuelve True si se hizo clic en él en este frame."""
        rect = pygame.Rect(rect)
        hover = rect.collidepoint(self.mouse)
        if hover:
            self.sobre_ui = True
        if marcado:
            base = mezclar(PANEL2, color, 0.38)
            borde = color
        else:
            base = PANEL3 if (hover and activo) else PANEL2
            borde = aclarar(BORDE, 0.2) if (hover and activo) else BORDE
        if hover and activo:
            base = aclarar(base, 0.08)
        pygame.draw.rect(self.p, (0, 0, 0), rect.move(0, 2), border_radius=7)
        pygame.draw.rect(self.p, base, rect, border_radius=7)
        pygame.draw.rect(self.p, borde, rect, 1, border_radius=7)
        col_txt = TEXTO if activo else APAGADO
        fuente = fuente or self.f.b
        x_txt = rect.centerx
        if icono is not None:
            ancho = fuente.size(texto)[0] + 22
            ic_x = rect.centerx - ancho // 2 + 8
            icono(self.p, (ic_x, rect.centery), activo)
            x_txt = ic_x + 12 + fuente.size(texto)[0] // 2
        self.texto(texto, x_txt, rect.centery, col_txt, fuente, centro=True)
        if tecla:
            t = self.f.xs.render(tecla, True, TENUE if activo else APAGADO)
            self.p.blit(t, (rect.x + 5, rect.y + 2))
        if hover and ayuda:
            self.ayuda_pendiente = (ayuda, rect)
        if self.click is not None and rect.collidepoint(self.click):
            self.click = None
            return activo
        return False

    def segmentado(self, rect, opciones, actual, color=ACENTO):
        """Selector de varias opciones; devuelve la opción pulsada o None."""
        rect = pygame.Rect(rect)
        w = rect.w / len(opciones)
        elegido = None
        for i, op in enumerate(opciones):
            r = pygame.Rect(rect.x + i * w + (2 if i else 0), rect.y, w - 2, rect.h)
            if self.boton(r, op, marcado=(op == actual), color=color, fuente=self.f.s):
                elegido = op
        return elegido

    def consumir_area(self, rect):
        """Evita que un clic sobre un panel pase al mapa."""
        if pygame.Rect(rect).collidepoint(self.mouse):
            self.sobre_ui = True
        if self.click is not None and pygame.Rect(rect).collidepoint(self.click):
            self.click = None
