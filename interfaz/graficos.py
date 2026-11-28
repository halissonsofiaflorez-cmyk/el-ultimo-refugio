"""Dibujo procedural del mapa, personajes e íconos (sin archivos de imagen externos)."""
import math
import random

import pygame

from refugio import config as C

from .estilo import COL_ESTADO, COL_OBJETO, ICONO_ESTADO, aclarar, oscurecer

ASFALTO = (50, 54, 61)
ACERA = (74, 77, 84)
INTERIOR = (104, 88, 70)
TECHOS = [(70, 76, 92), (88, 74, 70), (64, 84, 78), (92, 86, 70), (78, 70, 90), (70, 82, 96), (96, 80, 80)]
COLORES_AUTO = [(150, 48, 48), (52, 92, 150), (200, 200, 205), (60, 120, 80), (180, 150, 60), (40, 40, 46)]
CALLES = (C.CALLE, C.ESCOMBROS, C.VIDRIOS)


def _componentes_muro(g):
    """Etiqueta cada bloque de muro conexo (para dar un color de techo por edificio)."""
    etiqueta = {}
    n = 0
    for y in range(g.alto):
        for x in range(g.ancho):
            if g.celdas[y][x] != C.MURO or (x, y) in etiqueta:
                continue
            pila = [(x, y)]
            etiqueta[(x, y)] = n
            while pila:
                cx, cy = pila.pop()
                for v in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if g.dentro(v) and v not in etiqueta and g.terreno(v) == C.MURO:
                        etiqueta[v] = n
                        pila.append(v)
            n += 1
    return etiqueta


