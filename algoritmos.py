from collections import deque
from dataclasses import dataclass
from math import inf

import networkx as nx

from red import texto_numero as fmt


DIJKSTRA = "Dijkstra"
BFS, DFS = "Breadth-first search (BFS)", "Depth-first search (DFS)"
PRIM, KRUSKAL = "Prim", "Kruskal"
BELLMAN, FLOYD = "Bellman–Ford", "Floyd–Warshall"
COLOR, EULER, FLUJO = "Greedy coloring", "Euler trail or circuit", "Maximum flow"
EXTREMOS = (DIJKSTRA, BELLMAN, FLOYD, FLUJO)
CODIGO = {
    DIJKSTRA: ("Set source distance to 0", "Settle nearest vertex · relax outgoing edges", "Trace predecessors to target"),
    BFS: ("Enqueue source", "Dequeue · enqueue unseen neighbors", "Return discovery order"),
    DFS: ("Visit source", "Visit unseen neighbor or backtrack", "Return discovery order"),
    PRIM: ("Start a tree in each component", "Add lightest edge leaving the tree", "Return minimum spanning forest"),
    KRUSKAL: ("Sort edges by weight", "Join distinct components by lightest edge", "Return minimum spanning forest"),
    BELLMAN: ("Set source distance to 0", "Relax all edges until stable", "Check cycles · trace predecessors"),
    FLOYD: ("Initialize direct distances", "D[i,j] ← min(D[i,j], D[i,k] + D[k,j])", "Reconstruct selected shortest path"),
    COLOR: ("Order by decreasing degree", "Choose first unused neighbor color", "Count colors used"),
    EULER: ("Check degrees and connectivity", "Follow the next edge of the Euler trail", "Return trail or circuit"),
    FLUJO: ("Initialize zero flow", "Find residual path · augment flow", "Return maximum flow"),
}


@dataclass
class Paso:
    texto: str
    nodos: tuple = ()
    aristas: tuple = ()
    reemplazar: bool = False
    color: int | None = None


def camino(s, t, prev, distancia):
    if distancia == inf:
        return Paso("No path between these vertices.", reemplazar=True)
    nodos, aristas = [t], []
    while nodos[-1] != s:
        v, a = prev[nodos[-1]]
        aristas.append(a)
        nodos.append(v)
    return resultado(nodos[::-1], aristas[::-1], distancia)


def resultado(nodos, aristas, distancia):
    ruta = " → ".join(f"v{v}" for v in nodos)
    return Paso(f"Total weight: {fmt(distancia)}\n{ruta}", tuple(nodos), tuple(aristas), True)


def distancias(red, nombre, s, t):
    if nombre == DIJKSTRA:
        ruta, aristas, peso, pasos = red.dijkstra(s, t)
        padres = {}
        for v, d, mejoras in pasos:
            detalle = [f"Settle v{v} at {fmt(d)}."]
            for w, valor, a in mejoras:
                detalle.append(f"v{w} ← {fmt(valor)}")
                padres[w] = a
            yield Paso("\n".join(detalle), (v,), (padres[v],) if v in padres else ())
        yield resultado(ruta, aristas, peso) if ruta else camino(s, t, {}, inf)
        return

    vertices = list(red.nodos)
    enlaces = [(v, w, a) for v in vertices for w, a in red.adyacencia(v)]
    if nombre == BELLMAN:
        d = dict.fromkeys(vertices, inf)
        d[s] = 0
        prev = {}
        for i in range(len(vertices)):
            cambios = []
            for v, w, a in enlaces:
                if d[v] + a.peso < d[w]:
                    d[w] = d[v] + a.peso
                    prev[w] = (v, a)
                    cambios.append(w)
            if not cambios:
                break
            if i == len(vertices) - 1:
                raise ValueError("Negative cycle reachable from the source.")
            orden = tuple(dict.fromkeys(cambios))
            yield Paso(f"Pass {i+1}: " + ", ".join(f"v{v} = {fmt(d[v])}" for v in orden),
                       orden, tuple(prev[v][1] for v in orden), True)
        yield camino(s, t, prev, d[t])
        return

    if len(vertices) > 150:
        raise ValueError("Floyd–Warshall playback supports up to 150 vertices.")
    d = {v: {w: 0 if v == w else inf for w in vertices} for v in vertices}
    prev = {v: {} for v in vertices}
    for v, w, a in enlaces:
        if a.peso < d[v][w]:
            d[v][w] = a.peso
            prev[v][w] = (v, a)
    for k in vertices:
        if d[k][k] < 0:
            raise ValueError("The graph contains a negative cycle.")
        cambios = 0
        for v in vertices:
            if d[v][k] == inf:
                continue
            for w in vertices:
                valor = d[v][k] + d[k][w]
                if valor < d[v][w]:
                    d[v][w] = valor
                    prev[v][w] = prev[k][w]
                    cambios += 1
        yield Paso(f"Via v{k}: {cambios} improvements.\nSelected distance: {fmt(d[s][t])}", (k,))
    yield camino(s, t, prev[s], d[s][t])


