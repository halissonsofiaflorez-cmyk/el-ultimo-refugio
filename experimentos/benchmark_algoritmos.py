"""Experimento 1: Dijkstra vs A* con iguales mapas, orígenes, destinos y costos.

Condiciones: tamaño de mapa x escenario (estático / con barricadas que cortan la ruta óptima).
Por condición: N semillas x R repeticiones de tiempo (R >= 5). La memoria se mide en una
ejecución aparte con tracemalloc (para no contaminar los tiempos).

Uso:  python experimentos/benchmark_algoritmos.py [--tamanos 20 40 80 120 160] [--semillas 10] [--reps 5]
Salida: resultados/benchmark_algoritmos.csv y resultados/benchmark_resumen.md
"""
import argparse
import csv
import math
import os
import platform
import statistics
import sys
import tracemalloc

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from refugio.busqueda import a_estrella, costo_camino, dijkstra  # noqa: E402
from refugio.config import IMPASABLE_HUMANO  # noqa: E402
from refugio.mapa import generar_ciudad  # noqa: E402

ALGORITMOS = {"Dijkstra": dijkstra, "A*": a_estrella}


def equipo():
    return f"{platform.system()} {platform.release()} | {platform.processor() or platform.machine()} | Python {platform.python_version()}"


def extremos(ciudad):
    celdas = ciudad.alcanzables
    g = ciudad.grafo
    o = min(celdas, key=lambda c: (c[0] + c[1], c))
    d = min(celdas, key=lambda c: ((g.ancho - c[0]) + (g.alto - c[1]), c))
    return o, d


def barricadas_en_ruta(ciudad, camino, vec_base):
    """Bloquea celdas de la ruta óptima (25 %, 50 %, 75 %) sin desconectar origen y destino."""
    bloqueadas = set()
    for frac in (0.25, 0.5, 0.75):
        c = camino[int(len(camino) * frac)]
        prueba = frozenset(bloqueadas | {c})
        vec = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO, prueba)
        if dijkstra(camino[0], camino[-1], vec).encontrado:
            bloqueadas.add(c)
    return frozenset(bloqueadas)


def medir_memoria(fn, o, d, vec):
    tracemalloc.start()
    fn(o, d, vec)
    _, pico = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return pico / 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamanos", type=int, nargs="+", default=[20, 40, 80, 120, 160])
    ap.add_argument("--semillas", type=int, default=10)
    ap.add_argument("--reps", type=int, default=5)
    args = ap.parse_args()
    os.makedirs(os.path.join(RAIZ, "resultados"), exist_ok=True)
    eq = equipo()
    filas = []
    for tam in args.tamanos:
        for semilla in range(1, args.semillas + 1):
            ciudad = generar_ciudad(tam, tam, semilla, con_lugares=False)
            v, e = ciudad.grafo.contar(IMPASABLE_HUMANO)
            o, d = extremos(ciudad)
            vec0 = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO)
            base = dijkstra(o, d, vec0)
            escenarios = {"estatico": frozenset(), "barricadas": barricadas_en_ruta(ciudad, base.camino, vec0)}
            for esc, bloq in escenarios.items():
                vec = ciudad.grafo.funcion_vecinos(IMPASABLE_HUMANO, bloq)
                costos = {}
                for alg, fn in ALGORITMOS.items():
                    mem = medir_memoria(fn, o, d, vec)
                    for rep in range(1, args.reps + 1):
                        r = fn(o, d, vec)
                        assert costo_camino(r.camino, vec) == r.costo
                        costos[alg] = r.costo
                        filas.append({
                            "equipo": eq, "semilla": semilla, "tamano": f"{tam}x{tam}", "lado": tam,
                            "V": v, "E": e, "escenario": esc, "barricadas": len(bloq), "algoritmo": alg,
                            "repeticion": rep, "origen": o, "destino": d, "costo": r.costo,
                            "longitud": len(r.camino), "expandidos": r.expandidos, "generados": r.generados,
                            "reaperturas": r.reaperturas, "max_frontera": r.max_frontera,
                            "tiempo_ms": round(r.tiempo_ms, 5), "memoria_pico_kb": round(mem, 2)})
                assert costos["A*"] == costos["Dijkstra"], (tam, semilla, esc, costos)
            print(f"tamaño {tam:>3} semilla {semilla:>2}: V={v} E={e} costo={base.costo}")
    ruta_csv = os.path.join(RAIZ, "resultados", "benchmark_algoritmos.csv")
    with open(ruta_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    escribir_resumen(filas, eq, args)
    print("CSV:", ruta_csv)


def escribir_resumen(filas, eq, args):
    grupos = {}
    for f in filas:
        grupos.setdefault((f["lado"], f["escenario"], f["algoritmo"]), []).append(f)
    lineas = ["# Experimento 1 · Dijkstra vs A*", "",
              f"* Equipo: `{eq}`",
              f"* Semillas por condición: {args.semillas} (1..{args.semillas}); repeticiones de tiempo por semilla: {args.reps}",
              "* Mismo grafo, origen (esquina superior izquierda), destino (esquina inferior derecha) y costos para ambos algoritmos.",
              "* Escenario `barricadas`: hasta 3 celdas de la ruta óptima se bloquean (cambio del entorno).",
              "* Tiempo: media ± desviación de todas las repeticiones; memoria: pico de `tracemalloc` (ejecución aparte).", "",
              "| Tamaño | V medio | E medio | Escenario | Algoritmo | n | Tiempo ms (media ± sd) | Mediana ms | Nodos expandidos | Costo medio | Memoria pico KB | (V+E)·log2V |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    resumen = {}
    for (lado, esc, alg), fs in sorted(grupos.items(), key=lambda k: (k[0][0], k[0][1], k[0][2] != "Dijkstra")):
        t = [f["tiempo_ms"] for f in fs]
        v = statistics.mean(f["V"] for f in fs)
        e = statistics.mean(f["E"] for f in fs)
        nodos = statistics.mean(f["expandidos"] for f in fs)
        costo = statistics.mean(f["costo"] for f in fs)
        mem = statistics.mean(f["memoria_pico_kb"] for f in fs)
        resumen[(lado, esc, alg)] = (statistics.mean(t), nodos, mem)
        lineas.append(f"| {lado}x{lado} | {v:.0f} | {e:.0f} | {esc} | {alg} | {len(fs)} | "
                      f"{statistics.mean(t):.3f} ± {statistics.pstdev(t):.3f} | {statistics.median(t):.3f} | "
                      f"{nodos:.1f} | {costo:.1f} | {mem:.1f} | {(v + e) * math.log2(max(v, 2)):.0f} |")
    lineas += ["", "## Razón A* / Dijkstra", "",
               "| Tamaño | Escenario | Tiempo A*/D | Nodos A*/D | Memoria A*/D |", "|---|---|---|---|---|"]
    for lado in sorted({k[0] for k in resumen}):
        for esc in ("estatico", "barricadas"):
            a, d = resumen.get((lado, esc, "A*")), resumen.get((lado, esc, "Dijkstra"))
            if a and d:
                lineas.append(f"| {lado}x{lado} | {esc} | {a[0] / d[0]:.2f} | {a[1] / d[1]:.2f} | {a[2] / d[2]:.2f} |")
    lineas += ["", "En todas las ejecuciones ambos algoritmos devolvieron el mismo costo (verificado con `assert`) "
               "y el camino se validó arista por arista."]
    with open(os.path.join(RAIZ, "resultados", "benchmark_resumen.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")


if __name__ == "__main__":
    main()
