from math import hypot

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QIcon, QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QColorDialog, QComboBox, QGraphicsPathItem, QPushButton, QSpinBox

from historial import registrar_edicion


ESTILOS = (
    ("Solid", Qt.PenStyle.SolidLine),
    ("Dotted", Qt.PenStyle.DotLine),
    ("Dashed", Qt.PenStyle.DashLine),
)


def punta_flecha(punta, direccion, grosor, limite, forma="triangulo", escala=1.0):
    longitud = hypot(direccion.x(), direccion.y())
    if longitud < 1e-6 or limite < 2:
        return None
    eje = direccion * (1 / longitud)
    largo = min((7 + 1.8 * grosor) * escala, limite)
    base = punta - eje * largo
    lateral = QPointF(-eje.y(), eje.x()) * (0.43 * largo)
    if forma == "abierta":
        return QPolygonF([base + lateral, punta, base - lateral])
    if forma == "rombo":
        medio = (punta + base) / 2
        return QPolygonF([punta, medio + lateral, base, medio - lateral])
    return QPolygonF([punta, base + lateral, base - lateral])


def mostrar_color(boton, color):
    muestra = QPixmap(16, 16)
    muestra.fill(color)
    boton.setIcon(QIcon(muestra))
    boton.setText(color.name().upper())


class Trazo(QGraphicsPathItem):
    forma_punta = "triangulo"

    def __init__(self):
        self.puntas = ()
        super().__init__()

    def mostrar_controles(self):
        return self.isSelected() and not any(getattr(v, "transformador", None) for v in self.scene().views())

    def calcular_puntas(self):
        return ()

    def actualizar_puntas(self):
        puntas = tuple(punta for punta in self.calcular_puntas() if punta is not None)
        if puntas or self.puntas:
            self.prepareGeometryChange()
            self.puntas = puntas
            self.update()

    def setPath(self, camino):
        super().setPath(camino)
        self.actualizar_puntas()

    def setPen(self, lapiz):
        super().setPen(lapiz)
        self.actualizar_puntas()

    def boundingRect(self):
        margen = max(8.0, (self.pen().widthF() + 6.0) / 2)
        rectangulo = self.path().controlPointRect().adjusted(-margen, -margen, margen, margen)
        for punta in self.puntas:
            zona = punta.boundingRect().adjusted(-margen, -margen, margen, margen)
            rectangulo = rectangulo.united(zona)
        return rectangulo

    def ancho_seleccion(self):
        return max(12.0, self.pen().widthF() + 6.0)

    def shape(self):
        trazo = QPainterPathStroker()
        trazo.setWidth(self.ancho_seleccion())
        forma = trazo.createStroke(self.path())
        for punta in self.puntas:
            contorno = QPainterPath()
            contorno.addPolygon(punta)
            if self.forma_punta == "abierta":
                contorno = trazo.createStroke(contorno)
            else:
                contorno.closeSubpath()
            forma = forma.united(contorno)
        return forma

    def paint(self, pintor, opcion, widget=None):
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        lapiz = self.pen()
        if self.isSelected():
            resalte = QPen(lapiz)
            resalte.setColor(QColor("#93c5fd"))
            resalte.setWidthF(lapiz.widthF() + 4)
            pintor.setPen(resalte)
            pintor.drawPath(self.path())
        pintor.setPen(lapiz)
        pintor.drawPath(self.path())
        if self.forma_punta == "abierta":
            lapiz.setStyle(Qt.PenStyle.SolidLine)
            lapiz.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pintor.setPen(lapiz)
            for punta in self.puntas:
                pintor.drawPolyline(punta)
        else:
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(lapiz.color())
            for punta in self.puntas:
                pintor.drawPolygon(punta)


class CamposTrazo:
    def __init__(self, formulario):
        self.trazo = None
        self.estilo = QComboBox()
        for texto, estilo in ESTILOS:
            self.estilo.addItem(texto, estilo)

        self.grosor = QSpinBox()
        self.grosor.setRange(1, 16)
        self.color = QPushButton()

        formulario.addRow("Style", self.estilo)
        formulario.addRow("Width", self.grosor)
        formulario.addRow("Color", self.color)
        self.estilo.activated.connect(self.editar_estilo)
        self.grosor.valueChanged.connect(self.editar_grosor)
        self.color.clicked.connect(self.elegir_color)

    def mostrar(self, trazo):
        self.trazo = trazo
        if trazo is None:
            return
        lapiz = trazo.pen()
        self.estilo.setCurrentIndex(self.estilo.findData(lapiz.style()))
        with QSignalBlocker(self.grosor):
            self.grosor.setValue(lapiz.width())
        mostrar_color(self.color, lapiz.color())

    def editar_estilo(self, indice):
        if self.trazo is not None:
            lapiz = self.trazo.pen()
            lapiz.setStyle(self.estilo.itemData(indice))
            self.trazo.setPen(lapiz)
            registrar_edicion(self.trazo, "Change stroke style")

    def editar_grosor(self, valor):
        if self.trazo is not None:
            lapiz = self.trazo.pen()
            lapiz.setWidth(valor)
            self.trazo.setPen(lapiz)
            registrar_edicion(self.trazo, "Change stroke width")

    def elegir_color(self):
        trazo = self.trazo
        if trazo is None:
            return
        lapiz = trazo.pen()
        color = QColorDialog.getColor(lapiz.color(), self.color, "Stroke color")
        if color.isValid():
            lapiz.setColor(color)
            trazo.setPen(lapiz)
            mostrar_color(self.color, color)
            registrar_edicion(trazo, "Change stroke color")
