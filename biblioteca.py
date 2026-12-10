"""Special graph families and deterministic layouts shared by previews and documents."""
from itertools import combinations
from math import comb, cos, hypot, pi, sin

import networkx as nx
import numpy as np
from PySide6.QtCore import QPointF

from red import posiciones_circulo


SOLIDOS = {
    "Tetrahedron": nx.tetrahedral_graph,
    "Cube": nx.cubical_graph,
    "Octahedron": nx.octahedral_graph,
    "Dodecahedron": nx.dodecahedral_graph,
    "Icosahedron": nx.icosahedral_graph,
}
PARAMETROS = {
    "Hypercube": ("Dimension (n)", 1, 7, 4),
    "Wheel": ("Vertices (n)", 4, 250, 9),
    "Star": ("Leaves (n)", 1, 249, 7),
    "Kneser": ("Set size (n)", 2, 100, 5),
    "Binary tree": ("Height (h)", 0, 6, 3),
}
DESCRIPCIONES = {
    "Petersen": "An outer pentagon and an inner five-pointed star joined by five spokes.",
    "Heawood": "The incidence graph of the Fano plane. Each vertex has degree three.",
    "Grötzsch": "A triangle-free graph that needs four colors.",
    "Hypercube": "Binary strings of length n are adjacent when they differ in exactly one bit.",
    "Wheel": "A cycle of n − 1 vertices joined to a central vertex.",
    "Star": "One central vertex joined to n leaves.",
    "Kneser": "Vertices are k-element subsets of an n-element set. Disjoint subsets are adjacent.",
    "Binary tree": "A perfect binary tree. Height counts edges from the root to a leaf.",
    **{nombre: "The vertices and edges of a regular polyhedron, drawn in the plane without crossings."
       for nombre in SOLIDOS},
}


def anillo(n, radio, giro=0):
    return [QPointF(radio * sin(2*pi*i/n + giro), -radio * cos(2*pi*i/n + giro))
            for i in range(n)]


def poliedro(g):
    # Tutte embedding: anchor one face, solve the barycentric equations inside.
    _, incrustacion = nx.check_planarity(g)
    cara = incrustacion.traverse_face(0, next(iter(g[0])))
    matriz = np.eye(len(g))
    xy = np.zeros((len(g), 2))
    for v, punto in zip(cara, anillo(len(cara), 1)):
        xy[v] = punto.x(), punto.y()
    for v in g:
        if v not in cara:
            matriz[v, list(g[v])] = -1 / g.degree(v)
    puntos = [QPointF(*par) for par in np.linalg.solve(matriz, xy)]
    # Spread the inner pentagon and decagon of the dodecahedron.
    if len(g) == 20:
        radios = [round(hypot(p.x(), p.y()), 6) for p in puntos]
        nuevos = dict(zip(sorted(set(radios)), (0.25, 0.5, 0.625, 1.0), strict=True))
        puntos = [p * (nuevos[r] / r) for p, r in zip(puntos, radios)]
    distancia = min(hypot(a.x()-b.x(), a.y()-b.y()) for a, b in combinations(puntos, 2))
    return [p * (85 / distancia) for p in puntos]


def hipercubo(n):
    if n == 1:
        return [QPointF(-60, 0), QPointF(60, 0)], [(0, 1)]
    # Gray code places a Hamiltonian cycle on each ring.
    cantidad = 2**n
    anillo_n = cantidad if n == 2 else cantidad // 2
    puntos = [None] * cantidad
    for j in range(cantidad // anillo_n):
        radio = max(100, 85 * anillo_n / (2*pi)) * (1 if not j else 1.85)
        for i, p in enumerate(anillo(anillo_n, radio, pi / anillo_n)):
            puntos[j * anillo_n + (i ^ (i >> 1))] = p
    enlaces = [(i, i ^ (1 << bit)) for i in range(cantidad) for bit in range(n)
               if not i & (1 << bit)]
    return puntos, enlaces


def especial(nombre, n=None, k=2):
    if nombre in PARAMETROS:
        _, minimo, maximo, defecto = PARAMETROS[nombre]
        n = defecto if n is None else n
        if not minimo <= n <= maximo:
            raise ValueError(f"Choose a value between {minimo} and {maximo}.")
    if nombre in SOLIDOS:
        g = SOLIDOS[nombre]()
        puntos = poliedro(g)
    elif nombre == "Petersen":
        g = nx.petersen_graph()
        puntos = anillo(5, 195) + anillo(5, 88)
    elif nombre == "Heawood":
        g = nx.heawood_graph()
        puntos = anillo(14, 205)
    elif nombre == "Grötzsch":
        g = nx.mycielskian(nx.cycle_graph(5))
        puntos = anillo(5, 205) + anillo(5, 98) + [QPointF()]
    elif nombre == "Hypercube":
        return hipercubo(n)
    elif nombre in ("Wheel", "Star"):
        hojas = n - 1 if nombre == "Wheel" else n
        g = nx.wheel_graph(n) if nombre == "Wheel" else nx.star_graph(n)
        puntos = [QPointF()] + anillo(hojas, max(135, 85 * hojas / (2*pi)))
    elif nombre == "Binary tree":
        g = nx.balanced_tree(2, n)
        puntos = [QPointF((i - (2**nivel - 1) / 2) * 85 * 2**(n-nivel), (nivel - n/2) * 100)
                  for nivel in range(n+1) for i in range(2**nivel)]
    elif nombre == "Kneser":
        if not 1 <= k <= n // 2:
            raise ValueError("Choose n ≥ 2k and k ≥ 1.")
        orden = comb(n, k)
        tamano = orden * comb(n-k, k) // 2
        if orden > 250 or tamano > 5000:
            raise ValueError(f"{orden:,} vertices and {tamano:,} edges. Reduce n or k to fit 250 vertices and 5,000 edges.")
        grupos = [set(c) for c in combinations(range(n), k)]
        enlaces = [(a, b) for a, b in combinations(range(orden), 2) if grupos[a].isdisjoint(grupos[b])]
        return posiciones_circulo(orden, 90), enlaces
    else:
        raise ValueError("Unknown graph.")
    return puntos, list(g.edges())
