"""Temporary annotations painted by the view, outside the editable scene."""
from math import hypot

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen
from shiboken6 import isValid


ROJO = QColor("#dc1935")


def paralela(camino, distancia):
    resultado = QPainterPath()
    for curva in camino.toSubpathPolygons():
        for i, punto in enumerate(curva):
            delta = curva[min(i + 1, len(curva) - 1)] - curva[max(0, i - 1)]
            largo = hypot(delta.x(), delta.y())
            if largo:
                punto += QPointF(-delta.y(), delta.x()) * (distancia / largo)
            if i:
                resultado.lineTo(punto)
            else:
                resultado.moveTo(punto)
    return resultado


def pintar_recorrido(pintor, vista, nodos, aristas, colores):
    escala = pintor.worldTransform().m11()
    if isinstance(nodos, dict):
        nodos = {n: texto for n, texto in nodos.items() if isValid(n) and n.scene() is vista.scene()}
    else:
        nodos = [n for n in nodos if isValid(n) and n.scene() is vista.scene()]
    aristas = [a for a in aristas if isValid(a) and a.scene() is vista.scene()]
    pintor.save()
    pintor.setBrush(Qt.BrushStyle.NoBrush)
    lapiz = QPen(ROJO, 2.8 / escala)
    lapiz.setCapStyle(Qt.PenCapStyle.RoundCap)
    lapiz.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.setPen(lapiz)
    mascara = QPainterPath()
    mascara.addRect(vista.mapToScene(vista.viewport().rect()).boundingRect())
    for nodo in set(nodos) | {n for a in aristas for n in (a.origen, a.destino)}:
        mascara.addPath(nodo.mapToScene(nodo.path()))
    pintor.setClipPath(mascara, Qt.ClipOperation.IntersectClip)
    for arista in dict.fromkeys(aristas):
        distancia = 4.5 / escala + arista.pen().widthF() / 2
        pintor.drawPath(paralela(arista.mapToScene(arista.path()), distancia))
    pintor.restore()

    pintor.save()
    fuente = pintor.font()
    fuente.setPixelSize(12)
    fuente.setBold(True)
    pintor.setFont(fuente)
    for nodo, texto, rect in marcadores(vista.scene(), nodos, pintor.fontMetrics(), escala):
        alto, ancho = rect.height(), rect.width()
        if nodo in colores:
            color = color_clase(colores[nodo])
            pintor.setPen(QPen(color, 4 / escala))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawPath(nodo.mapToScene(nodo.path()))
        pintor.setBrush(ROJO)
        pintor.setPen(QPen(QColor("white"), 1.8 / escala))
        pintor.drawRoundedRect(rect, alto / 2, alto / 2)
        pintor.save()
        pintor.translate(rect.center())
        pintor.scale(1 / escala, 1 / escala)
        pintor.drawText(QRectF(-ancho * escala / 2, -10.5, ancho * escala, 21),
                        Qt.AlignmentFlag.AlignCenter, texto)
        pintor.restore()
    pintor.restore()


def color_clase(indice):
    return QColor.fromHsv((indice * 137 + 208) % 360, 200, 190)


def marcadores(escena, nodos, metricas, escala=1):
    ocupados = []
    # Group repeated visits (Euler tours) without covering previous numbers.
    visitas = {}
    for i, nodo in enumerate(nodos, 1):
        visitas.setdefault(nodo, []).append(str(nodos[nodo] if isinstance(nodos, dict) else i))
    for nodo, numeros in visitas.items():
        texto = ", ".join(numeros)
        ancho = max(21, metricas.horizontalAdvance(texto) + 9) / escala
        alto = 21 / escala
        centro = nodo.scenePos()
        margen = nodo.tamano / 2 + 2 / escala
        opciones = []
        for x, y in ((1,-1), (-1,-1), (1,1), (-1,1), (0,-1), (0,1), (1,0), (-1,0)):
            factor = 0.72 if x and y and nodo.forma != "cuadrado" else 1
            rect = QRectF(0, 0, ancho, alto)
            rect.moveCenter(centro + QPointF(x * (margen * factor + ancho / 2),
                                            y * (margen * factor + alto / 2)))
            objetos = escena.items(rect)
            costo = len(objetos) + 10 * sum(r.intersects(rect) for r in ocupados)
            opciones.append((costo, rect))
            if not costo:
                break
        rect = min(opciones, key=lambda par: par[0])[1]
        ocupados.append(rect)
        yield nodo, texto, rect
