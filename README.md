# El último refugio

Proyecto final de Algoritmos Computacionales (Fundación Universitaria de Popayán): videojuego 2D
cenital de apocalipsis zombi con agentes inteligentes autónomos. Los infectados perciben solo lo que
ven y oyen, recuerdan evidencias, planifican rutas con **Dijkstra** o **A\*** sobre el mismo grafo
de costos, deciden por utilidad, se coordinan con alertas **recursivas** y replanifican cuando el
entorno cambia (señuelos, barricadas, portón).

## Requisitos

* Python 3.10 o superior (probado con 3.13)
* Pygame 2.x

```bash
pip install -r requirements.txt
```

## Ejecutar el juego

```bash
python juego.py                     # semilla 7, agentes coordinados, A*
python juego.py --semilla 42        # otro mapa (reproducible)
python juego.py --aislado           # infectados sin comunicación ni coordinación
python juego.py --dijkstra          # planificar con Dijkstra
python juego.py --ancho 70 --alto 40
```

### Objetivo

Mara debe reunir **medicamentos** (farmacia), **combustible** (gasolinera) y la **batería** (taller),
volver al **refugio**, instalar la batería en la radio (mantener `E`) y llegar a la **extracción**
mientras el portón está abierto. Se pierde si la salud llega a 0 o si los infectados derriban la
puerta del refugio.

### Controles

| Tecla | Acción |
|---|---|
| WASD / flechas | mover |
| Ctrl (mantener) | sigilo: lento, sin ruido, menos visible |
| Shift (mantener) | correr: rápido, ruidoso |
| Q o clic derecho | lanzar un señuelo sonoro donde está el cursor (máx. 10 celdas) |
| B | barricada en la celda de enfrente |
| E (mantener) | instalar la batería junto a la radio |
| Clic izquierdo / Tab | seleccionar un agente para el panel |
| F1 | ayuda |
| F2 | alternar A\* / Dijkstra en caliente |
| F3 | alternar infectados coordinados / aislados (reinicia con la misma semilla) |
| F4 | mostrar nodos expandidos por la última búsqueda del agente seleccionado |
| F5 | ejecutar A\* y Dijkstra ahora sobre la consulta del agente seleccionado |
| F6 | conos de visión de todos los infectados |
| F7 | piloto automático (para la demostración) |
| F8 | comparación en sombra (cada búsqueda se repite con el otro algoritmo) |
| P / R / N / Esc | pausa / reiniciar / nueva semilla / salir |

### Panel de monitoreo

Para el agente seleccionado muestra objetivo, estado, motivo de la decisión, percepción (si ve a
Mara, qué oye, qué mensajes recibió), memoria, ruta (dibujada en el mapa), algoritmo, heurística,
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
refugio/config.py            parámetros y umbrales
refugio/grafo.py             grafo de costos (vértices, aristas, pesos)
refugio/busqueda.py          Dijkstra, A*, Dijkstra de fuente única
refugio/mapa.py              generación procedural de la ciudad por semilla
refugio/percepcion.py        visión (cono + línea de visión) y audición
refugio/memoria.py           memoria de evidencias, descartes y objetivos
refugio/comunicacion.py      propagación recursiva y acotada de alertas
refugio/agentes.py           infectados y superviviente (ciclo percepción → acción)
refugio/mundo.py             reglas, escenas, eventos, métricas y registros
refugio/bot.py               piloto automático de Mara (demo y experimentos)
pruebas/                     pruebas unitarias y de aceptación
experimentos/                scripts reproducibles de experimentación
resultados/                  métricas reales obtenidas
docs/DOCUMENTACION.md        agentes, grafos, heurísticas, recursividad y complejidad
```
