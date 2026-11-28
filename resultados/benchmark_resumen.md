# Experimento 1 · Dijkstra vs A*

* Equipo: `Windows 11 | Intel64 Family 6 Model 142 Stepping 12, GenuineIntel | Python 3.13.15`
* Semillas por condición: 10 (1..10); repeticiones de tiempo por semilla: 5
* Mismo grafo, origen (esquina superior izquierda), destino (esquina inferior derecha) y costos para ambos algoritmos.
* Escenario `barricadas`: hasta 3 celdas de la ruta óptima se bloquean (cambio del entorno).
* Tiempo: media ± desviación de todas las repeticiones; memoria: pico de `tracemalloc` (ejecución aparte).

| Tamaño | V medio | E medio | Escenario | Algoritmo | n | Tiempo ms (media ± sd) | Mediana ms | Nodos expandidos | Costo medio | Memoria pico KB | (V+E)·log2V |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20x20 | 222 | 722 | barricadas | Dijkstra | 50 | 1.016 ± 0.417 | 0.894 | 207.4 | 34.9 | 30.1 | 7364 |
| 20x20 | 222 | 722 | barricadas | A* | 50 | 0.457 ± 0.302 | 0.391 | 76.2 | 34.9 | 14.8 | 7364 |
| 20x20 | 222 | 722 | estatico | Dijkstra | 50 | 1.151 ± 0.887 | 0.914 | 221.8 | 34.4 | 31.3 | 7364 |
| 20x20 | 222 | 722 | estatico | A* | 50 | 0.563 ± 0.499 | 0.396 | 82.1 | 34.4 | 17.8 | 7364 |
| 40x40 | 977 | 3302 | barricadas | Dijkstra | 50 | 6.048 ± 1.754 | 6.002 | 973.9 | 75.0 | 123.9 | 42504 |
| 40x40 | 977 | 3302 | barricadas | A* | 50 | 1.709 ± 1.443 | 1.316 | 188.9 | 75.0 | 43.4 | 42504 |
| 40x40 | 977 | 3302 | estatico | Dijkstra | 50 | 5.835 ± 1.430 | 5.966 | 976.9 | 74.6 | 123.9 | 42504 |
| 40x40 | 977 | 3302 | estatico | A* | 50 | 1.195 ± 0.720 | 0.912 | 138.2 | 74.6 | 33.7 | 42504 |
| 80x80 | 3762 | 12548 | barricadas | Dijkstra | 50 | 22.059 ± 6.896 | 23.411 | 3756.6 | 155.3 | 530.8 | 193725 |
| 80x80 | 3762 | 12548 | barricadas | A* | 50 | 4.701 ± 4.241 | 3.283 | 558.1 | 155.3 | 133.7 | 193725 |
| 80x80 | 3762 | 12548 | estatico | Dijkstra | 50 | 24.774 ± 5.884 | 24.340 | 3760.1 | 154.7 | 530.8 | 193725 |
| 80x80 | 3762 | 12548 | estatico | A* | 50 | 4.579 ± 3.120 | 3.572 | 478.5 | 154.7 | 122.3 | 193725 |
| 120x120 | 8484 | 28249 | barricadas | Dijkstra | 50 | 53.137 ± 16.967 | 55.005 | 8479.6 | 235.2 | 1445.7 | 479383 |
| 120x120 | 8484 | 28249 | barricadas | A* | 50 | 14.358 ± 17.068 | 7.131 | 1643.1 | 235.2 | 422.8 | 479383 |
| 120x120 | 8484 | 28249 | estatico | Dijkstra | 50 | 48.978 ± 16.079 | 47.335 | 8482.7 | 235.1 | 1445.8 | 479383 |
| 120x120 | 8484 | 28249 | estatico | A* | 50 | 20.444 ± 29.435 | 12.710 | 1777.2 | 235.1 | 474.0 | 479383 |
| 160x160 | 15140 | 50570 | barricadas | Dijkstra | 50 | 96.457 ± 23.023 | 100.711 | 15136.9 | 315.7 | 2447.9 | 912460 |
| 160x160 | 15140 | 50570 | barricadas | A* | 50 | 32.114 ± 31.654 | 21.354 | 3224.5 | 315.7 | 769.8 | 912460 |
| 160x160 | 15140 | 50570 | estatico | Dijkstra | 50 | 104.572 ± 17.990 | 103.821 | 15139.9 | 315.5 | 2447.9 | 912460 |
| 160x160 | 15140 | 50570 | estatico | A* | 50 | 26.580 ± 24.699 | 15.849 | 2912.0 | 315.5 | 740.4 | 912460 |

## Razón A* / Dijkstra

| Tamaño | Escenario | Tiempo A*/D | Nodos A*/D | Memoria A*/D |
|---|---|---|---|---|
| 20x20 | estatico | 0.49 | 0.37 | 0.57 |
| 20x20 | barricadas | 0.45 | 0.37 | 0.49 |
| 40x40 | estatico | 0.20 | 0.14 | 0.27 |
| 40x40 | barricadas | 0.28 | 0.19 | 0.35 |
| 80x80 | estatico | 0.18 | 0.13 | 0.23 |
| 80x80 | barricadas | 0.21 | 0.15 | 0.25 |
| 120x120 | estatico | 0.42 | 0.21 | 0.33 |
| 120x120 | barricadas | 0.27 | 0.19 | 0.29 |
| 160x160 | estatico | 0.25 | 0.19 | 0.30 |
| 160x160 | barricadas | 0.33 | 0.21 | 0.31 |

En todas las ejecuciones ambos algoritmos devolvieron el mismo costo (verificado con `assert`) y el camino se validó arista por arista.
