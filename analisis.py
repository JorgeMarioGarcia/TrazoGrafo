"""Exact graph searches run in a cancellable child process, without Qt objects."""
from functools import lru_cache
from itertools import combinations
import json
import sys

import networkx as nx


ISO = "Isomorphism"
COLOR = "Optimal coloring"
INDEPENDIENTE = "Maximum independent set"
CLIQUE = "Maximum clique"
DOMINACION = "Minimum dominating set"
PAREJAS = "Maximum and perfect matching"
HAMILTON = "Hamiltonian path and cycle"
CORTES = "Bridges and articulation points"
POLINOMIO = "Chromatic polynomial"
ESPECTRO = "Adjacency and Laplacian spectra"
PLANO = "Planarity and embedding"
ANALISIS = (ISO, COLOR, INDEPENDIENTE, CLIQUE, DOMINACION, PAREJAS, HAMILTON,
            CORTES, POLINOMIO, ESPECTRO, PLANO)


def coloracion(g):
    if nx.is_bipartite(g):
        return nx.bipartite.color(g) if g.size() else dict.fromkeys(g, 0)
    mejor = nx.greedy_color(g, strategy="saturation_largest_first")
    limite = max(mejor.values()) + 1
    inferior = max(3, nx.approximation.large_clique_size(g))
    colores = {}

    def buscar(usados):
        nonlocal mejor, limite
        if usados >= limite or limite == inferior:
            return
        if len(colores) == len(g):
            mejor, limite = colores.copy(), usados
            return
        def vecinos(v):
            return {colores[u] for u in g[v] if u in colores}
        v = max((v for v in g if v not in colores), key=lambda v: (len(vecinos(v)), g.degree(v)))
        prohibidos = vecinos(v)
        for c in range(min(usados+1, limite-1)):
            if c not in prohibidos:
                colores[v] = c
                buscar(max(usados, c+1))
                del colores[v]

    buscar(0)
    return mejor


def dominantes(g):
    resultado = []
    for componente in nx.connected_components(g):
        orden = sorted(componente, key=g.degree.__getitem__, reverse=True)
        bits = {v: 1 << i for i, v in enumerate(orden)}
        vecinos = {v: bits[v] | sum(bits[w] for w in g[v]) for v in orden}
        todos = (1 << len(orden)) - 1
        inferior = (len(orden) + g.degree(orden[0])) // (g.degree(orden[0])+1)
        for k in range(inferior, len(orden)+1):
            for grupo in combinations(orden, k):
                cobertura = 0
                for v in grupo:
                    cobertura |= vecinos[v]
                if cobertura == todos:
                    resultado.extend(grupo)
                    break
            else:
                continue
            break
    return sorted(resultado)


def hamilton(g):
    if not nx.is_connected(g):
        return [], []
    orden = sorted(g, key=lambda v: g.degree(v))

    def intentar(inicio, cerrar):
        ruta, vistos = [inicio], {inicio}

        def visitar(v):
            if len(ruta) == len(g):
                return not cerrar or g.has_edge(v, inicio)
            for w in sorted((u for u in g[v] if u not in vistos), key=lambda u: g.degree(u)):
                ruta.append(w)
                vistos.add(w)
                if visitar(w):
                    return True
                vistos.remove(w)
                ruta.pop()
            return False

        return ruta if visitar(inicio) else []

    if len(g) >= 3 and g.degree(orden[0]) >= 2 and nx.is_biconnected(g):
        ruta = intentar(orden[0], True)
        if ruta:
            return ruta, ruta + [ruta[0]]
    hojas = [v for v in orden if g.degree(v) == 1]
    if len(hojas) <= 2:
        for v in hojas[:1] or orden:
            ruta = intentar(v, False)
            if ruta:
                return ruta, []
    return [], []


