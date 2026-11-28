# El último refugio · Documentación técnica

Proyecto 2 de la guía «Videojuegos con inteligencia artificial agéntica». Este documento cubre
agentes, grafos, heurísticas, recursividad, complejidad teórica y experimental, y la prueba de
aceptación. Las cifras provienen de `resultados/` y se pueden regenerar con los scripts de
`experimentos/`.

---

## 1. Historia, escenas y cómo se implementan

| Escena | Disparador en el código | Comportamiento inteligente observable |
|---|---|---|
| 1 · Ciudad silenciosa | inicio de la partida | Los infectados **exploran** por sectores de 8×8 que eligen según su propia memoria de visitas (no conocen la posición de la protagonista). |
| 2 · La farmacia | La protagonista a ≤ 8 celdas de la farmacia | La **puerta metálica** emite un ruido de radio 10. Quien lo oye pasa a INVESTIGAR y, como es un ruido fuerte (radio ≥ 8), **difunde una alerta** recursiva a sus vecinos. |
| 3 · La horda | La protagonista tiene 2 objetos | Aparece un grupo de 6 en el cruce entre la protagonista y el refugio. Los coordinados **reparten aproximaciones** (uno persigue, los demás toman flancos distintos) y penalizan celdas ocupadas para no apilarse. |
| 4 · El refugio | La protagonista tiene los 3 objetos | Instalar la batería hace ruido cada 1,5 s; los que lo oyen **asedian** la puerta. Un **señuelo** (de la protagonista o la alarma de auto del superviviente) más fresco/intenso gana en utilidad y la horda **reconsidera** su objetivo. |
| 5 · Extracción | radio activada | Se abre el portón por 90 s (con sirena). Cada infectado elige **perseguir, explorar o interceptar** según sus evidencias. |

Desenlace: victoria al pisar la celda de extracción; derrota si la salud de la protagonista llega a 0 o la
integridad de la puerta del refugio llega a 0 («refugio inutilizado»).

---

## 2. Arquitectura de agentes

```
         ┌──────────────────────────── Mundo (reglas, eventos, sonidos) ───────────────────────────┐
         │                                                                                         │
 Entorno ─► Percepción ─► Memoria ─► Evaluación ─► Decisión ─► Planificación ─► Ejecución ─► Entorno
            (cono de      (evidencias,  (¿llegué?     (utilidad   (Dijkstra/A*      (paso a paso,
             visión,      descartes,    ¿encontré     + histé-    sobre SU          choque con
             audición,    barricadas    algo?)        resis)      creencia)         barricadas)
             mensajes)    conocidas)
```

Implementación: `Infectado.pensar()` en `refugio/agentes.py`, ejecutado cada 0,3 s (escalonado por
agente), y `Infectado.mover()` en cada paso de simulación.

### 2.1 Percepción (local, sin omnisciencia)

* **Visión**: cono de ±65° alrededor de la orientación, alcance 6 celdas (×0,55 si la protagonista va en
  sigilo, ×1,2 si corre) y línea de visión de Bresenham bloqueada por muros, puertas y portones.
  Sentido cercano omnidireccional de 1,5 celdas.
* **Audición**: cada sonido tiene celda, radio e intensidad; se oye si `dist ≤ radio` (×0,6 si hay
  muros en medio). El agente oye «alarma», «pasos», «puerta metálica»…, **no** sabe si es un señuelo.
* **Mensajes**: solo de infectados a ≤ 6 celdas (señal local), vía la propagación recursiva.
* **Barricadas**: se conocen al verlas o al chocar con ellas. El mundo guarda las barricadas reales;
  el agente planifica con `memoria.barricadas` (su creencia). Esto se verifica en la prueba de aceptación.

### 2.2 Memoria (`refugio/memoria.py`)

* `evidencias`: (tipo, celda, instante, fuente vista/oído/mensaje, confianza, dirección). Puntaje
  con decaimiento exponencial `confianza · e^(−edad/τ)`, τ = 10 s (protagonista) y 8 s (sonido).
* `descartes`: resultados de evaluación («sin hallazgos», «rastro perdido», «emboscada fallida»,
  «inalcanzable»). Invalidan evidencias anteriores a ≤ 2 celdas.
* `objetivos`: historial de planes (instante, estado, objetivo, motivo).
* `visitas`: último instante en cada sector (guía la exploración).
* `barricadas`: obstáculos conocidos.

### 2.3 Decisión por utilidad

| Opción | Utilidad |
|---|---|
| PERSEGUIR / INTERCEPTAR / ASEDIAR (evidencia de la protagonista) | `90·p + 10·[visible] − 0,3·dist` |
| INVESTIGAR / ASEDIAR (evidencia sonora) | `60·p − 0,4·dist` |
| EXPLORAR | `10` |