def pintar_mapa(mundo, celda, fuentes):
    g = mundo.grafo
    w, h = g.ancho * celda, g.alto * celda
    rng = random.Random(mundo.semilla * 31 + 5)
    suelo = pygame.Surface((w, h))
    suelo.fill(ASFALTO)
    muros = pygame.Surface((w, h), pygame.SRCALPHA)
    etiquetas = _componentes_muro(g)
    color_comp = {}
    borde_mapa = etiquetas.get((0, 0))

    def R(x, y):
        return pygame.Rect(x * celda, y * celda, celda, celda)

    def es_muro(x, y):
        return g.dentro((x, y)) and g.celdas[y][x] in (C.MURO, C.PUERTA_REFUGIO, C.PUERTA_METAL, C.PORTON)

    for y in range(g.alto):
        for x in range(g.ancho):
            t = g.celdas[y][x]
            r = R(x, y)
            if t in CALLES or t in (C.AUTO, C.EXTRACCION, C.PORTON_ABIERTO):
                base = tuple(max(0, min(255, c + rng.randint(-3, 3))) for c in ASFALTO)
                pygame.draw.rect(suelo, base, r)
                for (dx, dy, rr) in ((0, -1, pygame.Rect(r.x, r.y, celda, 3)), (0, 1, pygame.Rect(r.x, r.bottom - 3, celda, 3)),
                                     (-1, 0, pygame.Rect(r.x, r.y, 3, celda)), (1, 0, pygame.Rect(r.right - 3, r.y, 3, celda))):
                    if es_muro(x + dx, y + dy):
                        pygame.draw.rect(suelo, ACERA, rr)          # acera junto a los edificios
                if rng.random() < 0.18:
                    pygame.draw.circle(suelo, (44, 47, 53), (r.x + rng.randint(3, celda - 3), r.y + rng.randint(3, celda - 3)), 1)
            if t == C.ESCOMBROS:
                for _ in range(4):
                    c = rng.choice([(118, 104, 88), (96, 88, 78), (134, 120, 100)])
                    pygame.draw.circle(suelo, c, (r.x + rng.randint(3, celda - 3), r.y + rng.randint(3, celda - 3)), rng.randint(1, 3))
            elif t == C.VIDRIOS:
                for _ in range(4):
                    px, py = r.x + rng.randint(2, celda - 3), r.y + rng.randint(2, celda - 3)
                    pygame.draw.line(suelo, (170, 215, 230), (px, py), (px + rng.randint(-3, 3), py + rng.randint(-3, 3)), 1)
            elif t == C.INTERIOR or t == C.EXTRACCION:
                pygame.draw.rect(suelo, INTERIOR, r)
                if y % 2 == 0:
                    pygame.draw.line(suelo, oscurecer(INTERIOR, 0.15), r.topleft, r.topright, 1)
                pygame.draw.line(suelo, oscurecer(INTERIOR, 0.12), (r.x + (x * 7 % celda), r.y), (r.x + (x * 7 % celda), r.bottom), 1)
            elif t == C.AUTO:
                col = rng.choice(COLORES_AUTO)
                horizontal = not (g.dentro((x, y - 1)) and g.dentro((x, y + 1)) and g.terreno((x - 1, y)) == C.MURO)
                cuerpo = r.inflate(-2, -6) if horizontal else r.inflate(-6, -2)
                sombra = cuerpo.move(2, 2)
                pygame.draw.rect(muros, (0, 0, 0, 90), sombra, border_radius=4)
                pygame.draw.rect(muros, col, cuerpo, border_radius=4)
                vid = cuerpo.inflate(-cuerpo.w * 0.45, -4) if horizontal else cuerpo.inflate(-4, -cuerpo.h * 0.45)
                pygame.draw.rect(muros, (150, 190, 210), vid, border_radius=2)
                pygame.draw.rect(muros, oscurecer(col), cuerpo, 1, border_radius=4)
            elif t == C.MURO:
                comp = etiquetas[(x, y)]
                if comp == borde_mapa:
                    col = (28, 30, 36)
                else:
                    if comp not in color_comp:
                        color_comp[comp] = rng.choice(TECHOS)
                    col = color_comp[comp]
                pygame.draw.rect(muros, col, r)
                if not es_muro(x, y - 1):
                    pygame.draw.line(muros, aclarar(col, 0.25), r.topleft, r.topright, 2)
                if not es_muro(x - 1, y):
                    pygame.draw.line(muros, aclarar(col, 0.18), r.topleft, r.bottomleft, 2)
                if not es_muro(x, y + 1):
                    pygame.draw.line(muros, oscurecer(col, 0.35), (r.x, r.bottom - 1), (r.right, r.bottom - 1), 2)
                if not es_muro(x + 1, y):
                    pygame.draw.line(muros, oscurecer(col, 0.3), (r.right - 1, r.y), (r.right - 1, r.bottom), 2)
                if comp != borde_mapa and rng.random() < 0.035:
                    pygame.draw.rect(muros, (150, 154, 160), r.inflate(-celda * 0.45, -celda * 0.45), border_radius=2)
                    pygame.draw.rect(muros, (110, 114, 120), r.inflate(-celda * 0.45, -celda * 0.45), 1, border_radius=2)
            elif t == C.PUERTA_METAL:
                pygame.draw.rect(muros, (150, 154, 170), r)
                for i in range(3, celda, 4):
                    pygame.draw.line(muros, (110, 114, 128), (r.x + i, r.y + 2), (r.x + i, r.bottom - 2), 1)
            elif t == C.PUERTA_REFUGIO:
                pygame.draw.rect(muros, (54, 110, 200), r)
                pygame.draw.rect(muros, (150, 200, 255), r, 2)
                pygame.draw.line(muros, (150, 200, 255), r.topleft, r.bottomright, 1)
                pygame.draw.line(muros, (150, 200, 255), r.topright, r.bottomleft, 1)
    # sombra proyectada de los edificios
    sombra = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(g.alto):
        for x in range(g.ancho):
            if g.celdas[y][x] == C.MURO and etiquetas[(x, y)] != borde_mapa:
                pygame.draw.rect(sombra, (0, 0, 0, 85), R(x, y).move(4, 4))
    suelo.blit(sombra, (0, 0))
    suelo.blit(muros, (0, 0))
    # helipuerto
    for c in mundo.ciudad.extraccion:
        r = R(*c).inflate(celda * 1.6, celda * 1.6)
        pygame.draw.circle(suelo, (230, 230, 230), r.center, r.w // 2, 2)
        t = fuentes.b.render("H", True, (240, 240, 240))
        suelo.blit(t, t.get_rect(center=r.center))
    # carteles de los lugares
    iconos = {"farmacia": ("FARMACIA", (220, 70, 80)), "gasolinera": ("GASOLINERA", (230, 150, 40)),
              "taller": ("TALLER", (80, 170, 230)), "refugio": ("REFUGIO", (70, 140, 230)),
              "extraccion": ("EXTRACCIÓN", (70, 200, 120))}
    for nombre, info in mundo.ciudad.lugares.items():
        texto, col = iconos[nombre]
        x0, y0, x1, _ = info["bloque"]
        t = fuentes.xs.render(texto, True, (255, 255, 255))
        caja = t.get_rect()
        caja.inflate_ip(10, 4)
        caja.midbottom = (int((x0 + x1) / 2 * celda), y0 * celda - 1)
        caja.clamp_ip(pygame.Rect(0, 0, w, h))
        pygame.draw.rect(suelo, (0, 0, 0), caja.move(1, 1), border_radius=6)
        pygame.draw.rect(suelo, col, caja, border_radius=6)
        suelo.blit(t, t.get_rect(center=caja.center))
    return suelo


def crear_vineta(w, h):
    peq = pygame.Surface((48, 36), pygame.SRCALPHA)
    for y in range(36):
        for x in range(48):
            d = math.hypot((x - 23.5) / 24, (y - 17.5) / 18)
            a = int(max(0.0, min(1.0, (d - 0.62) / 0.5)) ** 1.6 * 150)
            peq.set_at((x, y), (0, 0, 0, a))
    return pygame.transform.smoothscale(peq, (w, h))


# ------------------------------------------------------------------ personajes
def sombra(surf, pos, r):
    s = pygame.Surface((int(r * 2.4), int(r * 1.3)), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 80), s.get_rect())
    surf.blit(s, (pos[0] - r * 1.2 + 2, pos[1] - r * 0.3 + r * 0.6))


