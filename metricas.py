"""Graph invariants of the underlying undirected multigraph."""
import json
import sys
from time import monotonic

import networkx as nx


def resumen(vertices, enlaces):
    grafo = nx.MultiGraph()
    grafo.add_nodes_from(vertices)
    grafo.add_edges_from(enlaces)
    grados = sorted((d for _, d in grafo.degree()), reverse=True)
    datos = {"Order": len(vertices), "Size": len(enlaces)}
    if not grados:
        return datos
    datos.update({
        "Maximum degree": grados[0], "Minimum degree": grados[-1],
        "Degree sequence": "(" + ", ".join(map(str, grados)) + ")",
        "Connected": nx.is_connected(grafo), "Bipartite": nx.is_bipartite(grafo),
        "Regular": grados[0] == grados[-1],
    })
    if nx.number_of_selfloops(grafo):
        datos["Chromatic number"] = "No coloring"
    elif datos["Bipartite"]:
        datos["Chromatic number"] = 2 if enlaces else 1
    return datos


def cromatico(grafo, segundos=3):
    """Non-bipartite simple graph. Only report an integer for a proven optimum."""
    limite = monotonic() + segundos
    colores = {}
    mejor = max(nx.coloring.greedy_color(grafo, strategy="largest_first").values()) + 1
    if mejor == 3 or grafo.number_of_edges() == len(grafo) * (len(grafo) - 1) // 2:
        return mejor

    def buscar(usados):
        nonlocal mejor
        if usados >= mejor or mejor == 3:
            return
        if len(colores) == len(grafo):
            mejor = usados
            return
        if monotonic() >= limite:
            raise TimeoutError
        # DSATUR: branch on the vertex with most distinct neighbor colors.
        candidatos = (v for v in grafo if v not in colores)
        def vecinos(v):
            return {colores[w] for w in grafo[v] if w in colores}
        v = max(candidatos, key=lambda w: (len(vecinos(w)), grafo.degree(w)))
        prohibidos = vecinos(v)
        for c in range(min(usados + 1, mejor - 1)):
            if c not in prohibidos:
                colores[v] = c
                buscar(max(usados, c + 1))
                del colores[v]

    try:
        buscar(0)
    except (TimeoutError, RecursionError):
        return f"3 ≤ χ ≤ {mejor}"
    return mejor


def avanzadas(vertices, enlaces, calcular_color):
    grafo = nx.Graph()
    grafo.add_nodes_from(vertices)
    grafo.add_edges_from((a, b) for a, b in enlaces if a != b)
    datos = {"Planar": nx.is_planar(grafo)}
    if nx.is_connected(grafo):
        distancias = nx.eccentricity(grafo).values()
        datos.update({"Diameter": max(distancias), "Radius": min(distancias)})
    if calcular_color:
        datos["Chromatic number"] = cromatico(grafo)
    return datos


if __name__ == "__main__":
    print(json.dumps(avanzadas(*json.load(sys.stdin))))
