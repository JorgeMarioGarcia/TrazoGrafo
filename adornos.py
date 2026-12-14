from math import hypot

from PySide6.QtCore import QLineF, QPointF, QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QColorDialog, QFormLayout, QGraphicsItem, QPushButton, QSpinBox, QWidget

from etiquetas import CamposEtiqueta, EtiquetaGrafo
from historial import registrar_edicion
from trazos import CamposTrazo, Trazo, mostrar_color, punta_flecha


class TextoLibre(EtiquetaGrafo):
    def __init__(self, centro):
        super().__init__(None, "#1e293b")
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
        )
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setZValue(1)
        self.cambiar("Text", "texto")
        self.setPos(centro - self.transform().map(self.boundingRect().center()))

    @property
    def etiqueta(self):
        return self

    def cambiar_etiqueta(self, texto, formato=None):
        centro = self.mapToScene(self.boundingRect().center())
        self.cambiar(texto, formato)
        self.setPos(centro - self.transform().map(self.boundingRect().center()))

    def cambiar_fuente(self, puntos):
        centro = self.mapToScene(self.boundingRect().center())
        fuente = self.font()
        fuente.setPointSize(puntos)
        self.prepareGeometryChange()
        self.setFont(fuente)
        self.actualizar_vista()
        self.setPos(centro - self.transform().map(self.boundingRect().center()))

    def cambiar_color(self, color):
        self.setBrush(QBrush(color))
        self.actualizar_vista()

    def boundingRect(self):
        rectangulo = super().boundingRect()
        return rectangulo if rectangulo.isValid() else QRectF(0, 0, 12, 12)

    def shape(self):
        forma = QPainterPath()
        forma.addRect(self.boundingRect())
        return forma

    def paint(self, pintor, opcion, widget=None):
        super().paint(pintor, opcion, widget)
        if self.isSelected():
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(QColor("#64748b"), 1, Qt.PenStyle.DashLine))
            pintor.drawRect(self.boundingRect().adjusted(0.5, 0.5, -0.5, -0.5))


class LineaLibre(Trazo):
    def __init__(self, inicio, fin, flecha):
        self.flecha = flecha
        self.linea = QLineF(QPointF(), fin - inicio)
        self.extremo_arrastrado = None
        super().__init__()
        self.setPos(inicio)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
        )
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setPen(QPen(QColor("#475569"), 2))
        self.cambiar_flecha(flecha)
        self.actualizar_linea()

    def actualizar_linea(self):
        camino = QPainterPath(self.linea.p1())
        camino.lineTo(self.linea.p2())
        self.setPath(camino)

    def cambiar_flecha(self, activa):
        self.flecha = activa
        lapiz = self.pen()
        lapiz.setCapStyle(Qt.PenCapStyle.FlatCap if activa else Qt.PenCapStyle.RoundCap)
        self.setPen(lapiz)

    def calcular_puntas(self):
        if self.flecha:
            fin = self.linea.p2()
            return (punta_flecha(fin, fin - self.linea.p1(), self.pen().widthF(), 0.8 * self.linea.length()),)
        return ()

    def paint(self, pintor, opcion, widget=None):
        super().paint(pintor, opcion, widget)
        if self.mostrar_controles():
            pintor.setPen(QPen(QColor("#1d4ed8"), 1))
            pintor.setBrush(QColor("#dbeafe"))
            for punto in (self.linea.p1(), self.linea.p2()):
                pintor.drawEllipse(punto, 3.5, 3.5)

    def mousePressEvent(self, evento):
        if self.mostrar_controles() and evento.button() == Qt.MouseButton.LeftButton:
            for indice, punto in enumerate((self.linea.p1(), self.linea.p2())):
                delta = evento.pos() - punto
                if hypot(delta.x(), delta.y()) <= 7:
                    self.extremo_arrastrado = indice
                    evento.accept()
                    return
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento):
        if self.extremo_arrastrado is None:
            super().mouseMoveEvent(evento)
            return

        punto = self.mapFromScene(evento.scenePos())
        otro = self.linea.p2() if self.extremo_arrastrado == 0 else self.linea.p1()
        if QLineF(punto, otro).length() >= 2:
            if self.extremo_arrastrado == 0:
                self.linea.setP1(punto)
            else:
                self.linea.setP2(punto)
            self.actualizar_linea()
        evento.accept()

    def mouseReleaseEvent(self, evento):
        self.extremo_arrastrado = None
        super().mouseReleaseEvent(evento)


class PanelTexto(QWidget):
    def __init__(self):
        super().__init__()
        self.texto = None
        formulario = QFormLayout(self)
        self.campos_etiqueta = CamposEtiqueta(formulario)
        self.tamano = QSpinBox()
        self.tamano.setRange(6, 72)
        self.color = QPushButton()
        formulario.addRow("Size (pt)", self.tamano)
        formulario.addRow("Color", self.color)
        self.tamano.valueChanged.connect(self.editar_tamano)
        self.color.clicked.connect(self.elegir_color)

    def mostrar(self, texto):
        self.texto = texto
        self.campos_etiqueta.mostrar(texto)
        if texto is not None:
            with QSignalBlocker(self.tamano):
                self.tamano.setValue(texto.font().pointSize())
            mostrar_color(self.color, texto.brush().color())

    def editar_tamano(self, puntos):
        if self.texto is not None:
            self.texto.cambiar_fuente(puntos)
            registrar_edicion(self.texto, "Resize text")

    def elegir_color(self):
        if self.texto is None:
            return
        color = QColorDialog.getColor(self.texto.brush().color(), self, "Text color")
        if color.isValid():
            self.texto.cambiar_color(color)
            mostrar_color(self.color, color)
            registrar_edicion(self.texto, "Change text color")


class PanelLinea(QWidget):
    def __init__(self):
        super().__init__()
        self.linea = None
        formulario = QFormLayout(self)
        self.flecha = QCheckBox("Arrowhead at end")
        formulario.addRow("Arrow", self.flecha)
        self.campos_trazo = CamposTrazo(formulario)
        self.flecha.toggled.connect(self.editar_flecha)

    def mostrar(self, linea):
        self.linea = linea
        self.campos_trazo.mostrar(linea)
        if linea is not None:
            with QSignalBlocker(self.flecha):
                self.flecha.setChecked(linea.flecha)

    def editar_flecha(self, activa):
        if self.linea is not None:
            self.linea.cambiar_flecha(activa)
            registrar_edicion(self.linea, "Change arrowhead")
