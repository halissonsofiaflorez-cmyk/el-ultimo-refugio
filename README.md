# El último refugio

Proyecto final de Algoritmos Computacionales (Fundación Universitaria de Popayán): videojuego 2D
cenital de apocalipsis zombi con agentes inteligentes autónomos. Los infectados perciben solo lo que
ven y oyen, recuerdan evidencias, planifican rutas con **Dijkstra** o **A\*** sobre el mismo grafo
de costos, deciden por utilidad, se coordinan con alertas **recursivas** y replanifican cuando el
entorno cambia (señuelos, barricadas, portón).

## Cómo jugar (Windows)

### Opción A · Ejecutable (sin instalar nada)

1. Descarga **[`ElUltimoRefugio.exe`](https://github.com/halissonsofiaflorez-cmyk/el-ultimo-refugio/releases/latest/download/ElUltimoRefugio.exe)**
   (Windows 10/11 de 64 bits).
2. Haz doble clic. Si Windows muestra «Windows protegió su PC», pulsa **Más información → Ejecutar de
   todas formas** (aparece porque el ejecutable no está firmado digitalmente).

Si Windows dice que **«una directiva de Control de aplicaciones bloqueó este archivo»** (el *Control
inteligente de aplicaciones* de Windows 11) o el antivirus lo elimina, usa la opción B: Windows bloquea
programas nuevos sin firma digital, no es un fallo del juego.

### Opción B · Con Python (funciona aunque Windows bloquee el .exe)

1. Instala Python desde https://www.python.org/downloads/ marcando **«Add Python to PATH»**.
2. Descarga el juego: botón verde **Code → Download ZIP** en esta página, y descomprímelo.
3. Haz doble clic en **`jugar.bat`** (la primera vez instala Pygame automáticamente).

Si el juego falla al abrir, muestra el error en una ventana y lo guarda en
`error_el_ultimo_refugio.txt`. Los registros de cada partida se guardan en la carpeta `logs`.

## Ejecutar desde el código fuente

### Requisitos

* Python 3.10 o superior (probado con 3.13)
* Pygame 2.x

```bash
pip install -r requirements.txt
```

### Ejecutar el juego

```bash
python juego.py                     # semilla 7, agentes coordinados, A*
python juego.py --semilla 42        # otro mapa (reproducible)
python juego.py --aislado           # infectados sin comunicación ni coordinación
python juego.py --dijkstra          # planificar con Dijkstra
python juego.py --personaje Iván    # jugar como Iván (Luisa queda en la radio)
python juego.py --ancho 70 --alto 40
```

### Objetivo

La protagonista (**Luisa** o **Iván**, a elección en el menú o con `--personaje`) debe reunir **medicamentos** (farmacia), **combustible** (gasolinera) y la **batería** (taller),
volver al **refugio**, instalar la batería en la radio (mantener `E`) y llegar a la **extracción**
mientras el portón está abierto. Se pierde si la salud llega a 0 o si los infectados derriban la
puerta del refugio.

### Interfaz

* **Menú de inicio**: Jugar, Ver demostración (la IA controla a tu personaje), elegir personaje (Luisa o Iván), algoritmo
  (A\* / Dijkstra), infectados coordinados o aislados y la ciudad (semilla).
* **Se juega con el ratón**: clic en el mapa para caminar (tu personaje calcula su ruta con A\*), clic sobre un
  infectado para ver qué piensa, clic derecho para lanzar un señuelo. Todas las acciones tienen botón
  en la barra inferior (modo de movimiento, señuelo, barricada, instalar) y en el panel (algoritmo,
  coordinación, nodos expandidos, conos de visión, comparación en sombra, demo).
* **Guía en pantalla**: cartel con el objetivo actual, flecha y marcador hacia él, mensajes de radio
  del superviviente, avisos de escena, inventario con íconos y barras de salud y de la puerta.
* La ventana se puede maximizar (se escala).

### Controles de teclado (opcionales)

| Tecla | Acción |
|---|---|
| WASD / flechas | mover |
| 1 / 2 / 3 | modo sigilo / caminar / correr |
| Ctrl / Shift (mantener) | sigilo / correr mientras se mantiene |
| Q | apuntar un señuelo (luego clic; máx. 10 casillas) |
| B | barricada en la celda de enfrente |
| E (mantener) | instalar la batería junto a la radio |
| Tab | siguiente agente en el panel |
| F1 / H | ayuda |
| F2 | alternar A\* / Dijkstra en caliente |
| F3 | alternar infectados coordinados / aislados (reinicia con la misma semilla) |
| F4 | mostrar nodos expandidos por la última búsqueda del agente seleccionado |
| F5 | ejecutar A\* y Dijkstra ahora sobre la consulta del agente seleccionado |
| F6 | conos de visión de todos los infectados |
| F7 | demostración: la IA controla a tu personaje |
| F8 | comparación en sombra (cada búsqueda se repite con el otro algoritmo) |
| Esc o P / R / N | pausa / reiniciar / nueva ciudad |

### Panel de monitoreo

Para el agente seleccionado muestra objetivo, estado, motivo de la decisión, percepción (si ve a
la protagonista, qué oye, qué mensajes recibió), memoria, ruta (dibujada en el mapa), algoritmo, heurística,
costo, nodos expandidos y generados, reaperturas y tiempo de búsqueda. Además: tabla Dijkstra vs A\*
con los datos reales de la partida y registro de cambios de plan, mensajes entre agentes y eventos.
Al salir o reiniciar se guardan los registros en `logs/` (CSV de búsquedas, eventos y resumen).

## Pruebas

```bash
python -m unittest discover -s pruebas -v
```

* `test_busqueda.py`: igualdad de costo Dijkstra/A\*, validez del camino, heurística admisible y
  consistente en todas las aristas, 0 reaperturas, destinos inalcanzables, terreno costoso.
* `test_recursividad.py`: casos base, límite de profundidad, ciclos con `visitados`.
* `test_aceptacion.py`: **prueba de aceptación** del storyboard: un señuelo sonoro y una barricada
  cambian los objetivos solo de los agentes que los perciben (sin conocimiento omnisciente).

## Experimentos

```bash
python experimentos/benchmark_algoritmos.py       # Dijkstra vs A*: 5 tamaños x 10 semillas x 5 repeticiones
python experimentos/aislados_vs_coordinados.py    # misma semilla, con y sin coordinación
```

Los resultados quedan en `resultados/` (CSV con cada ejecución + resumen en Markdown).

## Estructura

```
juego.py                     interfaz Pygame y panel de monitoreo
interfaz/                    estilo, widgets (botones) y gráficos procedurales del mapa y personajes
refugio/config.py            parámetros y umbrales
refugio/grafo.py             grafo de costos (vértices, aristas, pesos)
refugio/busqueda.py          Dijkstra, A*, Dijkstra de fuente única
refugio/mapa.py              generación procedural de la ciudad por semilla
refugio/percepcion.py        visión (cono + línea de visión) y audición
refugio/memoria.py           memoria de evidencias, descartes y objetivos
refugio/comunicacion.py      propagación recursiva y acotada de alertas
refugio/agentes.py           infectados y superviviente (ciclo percepción → acción)
refugio/mundo.py             reglas, escenas, eventos, métricas y registros
refugio/bot.py               piloto automático de la protagonista (demo y experimentos)
pruebas/                     pruebas unitarias y de aceptación
experimentos/                scripts reproducibles de experimentación
resultados/                  métricas reales obtenidas
docs/DOCUMENTACION.md        agentes, grafos, heurísticas, recursividad y complejidad
```