`p` es el puntaje de la mejor evidencia. Con **histéresis** de 8 puntos se evita oscilar. Si la
evidencia está dentro del refugio, el objetivo pasa a la puerta y el estado es ASEDIAR.

**Coordinación** (solo en modo coordinado): cada perseguidor se ordena por distancia a la evidencia
entre los infectados cercanos que persiguen; el primero PERSIGUE, el k-ésimo INTERCEPTA en un flanco
distinto (adelante según la dirección de la protagonista, laterales, detrás). Además, el costo de las celdas
ocupadas (+5) y reservadas (+3) por otros sube, así que las rutas se separan; y no se entra a una
celda ocupada. Si un agente queda bloqueado 0,6 s, replanifica rodeando a los vecinos detenidos.

### 2.4 Evaluación y replanificación

Al llegar al objetivo: si investigaba y no halló nada → descarte + búsqueda local; si perseguía y no
ve a la protagonista → «rastro perdido»; si emboscaba 2,5 s sin éxito → «emboscada fallida». Se replanifica
cuando cambia el estado, cuando el objetivo se mueve ≥ 2 celdas, cada 0,8 s en persecución si la ruta
ya no termina en el objetivo, cuando se descubre una barricada en la ruta (por vista, choque o
mensaje) y tras un atasco. Todos estos cambios se registran en el panel y en `logs/`.

### 2.5 Roles

* **Explorador**: explora sectores cercanos a su zona, más lento al perseguir.
* **Perseguidor**: zona de patrulla más amplia, más rápido al perseguir.
* **Superviviente de la radio**: percibe cuántos infectados golpean la puerta y la integridad. Si hay
  amenaza, usa **Dijkstra de fuente única** desde la puerta (todas las distancias con costo ≤ 30) para
  elegir un auto a 12–30 de costo, lejos de la protagonista y de otros infectados, y activa su alarma (señuelo).
  También guía a la protagonista por radio y reenvía la señal si el portón se cierra.
* **Protagonista (Luisa o Iván)**: lo maneja la persona que juega (o el piloto automático en la demo y los experimentos). Quien no se elige en el menú es el superviviente de la radio.

---

## 3. Grafo

Definido en `refugio/grafo.py`:

* **Vértices**: celdas transitables según el perfil. Infectados: todo excepto muro, auto, portón
  cerrado y puerta reforzada del refugio, y excepto las barricadas que conocen. Humano: puede cruzar
  la puerta del refugio.
* **Aristas**: 4-adyacencia entre vértices; `|E| ≤ 4|V|` (grafo disperso).
* **Costo** `c(u, v)` = costo de entrar a `v`: calle/interior 1, vidrios 2, escombros 3; más una
  penalización ≥ 0 por ocupación (coordinación). Todos los pesos son ≥ 1 → **no negativos**.
* Representación: lista de adyacencia **implícita** (`funcion_vecinos` genera los ≤ 4 vecinos con su
  peso bajo demanda). Espacio O(V) para el mapa.
* Mapa del juego (52×38, semilla 7): **V = 1107, E = 3526** (perfil infectado).

**Grafo de comunicación**: vértices = infectados; arista si están a ≤ 6 celdas. Cambia en cada
instante.

---

## 4. Algoritmos de búsqueda (`refugio/busqueda.py`)

Ambos usan montículo binario (`heapq`) con eliminación perezosa y comparten exactamente la misma
función de vecinos (mismo grafo, mismos costos, mismas penalizaciones y misma creencia del agente).

* **Dijkstra**: extrae el vértice con menor `g`; se detiene al cerrar el destino.
* **A\***: extrae el menor `f = g + h`, desempatando por menor `h`.
* **Dijkstra de fuente única** (superviviente): sin destino, con cota de costo.

Métricas por búsqueda: costo, longitud, nodos expandidos, generados, reaperturas, tamaño máximo de
frontera y tiempo (ms, `perf_counter`). La **comparación en sombra** (F8) ejecuta el otro algoritmo con
la misma consulta para tener datos pareados del propio juego.

### 4.1 Heurística

`h(n) = c_min · (|x_n − x_d| + |y_n − y_d|)` con `c_min = 1`.

* **Admisible**: con movimiento 4-conexo cualquier camino de `n` a `d` tiene al menos
  `|Δx| + |Δy|` aristas, y cada arista cuesta ≥ 1; por tanto `h(n) ≤ h*(n)`.