def polinomio(g):
    """Coefficients in ascending degree. Factor components and simplicial vertices."""
    def multiplicar(a, b):
        resultado = [0] * (len(a)+len(b)-1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                resultado[i+j] += x*y
        return tuple(resultado)

    def resolver(grafo):
        h = nx.convert_node_labels_to_integers(grafo, ordering="sorted")
        return calcular(len(h), tuple(sorted((min(a,b), max(a,b)) for a,b in h.edges)))

    @lru_cache(maxsize=4096)
    def calcular(n, aristas):
        if not aristas:
            return (0,)*n + (1,)
        h = nx.Graph()
        h.add_nodes_from(range(n))
        h.add_edges_from(aristas)
        if not nx.is_connected(h):
            valor = (1,)
            for c in nx.connected_components(h):
                valor = multiplicar(valor, resolver(h.subgraph(c)))
            return valor
        for v in sorted(h, key=lambda x: h.degree(x)):
            if all(h.has_edge(a,b) for a,b in combinations(h[v], 2)):
                grado = h.degree(v)
                h.remove_node(v)
                return multiplicar((-grado, 1), resolver(h))
        a, b = aristas[0]
        contraido = nx.contracted_nodes(h, a, b, self_loops=False)
        h.remove_edge(a, b)
        borrado = list(resolver(h))
        for i, valor in enumerate(resolver(contraido)):
            borrado[i] -= valor
        return tuple(borrado)

    return list(resolver(g))


def analizar(tipo, g, h=None):
    if not g:
        raise ValueError("Add vertices before running an analysis.")
    if tipo == ISO:
        if h is None:
            raise ValueError("Choose a second graph.")
        comparador = nx.isomorphism.GraphMatcher(g, h)
        coincide = comparador.is_isomorphic()
        return dict(coincide=coincide, pares=sorted(comparador.mapping.items()) if coincide else [])
    if tipo == COLOR:
        colores = coloracion(g)
        return dict(clases=sorted(colores.items()), numero=len(set(colores.values())))
    if tipo in (CLIQUE, INDEPENDIENTE):
        if len(g) > 1500 and tipo == INDEPENDIENTE:
            raise ValueError("The complement is too large for this analysis.")
        base = g if tipo == CLIQUE else nx.complement(g)
        grupo, _ = nx.max_weight_clique(base, weight=None)
        return dict(grupo=sorted(grupo))
    if tipo == DOMINACION:
        return dict(grupo=dominantes(g))
    if tipo == PAREJAS:
        pares = sorted(tuple(sorted(e)) for e in nx.max_weight_matching(g, maxcardinality=True, weight=None))
        return dict(pares=pares, perfecto=2*len(pares) == len(g))
    if tipo == HAMILTON:
        camino, ciclo = hamilton(g)
        return dict(camino=camino, ciclo=ciclo)
    if tipo == CORTES:
        return dict(puentes=sorted(nx.bridges(g)), cortes=sorted(nx.articulation_points(g)))
    if tipo == POLINOMIO:
        if len(g) > 100:
            raise ValueError("The polynomial supports up to 100 vertices.")
        return dict(coeficientes=polinomio(g))
    if tipo == ESPECTRO:
        if len(g) > 1500:
            raise ValueError("Spectra support up to 1,500 vertices.")
        import numpy as np
        a = nx.to_numpy_array(g, weight=None)
        l = np.diag(a.sum(axis=1)) - a
        return dict(adyacencia=np.linalg.eigvalsh(a).tolist(), laplaciana=np.linalg.eigvalsh(l).tolist())
    if tipo == PLANO:
        plano, certificado = nx.check_planarity(g, counterexample=True)
        if not plano:
            return dict(plano=False, obstruccion=list(certificado.edges))
        pos = nx.combinatorial_embedding_to_pos(certificado)
        return dict(plano=True, posiciones=[[v, *pos[v]] for v in g])
    raise ValueError("Unknown analysis.")


def grafo(datos):
    g = nx.Graph()
    g.add_nodes_from(datos[0])
    g.add_edges_from(datos[1])
    return g


if __name__ == "__main__":
    tipo, datos, otro = json.load(sys.stdin)
    try:
        resultado = analizar(tipo, grafo(datos), grafo(otro) if otro is not None else None)
    except RecursionError:
        resultado = {"error": "Search depth exceeded. Try a smaller graph."}
    except (ValueError, nx.NetworkXException) as error:
        resultado = {"error": str(error)}
    print(json.dumps(resultado))
