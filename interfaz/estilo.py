"""Paleta, tipografías y textos de la interfaz."""
import pygame

FONDO = (13, 15, 19)
PANEL = (21, 24, 30)
PANEL2 = (31, 35, 44)
PANEL3 = (40, 46, 58)
BORDE = (55, 62, 76)
TEXTO = (233, 236, 241)
TENUE = (148, 157, 171)
APAGADO = (92, 99, 112)
ACENTO = (88, 214, 188)
AVISO = (250, 204, 88)
PELIGRO = (240, 88, 88)
OK = (108, 220, 132)
AZUL = (96, 170, 255)
ROSA = (245, 120, 210)

COL_ESTADO = {"EXPLORAR": (120, 178, 110), "INVESTIGAR": (240, 205, 70), "PERSEGUIR": (238, 70, 70),
              "INTERCEPTAR": (246, 140, 46), "ASEDIAR": (176, 96, 230),
              "VIGILAR": (250, 220, 90), "DEFENDER": (250, 150, 60), "ASISTIR": (110, 220, 140)}
ICONO_ESTADO = {"INVESTIGAR": "?", "PERSEGUIR": "!", "INTERCEPTAR": "»", "ASEDIAR": "#"}
DESC_ESTADO = {"EXPLORAR": "explora su zona", "INVESTIGAR": "investiga un sonido",
               "PERSEGUIR": "persigue a Mara", "INTERCEPTAR": "corta el paso por un flanco",
               "ASEDIAR": "golpea la puerta del refugio"}

COL_OBJETO = {"medicamentos": (240, 84, 96), "combustible": (244, 168, 52), "bateria": (88, 196, 244)}
NOMBRE_OBJETO = {"medicamentos": "Medicinas", "combustible": "Combustible", "bateria": "Batería"}
LUGAR_OBJETO = {"medicamentos": "la farmacia", "combustible": "la gasolinera", "bateria": "el taller"}

COL_EVENTO = {"plan": (236, 200, 120), "mensaje": (255, 160, 70), "replan": (255, 110, 110),
              "radio": AVISO, "senuelo": (250, 230, 120), "ataque": PELIGRO, "escena": ACENTO,
              "evaluacion": (170, 205, 170), "percepcion": (200, 170, 255), "comparacion": (190, 215, 255),
              "objeto": OK, "entorno": (200, 180, 150), "ruido": (220, 220, 220), "config": TENUE, "fin": ACENTO}


class Fuentes:
    def __init__(self):
        ui = "segoeui,arial"
        self.xs = pygame.font.SysFont(ui, 11)
        self.s = pygame.font.SysFont(ui, 13)
        self.m = pygame.font.SysFont(ui, 14)
        self.b = pygame.font.SysFont("segoeuisemibold,segoeui,arial", 14)
        self.t = pygame.font.SysFont("segoeuisemibold,segoeui,arial", 18)
        self.g = pygame.font.SysFont("segoeuisemibold,segoeui,arial", 26)
        self.xl = pygame.font.SysFont("segoeuisemibold,segoeui,arial", 54)
        self.mono = pygame.font.SysFont("consolas", 13)
        self.mono_s = pygame.font.SysFont("consolas", 12)


def mezclar(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def aclarar(c, t=0.25):
    return mezclar(c, (255, 255, 255), t)


def oscurecer(c, t=0.35):
    return mezclar(c, (0, 0, 0), t)
