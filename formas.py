from math import cos, radians, sin

from PySide6.QtCore import QLineF, QPointF, QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QDoubleSpinBox, QFormLayout, QGraphicsItem, QPushButton, QSpinBox, QWidget,
)

from historial import registrar_edicion
from trazos import CamposTrazo, Trazo, mostrar_color


COLOR_CONTORNO = "#166534"
LADO_MINIMO_RECTANGULO = 4.0


def simplificar_puntos(puntos, tolerancia=2.5):
    conservar = {0, len(puntos) - 1}
    segmentos = [(0, len(puntos) - 1)]
    while segmentos:
        inicio, fin = segmentos.pop()
        tramo = puntos[fin] - puntos[inicio]
        largo_cuadrado = QPointF.dotProduct(tramo, tramo)
        mayor = tolerancia**2
        indice_mayor = None
        for indice in range(inicio + 1, fin):
            delta = puntos[indice] - puntos[inicio]
            if largo_cuadrado:
                fraccion = QPointF.dotProduct(delta, tramo) / largo_cuadrado
                delta -= tramo * min(1.0, max(0.0, fraccion))
            distancia = QPointF.dotProduct(delta, delta)
            if distancia > mayor:
                mayor, indice_mayor = distancia, indice
        if indice_mayor is not None:
            conservar.add(indice_mayor)
            segmentos.extend(((inicio, indice_mayor), (indice_mayor, fin)))
    return [puntos[indice] for indice in sorted(conservar)]


class FiguraEditable(Trazo):
    def __init__(self, cerrada):
        super().__init__()
        self.cerrada = cerrada
        self.rellena = False
        self.color_relleno = QColor("#86efac")
        self.punto_arrastrado = None
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
        )
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setZValue(-2)
        lapiz = QPen(QColor(COLOR_CONTORNO), 2)
        lapiz.setCapStyle(Qt.PenCapStyle.RoundCap)
        lapiz.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.setPen(lapiz)

    @property
    def permite_relleno(self):
        return self.cerrada

    @property
    def tiene_relleno(self):
        return self.permite_relleno and self.rellena

    def actualizar_relleno(self):
        pincel = QBrush(self.color_relleno) if self.tiene_relleno else QBrush()
        self.setBrush(pincel)

    def shape(self):
        contorno = super().shape()
        return contorno.united(self.path()) if self.tiene_relleno else contorno

    def paint(self, pintor, opcion, widget=None):
        if self.tiene_relleno:
            pintor.fillPath(self.path(), self.brush())
        super().paint(pintor, opcion, widget)
        if self.mostrar_controles():
            pintor.setPen(QPen(QColor("#c2410c"), 1))
            pintor.setBrush(QColor("#fdba74"))
            for punto in self.puntos_edicion():
                pintor.drawRect(QRectF(punto.x() - 3.5, punto.y() - 3.5, 7, 7))

    def mousePressEvent(self, evento):
        if self.mostrar_controles() and evento.button() == Qt.MouseButton.LeftButton:
            distancia, indice = min(
                (QLineF(evento.pos(), punto).length(), indice)
                for indice, punto in enumerate(self.puntos_edicion())
            )
            if distancia <= 6:
                self.punto_arrastrado = indice
                evento.accept()
                return
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento):
        indice = self.punto_arrastrado
        if indice is None:
            super().mouseMoveEvent(evento)
            return

        self.mover_punto(indice, self.mapFromScene(evento.scenePos()))
        evento.accept()

    def mouseReleaseEvent(self, evento):
        if self.punto_arrastrado is None:
            super().mouseReleaseEvent(evento)
        else:
            self.punto_arrastrado = None
            evento.accept()
        cambio = getattr(self.scene(), "trazado_cambiado", None)
        if cambio is not None:
            cambio.emit()


