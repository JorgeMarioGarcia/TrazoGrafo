"""Operations on copies of the topology of open documents."""
from itertools import product
from math import comb

import networkx as nx
from PySide6.QtCore import QPointF

from red import posiciones_circulo, posiciones_columnas


COMPLEMENTO = "Complement"
UNION = "Disjoint union"
JOIN = "Join"
CARTESIANO = "Cartesian product"
TENSORIAL = "Tensor product"
FUERTE = "Strong product"
LINEA = "Line graph"
CONTRACCION = "Edge contraction"
PRODUCTOS = {CARTESIANO: nx.cartesian_product, TENSORIAL: nx.tensor_product, FUERTE: nx.strong_product}
BINARIAS = (UNION, JOIN, *PRODUCTOS)
OPERACIONES = {
    COMPLEMENTO: "Connect distinct vertices exactly where G has no edge.",
    UNION: "Keep separate copies of G and H with no edges between them.",
    JOIN: "Join every vertex of G to every vertex of H. Directed joins add arcs both ways.",
    CARTESIANO: "One coordinate stays fixed and the other follows an edge.",
    TENSORIAL: "Both coordinates follow edges simultaneously.",
    FUERTE: "Combine the edges of the Cartesian and tensor products.",
    LINEA: "Each edge becomes a vertex. Connect incident edges or consecutive directed arcs.",
    CONTRACCION: "Merge the chosen endpoints, removing loops and duplicate edges.",
}


def topologia(red, simple=False):
    tipos = {d for _, _, _, d in red.columnas}
    if len(tipos) > 1 and not simple:
        raise ValueError("Mixed graph. Select the simple undirected option.")
    g = nx.DiGraph() if True in tipos and not simple else nx.Graph()
    for v, nodo in red.nodos.items():
        g.add_node(v, pos=nodo.scenePos())
    for _, a, b, _ in red.columnas:
        if a == b or g.has_edge(a, b):
            if simple:
                continue
            raise ValueError("Loops or parallel edges detected. Select the simple undirected option.")
        g.add_edge(a, b)
    return g


def comprobar(n, m):
    if n > 1000 or m > 5000:
        raise ValueError(f"Result exceeds the limit of 1,000 vertices or 5,000 edges ({n:,} vertices, {m:,} edges).")


def eje(g):
    simple = g.to_undirected(as_view=True)
    orden = list(g)
    if len(g) > 2 and nx.is_tree(simple) and max(dict(simple.degree()).values()) == 2:
        inicio = next(v for v in g if simple.degree(v) == 1)
        orden = nx.dfs_preorder_nodes(simple, inicio)
    return {v: (i-(len(g)-1)/2)*105 for i, v in enumerate(orden)}


def operar(nombre, g, h=None, arista=None):
    n, m = len(g), g.size()
    if nombre in BINARIAS:
        if h is None:
            raise ValueError("Choose a second graph.")
        if g.is_directed() != h.is_directed():
            if m and h.size():
                raise ValueError("Choose two graphs of the same type or use the simple undirected option.")
            g, h = g.to_directed(), h.to_directed()
        p, q = len(h), h.size()
    dirigido = g.is_directed()
    factor = 2 if dirigido else 1
    if nombre == COMPLEMENTO:
        comprobar(n, factor * comb(n, 2) - m)
        r = nx.complement(g)
        puntos = posiciones_circulo(n, 105)
        etiquetas = list(map(str, r))
    elif nombre in (UNION, JOIN):
        comprobar(n+p, m+q + (factor*n*p if nombre == JOIN else 0))
        r = nx.disjoint_union(g, h)
        if nombre == JOIN:
            r.add_edges_from(product(range(n), range(n, n+p)))
            if dirigido:
                r.add_edges_from(product(range(n, n+p), range(n)))
        etiquetas = [f"G{v}" for v in g] + [f"H{v}" for v in h]
        puntos = []
        for grafo, lado in ((g, -1), (h, 1)):
            if not grafo:
                continue
            coords = [grafo.nodes[v]["pos"] for v in grafo]
            borde = (max if lado < 0 else min)(v.x() for v in coords)
            centro = (min(v.y() for v in coords) + max(v.y() for v in coords)) / 2
            puntos.extend(v + QPointF(lado*85 - borde, -centro) for v in coords)
        if nombre == JOIN and n and p:
            puntos = posiciones_columnas(n, p, 105) if all(
                abs(a-b) == 1 for a, b in r.edges() if (a < n) == (b < n)
            ) else posiciones_circulo(n+p, 105)
    elif nombre in PRODUCTOS:
        cart = m*p + q*n
        tensor = m*q if dirigido else 2*m*q
        comprobar(n*p, {CARTESIANO: cart, TENSORIAL: tensor, FUERTE: cart+tensor}[nombre])
        r = PRODUCTOS[nombre](g, h)
        xs, ys = eje(g), eje(h)
        puntos = [QPointF(xs[a], ys[b]) for a, b in r]
        if any(abs(xs[a]-xs[b]) > 105 for a, b in g.edges) or any(
                abs(ys[a]-ys[b]) > 105 for a, b in h.edges):
            # A grid would draw long edges straight through intermediate vertices.
            puntos = posiciones_circulo(len(r), 105)
        etiquetas = [f"({a},{b})" for a, b in r]
    elif nombre == LINEA:
        cantidad = (sum(g.in_degree(v)*g.out_degree(v) for v in g) if dirigido
                    else sum(comb(d, 2) for _, d in g.degree()))
        comprobar(m, cantidad)
        r = nx.line_graph(g)
        puntos = [(g.nodes[a]["pos"] + g.nodes[b]["pos"]) / 2 for a, b in r]
        etiquetas = [f"{a}>{b}" if dirigido else f"{a}-{b}" for a, b in r]
    elif nombre == CONTRACCION:
        if arista is None or not g.has_edge(*arista):
            raise ValueError("Select an edge to contract.")
        a, b = arista
        r = nx.contracted_nodes(g, a, b, self_loops=False)
        r.remove_edges_from(list(nx.selfloop_edges(r)))
        medio = (g.nodes[a]["pos"] + g.nodes[b]["pos"]) / 2
        puntos = [medio if v == a else g.nodes[v]["pos"] for v in r]
        etiquetas = [f"{a}+{b}" if v == a else str(v) for v in r]
    else:
        raise ValueError("Unknown operation.")
    comprobar(len(r), r.size())
    # Midpoints and imported coordinates can coincide.
    if nombre not in PRODUCTOS and any((puntos[i]-puntos[j]).manhattanLength() < 75
                                       for i in range(len(puntos)) for j in range(i)):
        puntos = posiciones_circulo(len(r), 105)
    indices = {v: i for i, v in enumerate(r)}
    enlaces = [(indices[a], indices[b]) for a, b in r.edges()]
    return puntos, enlaces, etiquetas, dirigido
