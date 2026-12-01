from PySide6.QtCore import QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QFormLayout,
    QGraphicsItem,
    QGraphicsPathItem,
    QPushButton,
    QSpinBox,
    QWidget,
)

from cuadricula import ajustar_a_cuadricula
from etiquetas import CamposEtiqueta, EtiquetaGrafo


class Nodo(QGraphicsPathItem):
    def __init__(self, numero):
        super().__init__()
        self.numero = numero
        self.aristas = []
        self.forma = "circulo"
        self.tamano = 40

        self.setBrush(QBrush(QColor("#dbeafe")))
        self.setPen(QPen(QColor("#1d4ed8"), 2))
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        self.etiqueta = EtiquetaGrafo(self, "#172554")
        self.cambiar_etiqueta(str(numero))
        self.actualizar_forma()

    def cambiar_etiqueta(self, texto, formato=None):
        self.etiqueta.cambiar(texto, formato)
        centro = self.etiqueta.boundingRect().center()
        self.etiqueta.setPos(-centro.x(), -centro.y())

    def actualizar_forma(self):
        mitad = self.tamano / 2
        marco = QRectF(-mitad, -mitad, self.tamano, self.tamano)
        contorno = QPainterPath()

        if self.forma == "cuadrado":
            contorno.addRect(marco)
        elif self.forma == "rombo":
            contorno.moveTo(0, -mitad)
            contorno.lineTo(mitad, 0)
            contorno.lineTo(0, mitad)
            contorno.lineTo(-mitad, 0)
            contorno.closeSubpath()
        else:
            contorno.addEllipse(marco)

        self.setPath(contorno)
        self.actualizar_aristas()

    def actualizar_aristas(self):
        for arista in self.aristas:
            arista.actualizar()

    def itemChange(self, cambio, valor):
        if cambio == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene() is not None:
            return ajustar_a_cuadricula(valor)
        if cambio == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.actualizar_aristas()
        return super().itemChange(cambio, valor)


class PanelNodos(QWidget):
    def __init__(self):
        super().__init__()
        self.nodo = None
        formulario = QFormLayout(self)

        self.campos_etiqueta = CamposEtiqueta(formulario)
        self.forma = QComboBox()
        self.forma.addItem("Circular", "circulo")
        self.forma.addItem("Cuadrado", "cuadrado")
        self.forma.addItem("Rombo", "rombo")

        self.tamano = QSpinBox()
        self.tamano.setRange(24, 200)
        self.grosor = QSpinBox()
        self.grosor.setRange(1, 12)

        self.relleno = QPushButton()
        self.borde = QPushButton()

        formulario.addRow("Forma", self.forma)
        formulario.addRow("Tama\u00f1o", self.tamano)
        formulario.addRow("Relleno", self.relleno)
        formulario.addRow("Borde", self.borde)
        formulario.addRow("Grosor del borde", self.grosor)

        self.forma.activated.connect(self.editar_forma)
        self.tamano.valueChanged.connect(self.editar_tamano)
        self.grosor.valueChanged.connect(self.editar_grosor)
        self.relleno.clicked.connect(lambda: self.elegir_color("relleno"))
        self.borde.clicked.connect(lambda: self.elegir_color("borde"))

    def mostrar(self, nodo):
        self.nodo = nodo
        self.campos_etiqueta.mostrar(nodo)
        if nodo is None:
            return

        self.forma.setCurrentIndex(self.forma.findData(nodo.forma))
        with QSignalBlocker(self.tamano), QSignalBlocker(self.grosor):
            self.tamano.setValue(nodo.tamano)
            self.grosor.setValue(nodo.pen().width())
        self.mostrar_colores()

    def editar_forma(self, indice):
        if self.nodo is not None:
            self.nodo.forma = self.forma.itemData(indice)
            self.nodo.actualizar_forma()

    def editar_tamano(self, valor):
        if self.nodo is not None:
            self.nodo.tamano = valor
            self.nodo.actualizar_forma()

    def editar_grosor(self, valor):
        if self.nodo is not None:
            lapiz = self.nodo.pen()
            lapiz.setWidth(valor)
            self.nodo.setPen(lapiz)
            self.nodo.actualizar_aristas()

    def elegir_color(self, propiedad):
        nodo = self.nodo
        if nodo is None:
            return

        lapiz = nodo.pen()
        actual = nodo.brush().color() if propiedad == "relleno" else lapiz.color()
        color = QColorDialog.getColor(actual, self, f"Color de {propiedad}")
        if not color.isValid():
            return

        if propiedad == "relleno":
            nodo.setBrush(QBrush(color))
        else:
            lapiz.setColor(color)
            nodo.setPen(lapiz)

        self.mostrar_colores()

    def mostrar_colores(self):
        colores = (
            (self.relleno, self.nodo.brush().color()),
            (self.borde, self.nodo.pen().color()),
        )
        for boton, color in colores:
            muestra = QPixmap(16, 16)
            muestra.fill(color)
            boton.setIcon(QIcon(muestra))
            boton.setText(color.name().upper())
