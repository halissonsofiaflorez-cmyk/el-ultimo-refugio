"""La protagonista (Luisa o Iván) y la estructura de entrada que recibe el mundo en cada paso."""
from dataclasses import dataclass, field

from .config import BARRICADAS_PROTAGONISTA, SALUD_PROTAGONISTA, SENUELOS_PROTAGONISTA


@dataclass
class Entrada:
    direccion: tuple = None          # (dx, dy) o None
    modo: str = "caminar"            # "sigilo" | "caminar" | "correr"
    instalar: bool = False
    senuelo_en: tuple = None         # celda donde lanzar un señuelo
    barricada: bool = False


@dataclass
class Protagonista:
    celda: tuple
    nombre: str = "Luisa"
    previa: tuple = None
    orientacion: tuple = (1, 0)
    direccion: tuple = (0, 0)        # último desplazamiento efectivo
    salud: float = SALUD_PROTAGONISTA
    inventario: set = field(default_factory=set)
    senuelos: int = SENUELOS_PROTAGONISTA
    barricadas: int = BARRICADAS_PROTAGONISTA
    modo: str = "caminar"
    espera: float = 0.0              # tiempo hasta poder dar el siguiente paso
    duracion_paso: float = 0.25
    progreso_instalacion: float = 0.0
    instalando: bool = False
    pasos: int = 0
    dano_recibido: float = 0.0

    def __post_init__(self):
        self.previa = self.celda

    def fraccion_paso(self):
        if self.duracion_paso <= 0:
            return 1.0
        return 1.0 - max(0.0, self.espera) / self.duracion_paso
