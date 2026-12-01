from math import ceil, floor

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QGraphicsView


PASO_CUADRICULA = 20


def ajustar_a_cuadricula(posicion):
    paso = PASO_CUADRICULA
    return QPointF(round(posicion.x() / paso) * paso, round(posicion.y() / paso) * paso)


class VistaGrafo(QGraphicsView):
    def drawBackground(self, pintor, zona):
        super().drawBackground(pintor, zona)

        paso = PASO_CUADRICULA
        izquierda, derecha = zona.left(), zona.right()
        arriba, abajo = zona.top(), zona.bottom()
        color = self.palette().text().color()
        color.setAlpha(32)

        pintor.save()
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pintor.setPen(QPen(color, 0))
        for x in range(ceil(izquierda / paso) * paso, floor(derecha) + 1, paso):
            pintor.drawLine(QPointF(x, arriba), QPointF(x, abajo))
        for y in range(ceil(arriba / paso) * paso, floor(abajo) + 1, paso):
            pintor.drawLine(QPointF(izquierda, y), QPointF(derecha, y))
        pintor.restore()
