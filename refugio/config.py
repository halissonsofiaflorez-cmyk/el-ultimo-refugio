"""Parámetros del juego. Los umbrales se pueden ajustar sin tocar los algoritmos."""

# ---------------------------------------------------------------- Pantalla
CELDA_PX = 17
ANCHO_MAPA = 52
ALTO_MAPA = 38
PANEL_PX = 440
BARRA_INFERIOR_PX = 62
FPS = 60
DT_SIM = 1 / 30          # paso fijo de la simulación (s)

# ---------------------------------------------------------------- Terreno
CALLE = "."
INTERIOR = "_"
ESCOMBROS = ","
VIDRIOS = ":"
MURO = "#"
AUTO = "c"
PUERTA_METAL = "D"
PUERTA_REFUGIO = "R"
PORTON = "G"
PORTON_ABIERTO = "g"
EXTRACCION = "E"

# Costo de ENTRAR a una celda (peso de la arista u->v). Todos >= 1 (no negativos).
COSTO_TERRENO = {
    CALLE: 1, INTERIOR: 1, ESCOMBROS: 3, VIDRIOS: 2,
    PUERTA_METAL: 1, PUERTA_REFUGIO: 1, PORTON_ABIERTO: 1, EXTRACCION: 1,
}
COSTO_MINIMO = 1          # base de la heurística admisible

OPACOS = {MURO, PUERTA_REFUGIO, PORTON, PUERTA_METAL}
IMPASABLE_HUMANO = frozenset({MURO, AUTO, PORTON})
IMPASABLE_INFECTADO = frozenset({MURO, AUTO, PORTON, PUERTA_REFUGIO})

# ---------------------------------------------------------------- Protagonista
PERSONAJES = ("Luisa", "Iván")     # quien no se elige es el superviviente de la radio
SALUD_PROTAGONISTA = 100
VEL_PROTAGONISTA = {"sigilo": 2.7, "caminar": 4.2, "correr": 6.2}     # celdas / s
RUIDO_PROTAGONISTA = {"sigilo": 0.0, "caminar": 2.5, "correr": 7.0}   # radio de ruido por paso
VISIBILIDAD_PROTAGONISTA = {"sigilo": 0.55, "caminar": 1.0, "correr": 1.2}
RUIDO_VIDRIOS = 3.0
RUIDO_PUERTA_METAL = 10.0
RUIDO_BARRICADA = 4.0
SENUELOS_PROTAGONISTA = 3
BARRICADAS_PROTAGONISTA = 3
ALCANCE_LANZAMIENTO = 10
TIEMPO_INSTALACION = 6.0
RUIDO_INSTALACION = 7.0

# ---------------------------------------------------------------- Infectados
VISION = 6.0              # radio de visión (celdas)
SEMIANGULO_VISION = 65    # grados a cada lado de la orientación
SENTIDO_CERCANO = 1.5     # detección omnidireccional muy cercana
RADIO_COMUNICACION = 6.0  # señales locales entre infectados
PROFUNDIDAD_ALERTA = 3    # límite de la propagación recursiva
RADIO_COORDINACION = 12.0
VEL_INFECTADO = {
    "explorador": {"EXPLORAR": 1.5, "INVESTIGAR": 2.4, "PERSEGUIR": 3.0, "INTERCEPTAR": 3.2, "ASEDIAR": 2.6},
    "perseguidor": {"EXPLORAR": 1.3, "INVESTIGAR": 2.6, "PERSEGUIR": 3.6, "INTERCEPTAR": 3.6, "ASEDIAR": 2.8},
}
DANO_MORDIDA = 8
ENFRIAMIENTO_MORDIDA = 1.2
DANO_PUERTA = 0.8         # integridad por segundo y por infectado asediando
PERIODO_PENSAR = 0.3
TAU_PROTAGONISTA = 10.0           # decaimiento de evidencias (s)
TAU_SONIDO = 8.0
UMBRAL_EVIDENCIA = 0.12
HISTERESIS = 8.0
MAX_INFECTADOS = 24
PERIODO_REFUERZOS = 35.0

# ---------------------------------------------------------------- Señuelos y refugio
RADIO_SENUELO = 12.0
PULSOS_SENUELO = 6
INTEGRIDAD_REFUGIO = 100.0
DURACION_PORTON = 90.0
SENUELOS_SUPERVIVIENTE = 3
ENFRIAMIENTO_ALARMA = 14.0
