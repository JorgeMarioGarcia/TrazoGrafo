"""Ajuste durante el arrastre y referencias temporales en la vista."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPen


def proyeccion(rect, vertical):
    # Intervalo sobre el eje de movimiento y sobre el eje perpendicular.
    if vertical:
        return rect.top(), rect.bottom(), rect.left(), rect.right()
    return rect.left(), rect.right(), rect.top(), rect.bottom()


def vecinos(movil, referencias):
    a, b, c, d = movil
    antes, despues = [], []
    for r in referencias:
        if r is movil or r[2] > d or r[3] < c:
            continue
        if r[1] <= a:
            antes.append(r)
        elif r[0] >= b:
            despues.append(r)
    return max(antes, key=lambda r: r[1], default=None), min(despues, key=lambda r: r[0], default=None)


def espaciados(movil, referencias):
    """Centrar entre dos vecinos o repetir el último espacio de una fila."""
    a, b = movil[:2]
    izq, der = vecinos(movil, referencias)
    if izq and der:
        yield ((der[0] - b) - (a - izq[1])) / 2, (izq, movil, der)
    if izq:
        previo, _ = vecinos(izq, referencias)
        if previo:
            yield (izq[0] - previo[1]) - (a - izq[1]), (previo, izq, movil)
    if der:
        _, siguiente = vecinos(der, referencias)
        if siguiente:
            yield (der[0] - b) - (siguiente[0] - der[1]), (movil, der, siguiente)


def alineaciones(movil, referencias):
    a, b, c, d = movil
    for i, j, k, l in referencias:
        distancia = max(0, k - d, c - l)
        for cambio, valor in (((i+j-a-b)/2, (i+j)/2), (i-a, i), (j-b, j), (i-b, i), (j-a, j)):
            yield cambio, distancia, valor, k, l


class Guias:
    def __init__(self, marco, referencias):
        self.marco = marco
        self.ejes = [[proyeccion(r, v) for r in referencias] for v in (False, True)]
        self.trazos = []

    def ajustar(self, libre, base, escala):
        propuesto = self.marco.translated(libre)
        resultado = QPointF(base)
        for vertical, referencias in enumerate(self.ejes):
            movil = proyeccion(propuesto, vertical)
            opciones = [(abs(delta), distancia, delta)
                        for delta, distancia, *_ in alineaciones(movil, referencias)
                        if abs(delta) * escala <= 6]
            opciones.extend((abs(delta), -1, delta) for delta, _ in espaciados(movil, referencias)
                             if abs(delta) * escala <= 6)
            if opciones:
                delta = min(opciones)[2]
                if vertical:
                    resultado.setY(libre.y() + delta)
                else:
                    resultado.setX(libre.x() + delta)
        self.trazos.clear()
        for vertical, referencias in enumerate(self.ejes):
            movil = proyeccion(self.marco.translated(resultado), vertical)
            self.indicar(vertical, movil, referencias)
        return resultado

    def indicar(self, vertical, movil, referencias):
        coincidencias = [r for r in alineaciones(movil, referencias) if abs(r[0]) < 1e-7]
        guia = min(coincidencias, key=lambda r: r[1], default=None)
        if guia:
            valor = guia[2]
            inicio, fin = movil[2:]
            for _, _, coordenada, bajo, alto in coincidencias:
                if abs(valor - coordenada) < 1e-7:
                    inicio, fin = min(inicio, bajo), max(fin, alto)
            self.trazos.insert(0, (not vertical, inicio, fin, valor, 'guia'))
        for delta, trio in espaciados(movil, referencias):
            if abs(delta) < 1e-7:
                self.medir(vertical, trio, 'igual')
                return
        antes, despues = vecinos(movil, referencias)
        self.medir(vertical, [r for r in (antes, movil, despues) if r], 'distancia')

    def medir(self, vertical, objetos, tipo):
        for uno, otro in zip(objetos, objetos[1:]):
            nivel = (max(uno[2], otro[2]) + min(uno[3], otro[3])) / 2
            if otro[0] > uno[1]:
                self.trazos.append((vertical, uno[1], otro[0], nivel, tipo))

    def pintar(self, pintor):
        pintor.save()
        mapa = pintor.worldTransform()
        pintor.resetTransform()
        fuente = pintor.font()
        fuente.setPixelSize(12)
        fuente.setBold(True)
        pintor.setFont(fuente)
        metricas = QFontMetricsF(fuente)
        colores = {'guia': '#c026d3', 'igual': '#047857', 'distancia': '#0369a1'}
        for vertical, inicio, fin, nivel, tipo in self.trazos:
            color = QColor(colores[tipo])
            lapiz = QPen(color, 1.4)
            a, b = (mapa.map(QPointF(nivel, t) if vertical else QPointF(t, nivel)) for t in (inicio, fin))
            if tipo == 'guia':
                lapiz.setStyle(Qt.PenStyle.DashLine)
                pintor.setPen(lapiz)
                margen = QPointF(0, 10) if vertical else QPointF(10, 0)
                pintor.drawLine(a - margen, b + margen)
                continue
            pintor.setPen(lapiz)
            pintor.drawLine(a, b)
            marca = QPointF(4, 0) if vertical else QPointF(0, 4)
            for punto in (a, b):
                pintor.drawLine(punto - marca, punto + marca)
            texto = f'{fin - inicio:.2f}'.rstrip('0').rstrip('.')
            caja = QRectF(0, 0, metricas.horizontalAdvance(texto) + 10, 20)
            offset = QPointF(caja.width()/2 + 6, 0) if vertical else QPointF(0, -16)
            caja.moveCenter((a + b) / 2 + offset)
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(color)
            pintor.drawRoundedRect(caja, 5, 5)
            pintor.setPen(QColor('white'))
            pintor.drawText(caja, Qt.AlignmentFlag.AlignCenter, texto)
        pintor.restore()
