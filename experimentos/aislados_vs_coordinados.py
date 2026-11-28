"""Experimento 2: agentes aislados vs coordinados con la MISMA semilla.

La protagonista la controla el piloto automático (guion fijo). Lo único que cambia entre condiciones es si
los infectados se comunican (alertas recursivas), reparten aproximaciones (flancos) y evitan
compartir celda. Se registran métricas de detección, persecución, concentración y resultado.

Uso:  python experimentos/aislados_vs_coordinados.py [--semillas 10] [--tmax 300]
Salida: resultados/aislados_vs_coordinados.csv y resultados/aislados_vs_coordinados.md
"""
import argparse
import csv
import os
import platform
import statistics
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from refugio.bot import PilotoAutomatico  # noqa: E402
from refugio.mundo import Mundo  # noqa: E402

DT = 1 / 30


def correr(semilla, coordinado, tmax):
    m = Mundo(semilla=semilla, coordinado=coordinado)
    piloto = PilotoAutomatico()
    t0 = time.perf_counter()
    while m.estado == "jugando" and m.t < tmax:
        m.actualizar(DT, piloto.entrada(m, DT))
    r = m.resumen_metricas()
    r["tiempo_real_s"] = round(time.perf_counter() - t0, 2)
    r["discrepancias_costo"] = m.discrepancias
    r["equipo"] = f"{platform.system()} | {platform.processor() or platform.machine()} | Python {platform.python_version()}"
    m.guardar_registros(os.path.join(RAIZ, "resultados", "registros_experimento2"),
                        "_coord" if coordinado else "_aisl")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semillas", type=int, default=10)
    ap.add_argument("--tmax", type=float, default=300)
    args = ap.parse_args()
    filas = []
    for s in range(1, args.semillas + 1):
        for coord in (False, True):
            r = correr(s, coord, args.tmax)
            filas.append(r)
            print(f"semilla {s:>2} {r['modo']:<10} {r['estado']:<9} t={r['t_simulado']:>6} "
                  f"detección={r['t_primera_deteccion']} perseguidores={r['perseguidores_unicos']} "
                  f"apilados={r['max_infectados_misma_celda']} direcciones={r['direcciones_aproximacion_media']}")
    os.makedirs(os.path.join(RAIZ, "resultados"), exist_ok=True)
    with open(os.path.join(RAIZ, "resultados", "aislados_vs_coordinados.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    metricas = [("t_primera_deteccion", "Primera detección de la protagonista (s)"),
                ("perseguidores_unicos", "Infectados que llegaron a perseguir/interceptar"),
                ("max_infectados_misma_celda", "Máx. infectados en una misma celda"),
                ("tiempo_celda_compartida_s", "Tiempo-agente compartiendo celda (s)"),
                ("direcciones_aproximacion_media", "Direcciones distintas de aproximación (≤6 celdas)"),
                ("mordidas", "Mordidas a la protagonista"), ("mensajes", "Mensajes entre agentes"),
                ("cambios_plan", "Cambios de plan"), ("t_simulado", "Duración de la partida (s)")]
    lineas = ["# Experimento 2 · Infectados aislados vs coordinados", "",
              f"* Equipo: `{filas[0]['equipo']}`",
              f"* Semillas 1..{args.semillas}; la misma semilla produce el mismo mapa, la misma población inicial "
              "y el mismo comportamiento del piloto; solo cambia la coordinación.",
              f"* Límite de simulación: {args.tmax:.0f} s, paso fijo {DT:.4f} s.", "",
              "| Métrica | Aislados (media) | Coordinados (media) |", "|---|---|---|"]
    for clave, nombre in metricas:
        vals = {}
        for modo in ("aislado", "coordinado"):
            xs = [f[clave] for f in filas if f["modo"] == modo and f[clave] is not None]
            vals[modo] = f"{statistics.mean(xs):.2f}" if xs else "—"
        lineas.append(f"| {nombre} | {vals['aislado']} | {vals['coordinado']} |")
    for modo in ("aislado", "coordinado"):
        res = [f["estado"] for f in filas if f["modo"] == modo]
        lineas.append(f"| Resultado del piloto ({modo}) | " + (f"victorias {res.count('victoria')}/{len(res)}" if modo == "aislado" else "") +
                      " | " + (f"victorias {res.count('victoria')}/{len(res)}" if modo == "coordinado" else "") + " |")
    lineas += ["", "## Por semilla", "", "| Semilla | Modo | Resultado | Detección (s) | Perseguidores | Máx. apilados | Direcciones | Mordidas | Mensajes |",
               "|---|---|---|---|---|---|---|---|---|"]
    for f in filas:
        lineas.append(f"| {f['semilla']} | {f['modo']} | {f['estado']} | {f['t_primera_deteccion']} | {f['perseguidores_unicos']} | "
                      f"{f['max_infectados_misma_celda']} | {f['direcciones_aproximacion_media']} | {f['mordidas']} | {f['mensajes']} |")
    with open(os.path.join(RAIZ, "resultados", "aislados_vs_coordinados.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print("Resultados en resultados/aislados_vs_coordinados.*")


if __name__ == "__main__":
    main()