class FormaLibre(FiguraEditable):
    def __init__(self, puntos, cerrada=False):
        super().__init__(cerrada)
        self.puntos = [QPointF(punto) for punto in puntos]
        self.actualizar_forma()

    def actualizar_forma(self):
        puntos = self.puntos
        camino = QPainterPath(puntos[0])
        if len(puntos) == 2:
            camino.lineTo(puntos[1])
        else:
            # Interpola los puntos con segmentos Bezier de tangente compartida.
            extendidos = [puntos[-1], *puntos, puntos[0], puntos[1]] if self.cerrada else [
                puntos[0], *puntos, puntos[-1],
            ]
            for previo, origen, destino, siguiente in zip(
                extendidos, extendidos[1:], extendidos[2:], extendidos[3:],
            ):
                camino.cubicTo(
                    origen + (destino - previo) / 6,
                    destino - (siguiente - origen) / 6,
                    destino,
                )
            if self.cerrada:
                camino.closeSubpath()
        self.setPath(camino)
        self.actualizar_relleno()

    def puntos_edicion(self):
        return self.puntos

    def mover_punto(self, indice, punto):
        cantidad = len(self.puntos)
        vecinos = ((indice - 1) % cantidad, (indice + 1) % cantidad) if self.cerrada else (
            i for i in (indice - 1, indice + 1) if 0 <= i < cantidad
        )
        if all(QLineF(punto, self.puntos[i]).length() >= 2 for i in vecinos):
            self.puntos[indice] = punto
            self.actualizar_forma()


def camino_poligonal(puntos, cerrada=False):
    camino = QPainterPath(puntos[0])
    for punto in puntos[1:]:
        camino.lineTo(punto)
    if cerrada:
        camino.closeSubpath()
    return camino


class Poligono(FormaLibre):
    @property
    def permite_relleno(self):
        return len(self.puntos) >= 3

    @property
    def minimo_vertices(self):
        return 3 if self.cerrada else 2

    def actualizar_forma(self):
        self.setPath(camino_poligonal(self.puntos, self.cerrada))
        self.actualizar_relleno()

    def insertar_vertice(self, indice):
        ultimo = len(self.puntos) - 1
        origen = min(indice, ultimo - 1) if not self.cerrada else indice
        destino = (origen + 1) % len(self.puntos)
        self.puntos.insert(origen + 1, (self.puntos[origen] + self.puntos[destino]) / 2)
        self.actualizar_forma()
        return origen + 1

    def quitar_vertice(self, indice):
        if len(self.puntos) > self.minimo_vertices:
            del self.puntos[indice]
            self.actualizar_forma()


class Elipse(FiguraEditable):
    def __init__(self, radio_x, radio_y, circular=False):
        super().__init__(True)
        self.circular = circular
        self.cambiar_radios(radio_x, radio_y)

    def actualizar_forma(self):
        camino = QPainterPath()
        camino.addEllipse(QRectF(-self.radio_x, -self.radio_y, 2 * self.radio_x, 2 * self.radio_y))
        self.setPath(camino)
        self.actualizar_relleno()

    def cambiar_radios(self, radio_x, radio_y):
        self.radio_x = max(2.0, radio_x)
        self.radio_y = self.radio_x if self.circular else max(2.0, radio_y)
        self.actualizar_forma()

    def puntos_edicion(self):
        return (
            QPointF(self.radio_x, 0), QPointF(-self.radio_x, 0),
            QPointF(0, self.radio_y), QPointF(0, -self.radio_y),
        )

    def mover_punto(self, indice, punto):
        radio = abs(punto.x()) if indice < 2 else abs(punto.y())
        if self.circular:
            self.cambiar_radios(radio, radio)
        elif indice < 2:
            self.cambiar_radios(radio, self.radio_y)
        else:
            self.cambiar_radios(self.radio_x, radio)


class Rectangulo(FiguraEditable):
    def __init__(self, ancho, alto):
        super().__init__(True)
        self.cambiar_dimensiones(ancho, alto)

    def marco(self):
        return QRectF(-self.ancho / 2, -self.alto / 2, self.ancho, self.alto)

    def cambiar_dimensiones(self, ancho, alto):
        self.ancho = max(LADO_MINIMO_RECTANGULO, ancho)
        self.alto = max(LADO_MINIMO_RECTANGULO, alto)
        camino = QPainterPath()
        camino.addRect(self.marco())
        self.setPath(camino)
        self.actualizar_relleno()

    def puntos_edicion(self):
        marco = self.marco()
        return marco.topLeft(), marco.topRight(), marco.bottomRight(), marco.bottomLeft()

    def mover_punto(self, indice, punto):
        esquinas = self.puntos_edicion()
        esquina = esquinas[indice]
        opuesta = esquinas[(indice + 2) % len(esquinas)]
        signo_x = 1 if esquina.x() > 0 else -1
        signo_y = 1 if esquina.y() > 0 else -1
        ancho = max(LADO_MINIMO_RECTANGULO, signo_x * (punto.x() - opuesta.x()))
        alto = max(LADO_MINIMO_RECTANGULO, signo_y * (punto.y() - opuesta.y()))
        centro = opuesta + QPointF(signo_x * ancho / 2, signo_y * alto / 2)
        self.setPos(self.mapToScene(centro))
        self.cambiar_dimensiones(ancho, alto)


