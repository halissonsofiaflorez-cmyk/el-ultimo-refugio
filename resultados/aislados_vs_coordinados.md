# Experimento 2 · Infectados aislados vs coordinados

* Equipo: `Windows | Intel64 Family 6 Model 142 Stepping 12, GenuineIntel | Python 3.13.15`
* Semillas 1..10; la misma semilla produce el mismo mapa, la misma población inicial y el mismo comportamiento del piloto; solo cambia la coordinación.
* Límite de simulación: 300 s, paso fijo 0.0333 s.

| Métrica | Aislados (media) | Coordinados (media) |
|---|---|---|
| Primera detección de la protagonista (s) | 8.15 | 8.78 |
| Infectados que llegaron a perseguir/interceptar | 11.80 | 17.90 |
| Máx. infectados en una misma celda | 4.10 | 1.00 |
| Tiempo-agente compartiendo celda (s) | 63.05 | 0.00 |
| Direcciones distintas de aproximación (≤6 celdas) | 1.60 | 1.88 |
| Mordidas a la protagonista | 7.90 | 8.30 |
| Mensajes entre agentes | 0.00 | 347.30 |
| Cambios de plan | 111.10 | 172.20 |
| Duración de la partida (s) | 74.40 | 64.13 |
| Resultado del piloto (aislado) | victorias 7/10 |  |
| Resultado del piloto (coordinado) |  | victorias 7/10 |

## Por semilla

| Semilla | Modo | Resultado | Detección (s) | Perseguidores | Máx. apilados | Direcciones | Mordidas | Mensajes |
|---|---|---|---|---|---|---|---|---|
| 1 | aislado | victoria | 3.43 | 14 | 4 | 1.567 | 2 | 0 |
| 1 | coordinado | derrota | 3.43 | 18 | 1 | 2.511 | 13 | 243 |
| 2 | aislado | victoria | 18.73 | 15 | 5 | 1.607 | 6 | 0 |
| 2 | coordinado | victoria | 13.83 | 18 | 1 | 1.789 | 4 | 427 |
| 3 | aislado | derrota | 12.43 | 3 | 2 | 1.974 | 13 | 0 |
| 3 | coordinado | victoria | 7.53 | 19 | 1 | 2.082 | 7 | 467 |
| 4 | aislado | derrota | 5.8 | 18 | 5 | 1.567 | 13 | 0 |
| 4 | coordinado | victoria | 5.8 | 16 | 1 | 1.825 | 6 | 428 |
| 5 | aislado | derrota | 7.1 | 9 | 5 | 1.474 | 13 | 0 |
| 5 | coordinado | victoria | 7.1 | 18 | 1 | 1.644 | 6 | 231 |
| 6 | aislado | victoria | 14.17 | 10 | 3 | 1.64 | 10 | 0 |
| 6 | coordinado | victoria | 30.23 | 18 | 1 | 1.155 | 4 | 91 |
| 7 | aislado | victoria | 2.77 | 10 | 6 | 1.153 | 2 | 0 |
| 7 | coordinado | derrota | 2.77 | 16 | 1 | 1.74 | 13 | 317 |
| 8 | aislado | victoria | 5.8 | 11 | 3 | 1.769 | 7 | 0 |
| 8 | coordinado | derrota | 5.8 | 13 | 1 | 2.302 | 13 | 236 |
| 9 | aislado | victoria | 8.03 | 13 | 4 | 1.746 | 5 | 0 |
| 9 | coordinado | victoria | 8.03 | 20 | 1 | 1.731 | 10 | 325 |
| 10 | aislado | victoria | 3.23 | 15 | 4 | 1.509 | 8 | 0 |
| 10 | coordinado | victoria | 3.23 | 23 | 1 | 1.992 | 7 | 708 |