def flujo(red, s, t):
    if s == t:
        raise ValueError("Choose distinct source and target vertices.")
    # Each physical arc has its own reverse residual arc, including parallel edges.
    vecinos = {v: [] for v in red.nodos}
    capacidades, objetos = [], []
    for v in red.nodos:
        for w, a in red.adyacencia(v):
            if a.peso < 0:
                raise ValueError("Capacities must be nonnegative.")
            i = len(capacidades)
            vecinos[v].append((w, i))
            vecinos[w].append((v, i + 1))
            capacidades.extend((a.peso, 0))
            objetos.append(a)
    total = 0
    while True:
        prev = {s: None}
        cola = deque([s])
        while cola and t not in prev:
            v = cola.popleft()
            for w, i in vecinos[v]:
                if w not in prev and capacidades[i] > 0:
                    prev[w] = (v, i)
                    cola.append(w)
        if t not in prev:
            break
        ruta, indices = [t], []
        while ruta[-1] != s:
            v, i = prev[ruta[-1]]
            indices.append(i)
            ruta.append(v)
        aumento = min(capacidades[i] for i in indices)
        total += aumento
        for i in indices:
            capacidades[i] -= aumento
            capacidades[i ^ 1] += aumento
        yield Paso(f"Augment by {fmt(aumento)} · flow {fmt(total)}", tuple(ruta[::-1]),
                   tuple(objetos[i // 2] for i in indices[::-1]), True)
    usadas = tuple(a for i, a in enumerate(objetos) if capacidades[2*i+1] > 0)
    visitados = tuple(dict.fromkeys(n.numero for a in usadas for n in (a.origen, a.destino)))
    yield Paso(f"Maximum flow: {fmt(total)}", visitados, usadas, True)


def pasos_algoritmo(red, nombre, s=None, t=None):
    if nombre in (DIJKSTRA, BELLMAN, FLOYD):
        yield from distancias(red, nombre, s, t)
        return
    if nombre == FLUJO:
        yield from flujo(red, s, t)
        return
    if nombre in (BFS, DFS):
        g = nx.DiGraph()
        g.add_nodes_from(red.nodos)
        for v in red.nodos:
            for w, a in red.adyacencia(v):
                if not g.has_edge(v, w):
                    g.add_edge(v, w, item=a)
        yield Paso(f"Start at v{s}.", (s,))
        recorrer = nx.bfs_edges if nombre == BFS else nx.dfs_edges
        cantidad = 1
        for v, w in recorrer(g, s):
            cantidad += 1
            yield Paso(f"Discover v{w} from v{v}.", (w,), (g[v][w]["item"],))
        yield Paso(f"Visited {cantidad} of {len(g)} vertices.")
        return

    tipos = {dirigida for _, _, _, dirigida in red.columnas}
    if nombre in (PRIM, KRUSKAL) and True in tipos:
        raise ValueError("Minimum spanning forests require undirected edges.")
    if nombre == EULER and len(tipos) > 1:
        raise ValueError("Choose a fully directed or undirected graph for Euler traversal.")
    g = nx.MultiDiGraph() if nombre == EULER and True in tipos else nx.MultiGraph()
    g.add_nodes_from(red.nodos)
    for v in red.nodos:
        for w, a in red.adyacencia(v):
            g.add_edge(v, w, key=a, weight=a.peso)
    if nombre in (PRIM, KRUSKAL):
        vistos = set()
        total = 0
        for v, w, a in nx.minimum_spanning_edges(g, algorithm=nombre.lower(), data=False, keys=True):
            total += a.peso
            nuevos = tuple(n for n in (v, w) if n not in vistos)
            vistos.update(nuevos)
            yield Paso(f"v{v} — v{w} · weight {fmt(a.peso)}\nRunning total: {fmt(total)}", nuevos, (a,))
        yield Paso(f"Total weight: {fmt(total)} · {nx.number_connected_components(g)} component(s)",
                   tuple(v for v in g if v not in vistos))
    elif nombre == COLOR:
        if nx.number_of_selfloops(g):
            raise ValueError("A graph with loops has no proper vertex coloring.")
        colores = nx.greedy_color(nx.Graph(g), strategy="largest_first")
        for v, c in colores.items():
            yield Paso(f"Assign color {c+1} to v{v}.", (v,), color=c)
        yield Paso(f"Greedy coloring used {len(set(colores.values()))} colors.")
    elif nombre == EULER:
        g.remove_nodes_from(list(nx.isolates(g)))
        if not g or not nx.has_eulerian_path(g):
            raise ValueError("No Euler trail with at least one edge exists.")
        for i, (v, w, a) in enumerate(nx.eulerian_path(g, keys=True)):
            yield Paso(f"Traverse v{v} → v{w}.", (w,) if i else (v, w), (a,))
        yield Paso(("Euler circuit" if nx.is_eulerian(g) else "Euler trail") + f" · {g.size()} edges")