def dibujar_infectado(surf, pos, z, celda, seleccionado, hover, fuentes, t):
    r = celda * (0.46 if z.rol == "perseguidor" else 0.40)
    sombra(surf, pos, r)
    ox, oy = z.orientacion
    n = math.hypot(ox, oy) or 1
    ox, oy = ox / n, oy / n
    px, py = -oy, ox
    piel = (128, 160, 104) if z.rol == "explorador" else (110, 136, 86)
    ropa = (82, 88, 104) if z.rol == "explorador" else (120, 44, 44)
    vaiven = math.sin(t * 8 + z.id) * 0.18 if z.ruta else 0
    for lado in (-1, 1):                                   # brazos estirados al frente
        base = (pos[0] + px * r * 0.62 * lado, pos[1] + py * r * 0.62 * lado)
        largo = r * (1.15 + vaiven * lado)
        punta = (base[0] + ox * largo, base[1] + oy * largo)
        pygame.draw.line(surf, oscurecer(piel, 0.2), base, punta, max(2, int(celda * 0.16)))
    estado = COL_ESTADO.get(z.estado, (200, 200, 200))
    pygame.draw.circle(surf, ropa, pos, r)
    pygame.draw.circle(surf, estado, pos, r, 2)
    cabeza = (pos[0] + ox * r * 0.12, pos[1] + oy * r * 0.12)
    pygame.draw.circle(surf, piel, cabeza, r * 0.55)
    pygame.draw.circle(surf, oscurecer(piel, 0.4), cabeza, r * 0.55, 1)
    if seleccionado or hover:
        pygame.draw.circle(surf, (255, 255, 255), pos, r + 4, 2)
    icono = ICONO_ESTADO.get(z.estado)
    if icono:
        bx, by = pos[0] + r * 0.9, pos[1] - r * 1.25
        pygame.draw.circle(surf, (15, 15, 15), (bx + 1, by + 1), 7)
        pygame.draw.circle(surf, estado, (bx, by), 7)
        txt = fuentes.xs.render(icono, True, (20, 20, 20))
        surf.blit(txt, txt.get_rect(center=(bx, by)))
    if seleccionado or hover:
        etiqueta = fuentes.xs.render(z.nombre, True, (255, 255, 255))
        surf.blit(etiqueta, etiqueta.get_rect(midtop=(pos[0], pos[1] + r + 3)))