* **Consistente**: para una arista `(n, m)`, `|h(n) − h(m)| ≤ 1 ≤ c(n, m)`, luego
  `h(n) ≤ c(n, m) + h(m)`. Las penalizaciones de coordinación solo **aumentan** costos, así que se
  conserva. Con `h` consistente los valores `f` extraídos son no decrecientes y un nodo cerrado nunca
  mejora: **no hay reaperturas** (el código las admite y las cuenta; en todas las pruebas y
  experimentos fueron 0).
* **Optimalidad**: al ser admisible, A\* devuelve el mismo costo que Dijkstra. Verificado: 1000
  ejecuciones del experimento 1 con costos idénticos (assert) y 0 discrepancias en la comparación en
  sombra durante el juego.
* Se probó en `test_heuristica_consistente_en_todas_las_aristas` (todas las aristas de un mapa 40×40)
  y `test_heuristica_admisible` (contra el costo real de Dijkstra).

---

## 5. Recursividad: propagación acotada de alertas

`propagar_alerta(agente, mensaje, profundidad, visitados, vecinos_de, enlaces)` en
`refugio/comunicacion.py`:

* **Caso base 1**: `agente.id ∈ visitados` → 0 (evita ciclos y duplicados).
* **Caso base 2**: `profundidad == 0` → el agente recibe la alerta pero no la reenvía.
* **Progreso**: cada llamada usa `profundidad − 1` y agrega un agente a `visitados`; termina en a
  lo sumo `min(P, n)` niveles (P = 3).
* **Mensaje**: la confianza se multiplica por 0,8 en cada salto; se registra el número de saltos.
* **Pila**: profundidad máxima `min(P, n) + 1` marcos → O(P) = O(1) con P fijo.
* **Tiempo**: cada agente se visita una vez y busca vecinos entre los `n` agentes → O(n²) en el peor
  caso (n ≤ 24). **Espacio**: O(n) por `visitados` y la lista de enlaces.

Pruebas en `pruebas/test_recursividad.py`: cadena con límite (llegan exactamente 3 saltos),
grupo completamente conectado (cada uno recibe una sola vez), casos base y agente fuera de radio.

---

## 6. Complejidad

### 6.1 Teórica

| Procedimiento | Tiempo | Espacio |
|---|---|---|
| Dijkstra (lista de adyacencia + montículo binario) | O((V + E) log V); con E ≤ 4V → O(V log V) | O(V) (dist, padre, cerrados, frontera ≤ E) |
| A\* (misma estructura) | Peor caso O((V + E) log V); en la práctica expande solo nodos con `f < C*`, que dependen de la calidad de `h` | O(V) en el peor caso |
| A\* en términos de árbol de búsqueda | O(b^d) con b ≤ 3 (sin volver al padre) y d = profundidad de la solución; la heurística reduce el factor efectivo | O(b^d) |
| Dijkstra de fuente única con cota L | O((V_L + E_L) log V_L) sobre los vértices a costo ≤ L | O(V_L) |
| Línea de visión (Bresenham) | O(r) con r = alcance | O(r) |
| Propagación de alertas | O(n²) | O(n) + pila O(P) |
| Paso de simulación | O(n·(s + b + n)) por percepción (s sonidos, b barricadas) + búsquedas al replanificar | O(V + n) |

A\* **no** garantiza menos tiempo en todos los escenarios: cada expansión calcula `h` y la cola guarda
tuplas más grandes; si el destino está rodeado por obstáculos que obligan a rodeos largos (la
heurística subestima mucho), A\* expande casi tanto como Dijkstra y puede tardar más por expansión.

### 6.2 Experimental (resultados reales)

Experimento 1 (`resultados/benchmark_resumen.md`, `benchmark_algoritmos.csv`): 5 tamaños ×
10 semillas × 2 escenarios × 2 algoritmos × 5 repeticiones = **1000 ejecuciones**, origen y destino en
esquinas opuestas, mismo grafo y costos. Equipo: Windows 11, Intel64 Family 6 Model 142, Python 3.13.15.

| Tamaño | V medio | Dijkstra ms | A\* ms | Nodos Dijkstra | Nodos A\* | Memoria D / A\* (KB) |
|---|---|---|---|---|---|---|
| 20×20 | 222 | 1,15 | 0,56 | 222 | 82 | 31 / 18 |
| 40×40 | 977 | 5,84 | 1,20 | 977 | 138 | 124 / 34 |
| 80×80 | 3762 | 24,77 | 4,58 | 3760 | 479 | 531 / 122 |
| 120×120 | 8484 | 48,98 | 20,44 | 8483 | 1777 | 1446 / 474 |
| 160×160 | 15140 | 104,57 | 26,58 | 15140 | 2912 | 2448 / 740 |

(escenario estático; la tabla completa con desviaciones, medianas y el escenario con barricadas está
en el resumen). Observaciones:

