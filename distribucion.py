"""Layout helpers. Node IDs and edge directions are independent of positions."""
from itertools import combinations
from math import hypot, sqrt
from random import Random

import networkx as nx
from PySide6.QtCore import QPointF

from organizacion import CLAVE_BLOQUEADO
from red import Red


def renumerar(escena, inicio=1, reemplazar=False):
    red = Red(escena)
    # Ascending IDs keep the canonical endpoint order and all edge controls.
    for nuevo, (viejo, nodo) in enumerate(red.nodos.items(), inicio):
        nodo.numero = nuevo
        if reemplazar or nodo.etiqueta.text() == str(viejo):
            nodo.cambiar_etiqueta(str(nuevo))
    escena.siguiente_numero = inicio + len(red.nodos)
    escena.aristas_por_par = {(a.origen.numero, a.destino.numero): a.paralelas for a in red.aristas}
    escena.historial.registrar("Renumber vertices")


def estructura(red):
    g = nx.Graph()
    g.add_nodes_from(red.nodos)
    g.add_edges_from((a, b) for _, a, b, _ in red.columnas if a != b)
    return g


def fuerzas(red, espacio):
    g = estructura(red)
    fijos = [v for v, nodo in red.nodos.items() if nodo.data(CLAVE_BLOQUEADO)]
    if len(fijos) == len(g):
        return {v: nodo.scenePos() for v, nodo in red.nodos.items()}
    radio = espacio * sqrt(len(g))
    rng = Random(42)
    inicial = {v: (n.scenePos().x(), n.scenePos().y()) if v in fijos else
               (rng.uniform(-radio, radio), rng.uniform(-radio, radio)) for v, n in red.nodos.items()}
    pos = nx.spring_layout(g, pos=inicial, fixed=fijos or None, k=espacio,
                           iterations=70, scale=radio, seed=42)
    if not fijos and len(g) > 1:
        minimo = min(hypot(*(pos[a]-pos[b])) for a, b in combinations(g, 2))
        if 0 < minimo < espacio:
            pos = {v: p * (espacio/minimo) for v, p in pos.items()}
    return {v: QPointF(*p) for v, p in pos.items()}


def cruces(g, puntos, limite=None):
    def lado(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])

    valor = 0
    for (i, j), (k, l) in combinations(g.edges, 2):
        if i in (k, l) or j in (k, l):
            continue
        a, b, c, d = puntos[i], puntos[j], puntos[k], puntos[l]
        if lado(a,b,c)*lado(a,b,d) < 0 and lado(c,d,a)*lado(c,d,b) < 0:
            valor += 1
            if limite is not None and valor >= limite:
                break
    return valor


def reducir_cruces(red, espacio):
    g = estructura(red)
    puntos = {v: (n.scenePos().x(), n.scenePos().y()) for v, n in red.nodos.items()}
    libres = [v for v in g if not red.nodos[v].data(CLAVE_BLOQUEADO)]
    antes = mejor = cruces(g, puntos)
    if mejor and len(libres) == len(g) and nx.is_planar(g):
        pos = nx.planar_layout(g, scale=espacio*len(g))
        candidato = {v: tuple(map(float, p)) for v, p in pos.items()}
        if not cruces(g, candidato, 1):
            puntos, mejor = candidato, 0
    if mejor and len(libres) > 1:
        rng = Random(42)
        # Bound the work on dense graphs. Only keep strictly improving swaps.
        for _ in range(min(800, 2000000 // max(1, g.size()**2))):
            a, b = rng.sample(libres, 2)
            puntos[a], puntos[b] = puntos[b], puntos[a]
            actual = cruces(g, puntos, mejor)
            if actual < mejor:
                mejor = actual
                if not mejor:
                    break
            else:
                puntos[a], puntos[b] = puntos[b], puntos[a]
    return {v: QPointF(*p) for v, p in puntos.items()}, antes, mejor