def dibujar_mara(surf, pos, mara, celda, t):
    r = celda * 0.44
    sombra(surf, pos, r)
    ox, oy = mara.orientacion
    alfa = 150 if mara.modo == "sigilo" else 255
    capa = pygame.Surface((celda * 3, celda * 3), pygame.SRCALPHA)
    c = (celda * 1.5, celda * 1.5)
    if mara.modo == "correr" and mara.direccion != (0, 0):
        for i in range(1, 4):
            pygame.draw.line(capa, (180, 240, 255, 120), (c[0] - ox * r * (1 + i * 0.5) - oy * (i - 2) * 4, c[1] - oy * r * (1 + i * 0.5) - ox * (i - 2) * 4),
                             (c[0] - ox * r * (1.6 + i * 0.5) - oy * (i - 2) * 4, c[1] - oy * r * (1.6 + i * 0.5) - ox * (i - 2) * 4), 2)
    mochila = pygame.Rect(0, 0, r * 1.1, r * 1.1)
    mochila.center = (c[0] - ox * r * 0.7, c[1] - oy * r * 0.7)
    pygame.draw.rect(capa, (120, 84, 52, alfa), mochila, border_radius=3)
    pygame.draw.circle(capa, (46, 160, 214, alfa), c, r)
    pygame.draw.circle(capa, (220, 250, 255, alfa), c, r, 2)
    cabeza = (c[0] + ox * r * 0.15, c[1] + oy * r * 0.15)
    pygame.draw.circle(capa, (236, 200, 168, alfa), cabeza, r * 0.5)
    pelo = (cabeza[0] - ox * r * 0.18, cabeza[1] - oy * r * 0.18)
    pygame.draw.circle(capa, (70, 44, 30, alfa), pelo, r * 0.42)
    surf.blit(capa, (pos[0] - c[0], pos[1] - c[1]))


def dibujar_superviviente(surf, pos, celda, seleccionado, t):
    r = celda * 0.42
    sombra(surf, pos, r)
    pygame.draw.circle(surf, (230, 190, 60), pos, r)
    pygame.draw.circle(surf, (255, 255, 255) if seleccionado else (60, 50, 20), pos, r, 2)
    pygame.draw.circle(surf, (210, 170, 140), pos, r * 0.5)
    pygame.draw.arc(surf, (40, 40, 40), pygame.Rect(pos[0] - r * 0.7, pos[1] - r * 0.75, r * 1.4, r * 1.4), 0.3, 2.8, 2)


# ------------------------------------------------------------------ íconos
def icono_objeto(surf, nombre, centro, tam, apagado=False):
    col = COL_OBJETO[nombre] if not apagado else (80, 86, 98)
    x, y = centro
    r = pygame.Rect(0, 0, tam, tam)
    r.center = centro
    if nombre == "medicamentos":
        pygame.draw.rect(surf, (245, 245, 245) if not apagado else (110, 116, 128), r, border_radius=4)
        pygame.draw.rect(surf, col, (x - tam * 0.1, y - tam * 0.32, tam * 0.2, tam * 0.64))
        pygame.draw.rect(surf, col, (x - tam * 0.32, y - tam * 0.1, tam * 0.64, tam * 0.2))
    elif nombre == "combustible":
        cuerpo = r.inflate(-tam * 0.2, -tam * 0.05)
        pygame.draw.rect(surf, col, cuerpo, border_radius=3)
        pygame.draw.rect(surf, oscurecer(col), (cuerpo.right - tam * 0.3, cuerpo.y - tam * 0.12, tam * 0.2, tam * 0.18))
        pygame.draw.line(surf, oscurecer(col), (cuerpo.x + 3, cuerpo.y + 3), (cuerpo.right - 3, cuerpo.bottom - 3), 2)
    else:
        cuerpo = r.inflate(0, -tam * 0.25)
        pygame.draw.rect(surf, (50, 56, 66) if not apagado else (70, 74, 84), cuerpo, border_radius=3)
        pygame.draw.rect(surf, col, (cuerpo.x + tam * 0.15, cuerpo.y - tam * 0.12, tam * 0.18, tam * 0.12))
        pygame.draw.rect(surf, col, (cuerpo.right - tam * 0.33, cuerpo.y - tam * 0.12, tam * 0.18, tam * 0.12))
        rayo = [(x + tam * 0.05, y - tam * 0.28), (x - tam * 0.14, y + tam * 0.03), (x, y + tam * 0.03),
                (x - tam * 0.06, y + tam * 0.28), (x + tam * 0.15, y - tam * 0.05), (x + 0.01, y - tam * 0.05)]
        pygame.draw.polygon(surf, AVISO_RAYO if not apagado else (110, 110, 110), rayo)


