from collections import deque
from heapq import heappop, heappush
from itertools import combinations, product
from math import ceil, cos, inf, pi, sin, sqrt
from random import random, sample, uniform

from PySide6.QtCore import QPointF, Qt

from aristas import Arista
from nodos import Nodo


ESPACIO_NODOS = 80
FAMILIA_ALEATORIA = "Aleatorio"
FAMILIAS = ("Camino", "Ciclo", "Completo", "Bipartito completo", FAMILIA_ALEATORIA)


def posiciones_circulo(cantidad, espacio=ESPACIO_NODOS):
    if cantidad <= 1:
        return [QPointF()] * cantidad
    radio = espacio / (2 * sin(pi / cantidad))
    return [
        QPointF(radio * sin(2 * pi * i / cantidad), -radio * cos(2 * pi * i / cantidad))
        for i in range(cantidad)
    ]


def posiciones_columnas(izquierda, derecha, espacio=ESPACIO_NODOS):
    separacion = max(espacio * 2, espacio * max(izquierda, derecha) / 3)
    return [
        QPointF(x, (i - (cantidad - 1) / 2) * espacio)
        for cantidad, x in ((izquierda, -separacion / 2), (derecha, separacion / 2))
        for i in range(cantidad)
    ]


def posiciones_aleatorias(cantidad):
    lado = ceil(sqrt(cantidad * 2))
    origen = (lado - 1) / 2
    paso = ESPACIO_NODOS
    margen = paso * 0.2
    return [
        QPointF((celda % lado - origen) * paso + uniform(-margen, margen),
                (celda // lado - origen) * paso + uniform(-margen, margen))
        for celda in sample(range(lado * lado), cantidad)
    ]


def generar_familia(familia, n, m=1, probabilidad=0.3):
    if n < (3 if familia == "Ciclo" else 1) or (familia == "Bipartito completo" and m < 1):
        raise ValueError("The selected family requires more vertices.")
    if familia == "Camino":
        posiciones = [QPointF((i - (n - 1) / 2) * ESPACIO_NODOS, 0) for i in range(n)]
        return posiciones, list(zip(range(n - 1), range(1, n)))
    if familia == "Ciclo":
        return posiciones_circulo(n), [(i, (i + 1) % n) for i in range(n)]
    if familia == "Completo":
        return posiciones_circulo(n), list(combinations(range(n), 2))
    if familia == "Bipartito completo":
        return posiciones_columnas(n, m), list(product(range(n), range(n, n + m)))
    if familia == FAMILIA_ALEATORIA:
        if not 0 <= probabilidad <= 1:
            raise ValueError("Probability must be between 0 and 1.")
        enlaces = [(a, b) for a, b in combinations(range(n), 2) if random() < probabilidad]
        return posiciones_aleatorias(n), enlaces
    raise ValueError("Unknown graph family.")


def arcos_de(arista):
    a, b = arista.origen.numero, arista.destino.numero
    if arista.sentido == "ninguno":
        return ((a, b, False),)
    if arista.sentido == "ambos":
        return ((a, b, True), (b, a, True)) if a != b else ((a, b, True),)
    if arista.invertida != (arista.sentido == "origen"):
        a, b = b, a
    return ((a, b, True),)


class Red:
    def __init__(self, escena):
        items = escena.items(Qt.SortOrder.AscendingOrder)
        self.nodos = {n.numero: n for n in sorted(
            (item for item in items if isinstance(item, Nodo)), key=lambda item: item.numero,
        )}
        self.aristas = [item for item in items if isinstance(item, Arista)]
        self.salidas = {n: [] for n in self.nodos}
        self.entradas = {n: [] for n in self.nodos}
        self.sin_direccion = {n: [] for n in self.nodos}
        self.columnas = []
        for indice, arista in enumerate(self.aristas, 1):
            arcos = arcos_de(arista)
            for orden, (a, b, dirigida) in enumerate(arcos):
                etiqueta = f"e_{{{indice}}}" if len(arcos) == 1 else f"e_{{{indice}{'a' if orden == 0 else 'b'}}}"
                self.columnas.append((etiqueta, a, b, dirigida))
                if dirigida:
                    self.salidas[a].append((b, arista))
                    self.entradas[b].append((a, arista))
                else:
                    # Un lazo no dirigido es incidente dos veces en el mismo vertice.
                    self.sin_direccion[a].append((b, arista))
                    self.sin_direccion[b].append((a, arista))

    def adyacencia(self, n):
        return self.salidas[n] + self.sin_direccion[n]

    def incidencia(self, n):
        return self.adyacencia(n) + self.entradas[n]

    def matrices(self, indice):
        orden = list(self.nodos)
        filas = {n: i for i, n in enumerate(orden)}
        if indice == 0:
            datos = [[0] * len(orden) for _ in orden]
            for n in orden:
                for destino, _ in self.adyacencia(n):
                    datos[filas[n]][filas[destino]] += 1
            return orden, orden, datos
        datos = [[0] * len(self.columnas) for _ in orden]
        for j, (_, a, b, dirigida) in enumerate(self.columnas):
            datos[filas[a]][j] += -1 if dirigida else 1
            datos[filas[b]][j] += 1
        return orden, [e for e, *_ in self.columnas], datos

    def dijkstra(self, origen, destino):
        if any(arista.peso < 0 for arista in self.aristas):
            raise ValueError("Dijkstra's algorithm requires nonnegative weights.")
        distancias = {n: inf for n in self.nodos}
        distancias[origen] = 0
        anteriores = {}
        cola = [(0, origen)]
        pasos = []
        while cola:
            distancia, n = heappop(cola)
            if distancia != distancias[n]:
                continue
            mejoras = []
            if n == destino:
                pasos.append((n, distancia, mejoras))
                break
            for vecino, arista in self.adyacencia(n):
                propuesta = distancia + arista.peso
                if propuesta < distancias[vecino]:
                    distancias[vecino] = propuesta
                    anteriores[vecino] = (n, arista)
                    mejoras.append((vecino, propuesta, arista))
                    heappush(cola, (propuesta, vecino))
            pasos.append((n, distancia, mejoras))

        ruta = [destino] if distancias[destino] < inf else []
        aristas = []
        if ruta:
            while ruta[-1] != origen:
                previo, arista = anteriores[ruta[-1]]
                ruta.append(previo)
                aristas.append(arista)
        return ruta[::-1], aristas[::-1], distancias[destino], pasos

    def posiciones_niveles(self, raiz, espacio):
        filas = []
        vistos = set()
        for primero in (raiz, *self.nodos):
            if primero in vistos:
                continue
            if filas:
                filas.append([])
            por_nivel = [[primero]]
            cola = deque([(primero, 0)])
            vistos.add(primero)
            while cola:
                actual, nivel = cola.popleft()
                vecinos = sorted({vecino for vecino, _ in self.incidencia(actual)} - vistos)
                if not vecinos:
                    continue
                if len(por_nivel) == nivel + 1:
                    por_nivel.append([])
                por_nivel[nivel + 1].extend(vecinos)
                vistos.update(vecinos)
                cola.extend((vecino, nivel + 1) for vecino in vecinos)
            filas.extend(por_nivel)
        return {
            n: QPointF((i - (len(fila) - 1) / 2) * espacio, (nivel - (len(filas) - 1) / 2) * espacio)
            for nivel, fila in enumerate(filas)
            for i, n in enumerate(fila)
        }


def texto_numero(valor):
    return format(valor, ".12g")
