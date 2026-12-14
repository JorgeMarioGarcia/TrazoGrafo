from math import ceil, floor

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsView
from shiboken6 import isValid
from recorrido import pintar_recorrido


PASO_CUADRICULA = 20


def ajustar_a_cuadricula(posicion):
    paso = PASO_CUADRICULA
    return QPointF(round(posicion.x() / paso) * paso, round(posicion.y() / paso) * paso)


class VistaGrafo(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.setBackgroundBrush(QColor("#ffffff"))
        self.setRubberBandSelectionMode(Qt.ItemSelectionMode.ContainsItemShape)
        self.habilitar_recuadro(True)
        self.inicio_paneo = None
        self.transformador = None
        self.resaltados = ()
        self.recorrido = None
        self.resultado = None
        self.reproductor = None
        self.setTransformationAnchor(self.ViewportAnchor.AnchorViewCenter)

    def habilitar_recuadro(self, activo):
        modo = self.DragMode.RubberBandDrag if activo else self.DragMode.NoDrag
        self.setDragMode(modo)

    def zoom(self, factor, bajo_cursor=False):
        escala = self.transform().m11()
        objetivo = max(min(escala, 0.01), min(8, escala * factor))
        ancla = self.transformationAnchor()
        if bajo_cursor:
            self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.scale(objetivo / escala, objetivo / escala)
        self.setTransformationAnchor(ancla)

    def encuadrar(self):
        escena = self.scene()
        if escena is None or not escena.items():
            self.resetTransform()
            self.centerOn(0, 0)
            return
        marco = escena.itemsBoundingRect().adjusted(-24, -24, 24, 24)
        escena.setSceneRect(escena.sceneRect().united(marco))
        self.fitInView(marco, Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 8:
            self.zoom(1)

    def tamano_real(self):
        self.resetTransform()

    def wheelEvent(self, evento):
        if evento.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = evento.angleDelta().y() or evento.pixelDelta().y()
            self.zoom(1.2 ** (delta / 120), bajo_cursor=True)
            evento.accept()
        else:
            super().wheelEvent(evento)

    def mousePressEvent(self, evento):
        if self.transformador and self.transformador.pulsar(evento):
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.inicio_paneo = evento.position().toPoint()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            evento.accept()
        else:
            super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento):
        if self.transformador and self.transformador.arrastre:
            self.transformador.mover(evento)
            evento.accept()
            return
        if self.inicio_paneo is not None:
            posicion = evento.position().toPoint()
            delta = posicion - self.inicio_paneo
            self.inicio_paneo = posicion
            for barra, paso in ((self.horizontalScrollBar(), delta.x()), (self.verticalScrollBar(), delta.y())):
                barra.setValue(barra.value() - paso)
            evento.accept()
        else:
            super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento):
        if self.transformador and self.transformador.arrastre and evento.button() == Qt.MouseButton.LeftButton:
            self.transformador.terminar()
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.MiddleButton and self.inicio_paneo is not None:
            self.inicio_paneo = None
            self.viewport().unsetCursor()
            evento.accept()
        else:
            super().mouseReleaseEvent(evento)

    def resaltar(self, items):
        self.resultado = None
        if self.reproductor is not None:
            self.reproductor.close()
        self.recorrido = None
        self.resaltados = tuple(dict.fromkeys(items))
        self.viewport().update()

    def mostrar_recorrido(self, nodos, aristas, colores):
        self.resaltados = ()
        self.recorrido = (nodos, aristas, colores)
        self.viewport().update()

    def limpiar_resaltado(self):
        self.resaltar(())

    def drawForeground(self, pintor, zona):
        super().drawForeground(pintor, zona)
        if self.transformador:
            self.transformador.pintar(pintor)
        guias = getattr(self.scene(), "guias", None)
        if guias and guias.trazos:
            guias.pintar(pintor)
        if self.recorrido is not None:
            pintar_recorrido(pintor, self, *self.recorrido)
            return
        pintor.save()
        lapiz = QPen(QColor("#f97316"), 4)
        lapiz.setCosmetic(True)
        pintor.setPen(lapiz)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        for item in self.resaltados:
            if isValid(item) and item.scene() is self.scene():
                pintor.drawPath(item.mapToScene(item.path()))
        pintor.restore()

    def drawBackground(self, pintor, zona):
        super().drawBackground(pintor, zona)

        paso = PASO_CUADRICULA
        while paso * self.transform().m11() < 8:
            paso *= 2
        izquierda, derecha = zona.left(), zona.right()
        arriba, abajo = zona.top(), zona.bottom()
        color = QColor("#111827")
        color.setAlpha(32)

        pintor.save()
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pintor.setPen(QPen(color, 0))
        for x in range(ceil(izquierda / paso) * paso, floor(derecha) + 1, paso):
            pintor.drawLine(QPointF(x, arriba), QPointF(x, abajo))
        for y in range(ceil(arriba / paso) * paso, floor(abajo) + 1, paso):
            pintor.drawLine(QPointF(izquierda, y), QPointF(derecha, y))
        pintor.restore()