AVISO_RAYO = (250, 214, 70)


def icono_radio(surf, centro, tam, activa, t):
    x, y = centro
    cuerpo = pygame.Rect(0, 0, tam, tam * 0.7)
    cuerpo.center = (x, y + tam * 0.1)
    pygame.draw.rect(surf, (60, 64, 72), cuerpo, border_radius=3)
    pygame.draw.rect(surf, (200, 200, 90) if not activa else (110, 230, 140), cuerpo, 2, border_radius=3)
    pygame.draw.line(surf, (190, 190, 190), (cuerpo.right - 4, cuerpo.y), (cuerpo.right + 2, cuerpo.y - tam * 0.5), 2)
    pygame.draw.circle(surf, (30, 30, 30), (cuerpo.x + tam * 0.3, cuerpo.centery), tam * 0.18)
    if activa:
        for i in range(3):
            k = (t * 1.5 + i / 3) % 1
            rr = tam * (0.6 + k * 1.4)
            col = (110, 230, 140, int(200 * (1 - k)))
            capa = pygame.Surface((rr * 2 + 4, rr * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(capa, col, (rr + 2, rr + 2), rr, 2)
            surf.blit(capa, (x - rr - 2, y - rr - 2))


def icono_altavoz(surf, centro, tam, col):
    x, y = centro
    pygame.draw.rect(surf, col, (x - tam * 0.45, y - tam * 0.18, tam * 0.3, tam * 0.36))
    pygame.draw.polygon(surf, col, [(x - tam * 0.15, y - tam * 0.18), (x + tam * 0.15, y - tam * 0.42),
                                    (x + tam * 0.15, y + tam * 0.42), (x - tam * 0.15, y + tam * 0.18)])
    pygame.draw.arc(surf, col, pygame.Rect(x, y - tam * 0.35, tam * 0.5, tam * 0.7), -1.0, 1.0, 2)


def icono_barricada(surf, rect):
    pygame.draw.rect(surf, (0, 0, 0), rect.move(2, 2), border_radius=2)
    pygame.draw.rect(surf, (128, 86, 44), rect, border_radius=2)
    for i in range(3):
        y = rect.y + 2 + i * (rect.h - 4) / 3
        pygame.draw.line(surf, (92, 60, 30), (rect.x + 1, y), (rect.right - 2, y), 1)
    pygame.draw.line(surf, (70, 44, 20), rect.topleft, rect.bottomright, 3)
    pygame.draw.line(surf, (70, 44, 20), rect.topright, rect.bottomleft, 3)


def flecha(surf, desde, angulo, largo, col):
    x, y = desde
    punta = (x + math.cos(angulo) * largo, y + math.sin(angulo) * largo)
    izq = (punta[0] - math.cos(angulo - 0.5) * 9, punta[1] - math.sin(angulo - 0.5) * 9)
    der = (punta[0] - math.cos(angulo + 0.5) * 9, punta[1] - math.sin(angulo + 0.5) * 9)
    pygame.draw.polygon(surf, (0, 0, 0), [(p[0] + 1, p[1] + 1) for p in (punta, izq, der)])
    pygame.draw.polygon(surf, col, [punta, izq, der])