def barrido_arco(inicio, fin, horario=False):
    diferencia = (inicio - fin) % 360 if horario else (fin - inicio) % 360
    return (-1 if horario else 1) * max(0.1, diferencia)


def camino_arco(radio, inicio, barrido, sector=False):
    marco = QRectF(-radio, -radio, 2 * radio, 2 * radio)
    arco = QPainterPath()
    arco.arcMoveTo(marco, inicio)
    if sector and abs(barrido) < 360:
        camino = QPainterPath(QPointF())
        camino.lineTo(arco.currentPosition())
        arco = camino
    arco.arcTo(marco, inicio, barrido)
    if sector:
        arco.closeSubpath()
    return arco


class Arco(FiguraEditable):
    def __init__(self, radio, inicio, barrido, sector=False):
        super().__init__(sector)
        self.cambiar_geometria(radio, inicio, barrido)

    def cambiar_geometria(self, radio, inicio, barrido):
        self.radio = max(2, radio)
        self.inicio = inicio % 360
        self.barrido = max(-360, min(360, barrido or 0.1))
        self.actualizar_forma()

    def actualizar_forma(self):
        self.setPath(camino_arco(self.radio, self.inicio, self.barrido, self.cerrada))
        self.actualizar_relleno()

    def punto_angular(self, angulo):
        angulo = radians(angulo)
        return QPointF(self.radio * cos(angulo), -self.radio * sin(angulo))

    def puntos_edicion(self):
        if abs(self.barrido) == 360:
            return (self.punto_angular(self.inicio),)
        return (
            self.punto_angular(self.inicio),
            self.punto_angular(self.inicio + self.barrido),
        )

    def mover_punto(self, indice, punto):
        radial = QLineF(QPointF(), punto)
        if radial.length() < 2:
            return
        inicio, fin = self.inicio, self.inicio + self.barrido
        if indice == 0:
            angulo = radial.angle()
            barrido = self.barrido if abs(self.barrido) == 360 else barrido_arco(angulo, fin, self.barrido < 0)
            self.cambiar_geometria(radial.length(), angulo, barrido)
        else:
            self.cambiar_geometria(self.radio, inicio, barrido_arco(inicio, radial.angle(), self.barrido < 0))