* Dijkstra expande prácticamente **todo V** porque el destino está en la esquina opuesta; su tiempo
  crece casi linealmente con `(V + E) log V` (de 222 a 15 140 vértices el tiempo se multiplica ×91 y
  `(V+E)log V` ×124).
* A\* expande entre el 13 % y el 37 % de los nodos de Dijkstra y usa 23–57 % de su memoria.
* La **varianza de A\*** es mucho mayor (p. ej. 120×120: 20,4 ± 29,4 ms) porque depende de cuántos
  rodeos impone cada mapa; con manzanas que obligan a desvíos la ventaja baja (razón de tiempo 0,42 en
  120×120 estático frente a 0,18 en 80×80).
* Con **barricadas** sobre la ruta óptima el costo sube y A\* expande más (la heurística subestima
  más), pero mantiene el mismo costo óptimo que Dijkstra.

Dentro del juego (mapa 52×38, comparación en sombra con consultas idénticas), tras 25 s de partida:
186 búsquedas por algoritmo, A\* 22 nodos y 0,094 ms por búsqueda frente a Dijkstra 126 nodos y
0,409 ms, con el mismo costo medio (11,8) y 0 discrepancias. Las consultas del juego son cortas
(persecuciones locales), por eso la ventaja relativa es grande.

### 6.3 Agentes aislados vs coordinados (misma semilla)

Experimento 2 (`resultados/aislados_vs_coordinados.md`), semillas 1–10, piloto automático idéntico:

| Métrica (media) | Aislados | Coordinados |
|---|---|---|
| Infectados que llegaron a perseguir/interceptar | 11,8 | 17,9 |
| Máx. infectados en una misma celda | 4,1 | **1,0** |
| Tiempo-agente compartiendo celda (s) | 63,1 | **0,0** |
| Direcciones distintas de aproximación | 1,60 | **1,88** |
| Mensajes entre agentes | 0 | 347 |
| Cambios de plan | 111 | 172 |

La coordinación elimina la concentración en una celda, aumenta el número de direcciones desde las
que se acercan y moviliza más agentes gracias a las alertas locales. El resultado final del piloto
(7/10 victorias en ambos modos) muestra que el piloto, que evita activamente a los infectados, sigue
pudiendo ganar: el juego queda exigente pero no imposible.

---

## 7. Prueba de aceptación (señuelo sonoro + barricada)

`pruebas/test_aceptacion.py`, ejecutable con `python -m unittest discover -s pruebas -v`:

1. **Señuelo**: dos infectados explorando; se activa un señuelo a 5 celdas de A y a más de 25 de B.
   A pasa a INVESTIGAR con objetivo en el señuelo (evidencia con fuente «oído»); B, fuera del radio
   auditivo y de comunicación, sigue explorando y **no tiene ninguna evidencia** del sonido. Al llegar,
   A no encuentra nada, registra el descarte y vuelve a explorar.
2. **Alerta local**: un tercer infectado tras un muro (el muro atenúa el sonido y no lo oye) recibe la
   alerta de A por mensaje; en modo aislado no recibe nada.
3. **Barricada**: un infectado va por un corredor hacia un sonido; se coloca una barricada en su ruta
   a 13 celdas. En ese instante su creencia **no** la contiene y su ruta sigue pasando por ella. Solo al
   tenerla a ≤ 6 celdas en su cono la incorpora a su memoria, se registra «replanifica», la nueva ruta
   la evita y finalmente llega por el corredor alternativo.

En el juego la misma prueba se hace en vivo: seleccionar un infectado, lanzar un señuelo (Q) cerca de
él y otro lejos; o poner una barricada (B) en su ruta dibujada y ver en el panel el cambio de plan.

---

## 8. Reproducibilidad y registros

* Todo el azar sale de `random.Random(semilla)` (mapa, población, exploración de cada agente);
  la simulación usa paso fijo de 1/30 s, así que la misma semilla reproduce la misma partida con
  el piloto automático.
* `logs/partida_s<semilla>_<modo>_<algoritmo>_busquedas.csv`: cada búsqueda (instante, agente,
  estado, algoritmo, si es sombra, origen, destino, costo, longitud, expandidos, generados,
  reaperturas, frontera máxima, ms).
* `..._eventos.txt`: cambios de plan, mensajes, percepciones de barricadas, señuelos, ataques, radio.
* `..._resumen.json`: métricas de la partida.

## 9. Parámetros ajustables

Todos los umbrales (velocidades, radios de visión/ruido/comunicación, profundidad de alertas,
decaimientos, daño, tiempos) están en `refugio/config.py`. Cambiarlos no altera los algoritmos.