class PanelForma(QWidget):
    def __init__(self):
        super().__init__()
        self.forma = None
        formulario = self.formulario = QFormLayout(self)
        self.campos_trazo = CamposTrazo(formulario)
        self.radio_x = QDoubleSpinBox()
        self.radio_y = QDoubleSpinBox()
        for radio in (self.radio_x, self.radio_y):
            radio.setRange(2, 1e9)
            radio.setSuffix(" px")
            radio.valueChanged.connect(self.editar_radios)
        formulario.addRow("Horizontal radius", self.radio_x)
        formulario.addRow("Vertical radius", self.radio_y)

        self.ancho = QDoubleSpinBox()
        self.alto = QDoubleSpinBox()
        for campo in (self.ancho, self.alto):
            campo.setRange(LADO_MINIMO_RECTANGULO, 1e9)
            campo.setSuffix(" px")
        self.ancho.valueChanged.connect(lambda valor: self.editar_dimensiones(ancho=valor))
        self.alto.valueChanged.connect(lambda valor: self.editar_dimensiones(alto=valor))
        formulario.addRow("Width", self.ancho)
        formulario.addRow("Height", self.alto)

        self.radio_arco = QDoubleSpinBox()
        self.radio_arco.setRange(2, 1e9)
        self.radio_arco.setSuffix(" px")
        self.inicio_arco = QDoubleSpinBox()
        self.inicio_arco.setRange(0, 360)
        self.barrido_arco = QDoubleSpinBox()
        self.barrido_arco.setRange(-360, 360)
        self.barrido_arco.setToolTip("Negative angles sweep clockwise.")
        for angulo in (self.inicio_arco, self.barrido_arco):
            angulo.setSuffix(" \N{DEGREE SIGN}")
        for campo in (self.radio_arco, self.inicio_arco, self.barrido_arco):
            campo.setKeyboardTracking(False)
        self.radio_arco.valueChanged.connect(lambda valor: self.editar_arco(radio=valor))
        self.inicio_arco.valueChanged.connect(lambda valor: self.editar_arco(inicio=valor))
        self.barrido_arco.valueChanged.connect(lambda valor: self.editar_arco(barrido=valor))
        self.sector_arco = QCheckBox("Pie sector")
        self.sector_arco.toggled.connect(self.editar_sector)
        formulario.addRow("Radius", self.radio_arco)
        formulario.addRow("Start angle", self.inicio_arco)
        formulario.addRow("Sweep angle", self.barrido_arco)
        formulario.addRow(self.sector_arco)

        self.vertice = QSpinBox()
        self.vertice.valueChanged.connect(self.mostrar_vertice)
        self.vertice_x = QDoubleSpinBox()
        self.vertice_y = QDoubleSpinBox()
        for coordenada in (self.vertice_x, self.vertice_y):
            coordenada.setRange(-1e9, 1e9)
            coordenada.setKeyboardTracking(False)
            coordenada.valueChanged.connect(self.editar_vertice)
        self.insertar = QPushButton("Insert vertex")
        self.quitar = QPushButton("Remove vertex")
        self.insertar.clicked.connect(self.insertar_vertice)
        self.quitar.clicked.connect(self.quitar_vertice)
        formulario.addRow("Vertex", self.vertice)
        formulario.addRow("Vertex X", self.vertice_x)
        formulario.addRow("Vertex Y", self.vertice_y)
        formulario.addRow(self.insertar)
        formulario.addRow(self.quitar)

        self.cerrar = QCheckBox("Close outline")
        self.rellenar = QCheckBox("Fill shape")
        self.color_relleno = QPushButton()
        formulario.addRow(self.cerrar)
        formulario.addRow(self.rellenar)
        formulario.addRow("Fill color", self.color_relleno)
        self.cerrar.toggled.connect(self.editar_cierre)
        self.rellenar.toggled.connect(self.editar_relleno)
        self.color_relleno.clicked.connect(self.elegir_relleno)

    def mostrar(self, forma):
        misma_forma = self.forma is forma
        self.forma = forma
        self.campos_trazo.mostrar(forma)
        if forma is None:
            return

        elipse = isinstance(forma, Elipse)
        rectangulo = isinstance(forma, Rectangulo)
        poligono = isinstance(forma, Poligono)
        arco = isinstance(forma, Arco)
        self.formulario.setRowVisible(self.radio_x, elipse)
        self.formulario.setRowVisible(self.radio_y, elipse and not forma.circular)
        self.formulario.setRowVisible(self.ancho, rectangulo)
        self.formulario.setRowVisible(self.alto, rectangulo)
        self.formulario.setRowVisible(self.cerrar, isinstance(forma, FormaLibre))
        for campo in (self.radio_arco, self.inicio_arco, self.barrido_arco, self.sector_arco):
            self.formulario.setRowVisible(campo, arco)
        for campo in (self.vertice, self.vertice_x, self.vertice_y, self.insertar, self.quitar):
            self.formulario.setRowVisible(campo, poligono)

        if elipse:
            self.formulario.labelForField(self.radio_x).setText(
                "Radius" if forma.circular else "Horizontal radius"
            )
            with QSignalBlocker(self.radio_x), QSignalBlocker(self.radio_y):
                self.radio_x.setValue(forma.radio_x)
                self.radio_y.setValue(forma.radio_y)
        elif rectangulo:
            with QSignalBlocker(self.ancho), QSignalBlocker(self.alto):
                self.ancho.setValue(forma.ancho)
                self.alto.setValue(forma.alto)
        elif arco:
            self.mostrar_arco(forma)
        else:
            self.cerrar.setEnabled(len(forma.puntos) >= 3)
        if poligono:
            with QSignalBlocker(self.vertice):
                self.vertice.setRange(1, len(forma.puntos))
                if not misma_forma:
                    self.vertice.setValue(1)
            self.mostrar_vertice()

        with QSignalBlocker(self.cerrar), QSignalBlocker(self.rellenar):
            self.cerrar.setChecked(forma.cerrada)
            self.rellenar.setChecked(forma.rellena)
        self.rellenar.setEnabled(forma.permite_relleno)
        self.color_relleno.setEnabled(forma.tiene_relleno)
        mostrar_color(self.color_relleno, forma.color_relleno)

    def mostrar_arco(self, forma):
        with (
            QSignalBlocker(self.radio_arco), QSignalBlocker(self.inicio_arco),
            QSignalBlocker(self.barrido_arco), QSignalBlocker(self.sector_arco),
        ):
            self.radio_arco.setValue(forma.radio)
            self.inicio_arco.setValue(forma.inicio)
            self.barrido_arco.setValue(forma.barrido)
            self.sector_arco.setChecked(forma.cerrada)

    def editar_arco(self, radio=None, inicio=None, barrido=None):
        forma = self.forma
        if isinstance(forma, Arco):
            forma.cambiar_geometria(
                forma.radio if radio is None else radio,
                forma.inicio if inicio is None else inicio,
                forma.barrido if barrido is None else barrido,
            )
            self.mostrar_arco(forma)
            registrar_edicion(forma, "Change arc geometry")

    def editar_sector(self, activo):
        forma = self.forma
        if isinstance(forma, Arco):
            forma.cerrada = activo
            forma.actualizar_forma()
            self.mostrar(forma)
            registrar_edicion(forma, "Change arc closure")

    def editar_radios(self):
        if isinstance(self.forma, Elipse):
            self.forma.cambiar_radios(self.radio_x.value(), self.radio_y.value())
            registrar_edicion(self.forma, "Resize ellipse")

    def editar_dimensiones(self, ancho=None, alto=None):
        forma = self.forma
        if isinstance(forma, Rectangulo):
            forma.cambiar_dimensiones(
                forma.ancho if ancho is None else ancho,
                forma.alto if alto is None else alto,
            )
            registrar_edicion(forma, "Resize rectangle")

    def mostrar_vertice(self):
        forma = self.forma
        if not isinstance(forma, Poligono):
            return
        punto = forma.mapToScene(forma.puntos[self.vertice.value() - 1])
        with QSignalBlocker(self.vertice_x), QSignalBlocker(self.vertice_y):
            self.vertice_x.setValue(punto.x())
            self.vertice_y.setValue(punto.y())
        self.quitar.setEnabled(len(forma.puntos) > forma.minimo_vertices)

    def editar_vertice(self):
        forma = self.forma
        if isinstance(forma, Poligono):
            punto = forma.mapFromScene(QPointF(self.vertice_x.value(), self.vertice_y.value()))
            forma.mover_punto(self.vertice.value() - 1, punto)
            self.mostrar_vertice()
            registrar_edicion(forma, "Move vertex")

    def insertar_vertice(self):
        if isinstance(self.forma, Poligono):
            indice = self.forma.insertar_vertice(self.vertice.value() - 1)
            self.mostrar(self.forma)
            self.vertice.setValue(indice + 1)
            registrar_edicion(self.forma, "Insert vertex")

    def quitar_vertice(self):
        if isinstance(self.forma, Poligono):
            self.forma.quitar_vertice(self.vertice.value() - 1)
            self.mostrar(self.forma)
            registrar_edicion(self.forma, "Delete vertex")

    def editar_cierre(self, activo):
        if isinstance(self.forma, FormaLibre) and len(self.forma.puntos) >= 3:
            self.forma.cerrada = activo
            self.forma.actualizar_forma()
            self.mostrar(self.forma)
            registrar_edicion(self.forma, "Change outline closure")

    def editar_relleno(self, activo):
        if self.forma is not None:
            self.forma.rellena = activo
            self.forma.actualizar_relleno()
            self.color_relleno.setEnabled(self.forma.tiene_relleno)
            registrar_edicion(self.forma, "Change shape fill")

    def elegir_relleno(self):
        forma = self.forma
        if forma is None:
            return
        color = QColorDialog.getColor(
            forma.color_relleno, self, "Fill color", QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if color.isValid():
            forma.color_relleno = color
            forma.actualizar_relleno()
            mostrar_color(self.color_relleno, color)
            registrar_edicion(forma, "Change fill color")
