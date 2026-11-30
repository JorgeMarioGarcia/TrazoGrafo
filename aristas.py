from math import cos, hypot, pi, sin, sqrt

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QComboBox, QFormLayout, QGraphicsItem, QWidget

from etiquetas import CamposEtiqueta, EtiquetaGrafo
from trazos import CamposTrazo, Trazo, punta_flecha


ANGULOS_LAZO = (-pi / 2, 0, pi / 2, pi, -pi / 4, pi / 4, 3 * pi / 4, -3 * pi / 4)


class Arista(Trazo):
    def __init__(self, origen, destino, paralelas, invertida=False):
        super().__init__()
        self.origen = origen
        self.destino = destino
        self.paralelas = paralelas
        self.invertida = invertida
        self.sentido = "ninguno"
        self.trazado = "curva" if paralelas else "recta"
        if self.es_lazo:
            self.trazado = "lazo"
        self.curvatura = self.curvatura_libre() if self.trazado == "curva" else 0.0
        self.extension_lazo = self.extension_lazo_libre() if self.es_lazo else None
        self.carril_recto = 0.0
        self.total_rectas = 1
        self.inicio_arrastre = None
        self.curvatura_inicial = 0.0
        self.punta_inicial = QPointF()

        lapiz = QPen(QColor("#475569"), 2)
        lapiz.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.setPen(lapiz)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setZValue(-1)
        self.etiqueta = EtiquetaGrafo(self, "#1e293b")
        self.etiqueta.hide()
        self.actualizar()

    @property
    def es_lazo(self):
        return self.origen is self.destino

    def extension_lazo_libre(self):
        ocupadas = [arista.extension_lazo for arista in self.paralelas]
        for indice in range(len(ocupadas) + 1):
            nivel, direccion = divmod(indice, len(ANGULOS_LAZO))
            angulo = ANGULOS_LAZO[direccion]
            propuesta = QPointF(cos(angulo), sin(angulo)) * (40 + 30 * nivel)
            if all((propuesta - otra).manhattanLength() >= 12 for otra in ocupadas):
                return propuesta

    def direccion_lazo(self):
        extension = self.extension_lazo
        return extension * (1.0 / hypot(extension.x(), extension.y()))

    def radio_base_lazo(self):
        # Radio del circulo que contiene incluso las esquinas de un nodo cuadrado.
        return self.origen.tamano * sqrt(2) / 2

    def punta_lazo(self):
        return self.extension_lazo + self.direccion_lazo() * self.radio_base_lazo()

    def mover_lazo(self, punta):
        distancia = hypot(punta.x(), punta.y())
        direccion = punta * (1.0 / distancia) if distancia > 1e-6 else self.direccion_lazo()
        self.extension_lazo = direccion * max(16.0, distancia - self.radio_base_lazo())
        self.actualizar()

    def curvatura_libre(self):
        ocupadas = [
            arista.curvatura
            for arista in self.paralelas
            if arista is not self and arista.trazado == "curva"
        ]
        for indice in range(len(ocupadas) + 1):
            magnitud = 36 * (indice // 2 + 1)
            propuesta = magnitud if indice % 2 == 0 else -magnitud
            if all(abs(propuesta - actual) >= 18 for actual in ocupadas):
                return float(propuesta)

    def distribuir_rectas(self):
        rectas = [arista for arista in self.paralelas if arista.trazado == "recta"]
        centro = (len(rectas) - 1) / 2
        for indice, arista in enumerate(rectas):
            arista.carril_recto = indice - centro
            arista.total_rectas = len(rectas)
            arista.actualizar()

    def separacion_rectas(self):
        if self.total_rectas <= 1:
            return 10.0
        menor_tamano = min(self.origen.tamano, self.destino.tamano)
        return min(10.0, 0.56 * menor_tamano / (self.total_rectas - 1))

    def cambiar_trazado(self, trazado, curvatura=None):
        if self.es_lazo or trazado == self.trazado:
            return
        if trazado == "curva":
            self.curvatura = self.curvatura_libre() if curvatura is None else curvatura
        self.trazado = trazado
        self.distribuir_rectas()
        if trazado == "curva":
            self.actualizar()

    def normal(self):
        delta = self.destino.scenePos() - self.origen.scenePos()
        longitud = hypot(delta.x(), delta.y())
        if longitud == 0:
            return QPointF(0, 1)
        return QPointF(-delta.y() / longitud, delta.x() / longitud)

    def actualizar(self):
        origen = self.origen.scenePos()
        destino = self.destino.scenePos()
        normal = self.normal()
        centro = (origen + destino) * 0.5

        if self.es_lazo:
            punta = self.punta_lazo()
            avance = punta * (4 / 3)
            lateral = QPointF(-punta.y(), punta.x()) * 1.3
            camino = QPainterPath(origen)
            camino.cubicTo(origen + avance - lateral, origen + avance + lateral, origen)
        elif origen == destino:
            camino = QPainterPath(origen)
        elif self.trazado == "curva":
            camino = QPainterPath(origen)
            camino.quadTo(centro + normal * (2 * self.curvatura), destino)
        else:
            desplazamiento = normal * (self.carril_recto * self.separacion_rectas())
            camino = QPainterPath(origen + desplazamiento)
            camino.lineTo(destino + desplazamiento)

        self.setPath(camino)
        self.ubicar_etiqueta()

    def cambiar_etiqueta(self, texto, formato=None):
        self.etiqueta.cambiar(texto, formato)
        self.etiqueta.setVisible(bool(texto))
        self.ubicar_etiqueta()

    def ubicar_etiqueta(self):
        if not self.etiqueta.text():
            return
        lado = -1 if self.trazado == "curva" and self.curvatura < 0 else 1
        camino = self.path()
        punto = self.origen.scenePos() if camino.isEmpty() else camino.pointAtPercent(0.5)
        direccion = self.direccion_lazo() if self.es_lazo else self.normal() * lado
        centro = punto + direccion * 12
        self.etiqueta.setPos(centro - self.etiqueta.boundingRect().center())

    def ancho_seleccion(self):
        ancho = super().ancho_seleccion()
        if self.trazado == "recta" and self.total_rectas > 1:
            ancho = min(ancho, self.separacion_rectas())
        return ancho

    def cambiar_sentido(self, sentido):
        self.sentido = sentido
        self.actualizar_puntas()

    def calcular_puntas(self):
        if self.sentido == "ninguno" or self.path().isEmpty():
            return ()
        extremo_destino = 0 if self.invertida else 1
        if self.sentido == "ambos":
            extremos = (0, 1)
        else:
            extremos = (extremo_destino if self.sentido == "destino" else 1 - extremo_destino,)
        return (self.punta_en_extremo(extremo) for extremo in extremos)

    def punta_en_extremo(self, extremo):
        camino = self.path()
        nodo = self.destino if extremo else self.origen
        contorno = nodo.shape()
        avance = -1 if extremo else 1

        def dentro(t):
            return contorno.contains(nodo.mapFromScene(camino.pointAtPercent(t)))

        interior = extremo
        for paso in range(1, 65):
            exterior = extremo + avance * paso / 64
            if not dentro(exterior):
                break
            interior = exterior
        else:
            return None

        # Recorta la punta sobre el contorno, incluso en curvas, lazos y rombos.
        for _ in range(12):
            medio = (interior + exterior) * 0.5
            if dentro(medio):
                interior = medio
            else:
                exterior = medio

        punta = camino.pointAtPercent(exterior)
        anterior = camino.pointAtPercent(min(1, max(0, exterior + avance * 0.009)))
        return punta_flecha(punta, punta - anterior, self.pen().widthF(), 0.45 * camino.length())

    def mousePressEvent(self, evento):
        super().mousePressEvent(evento)
        if evento.isAccepted() and evento.button() == Qt.MouseButton.LeftButton:
            self.inicio_arrastre = evento.scenePos()
            if self.es_lazo:
                self.punta_inicial = self.punta_lazo()
            elif self.trazado == "curva":
                self.curvatura_inicial = self.curvatura
            else:
                self.curvatura_inicial = self.carril_recto * self.separacion_rectas()

    def mouseMoveEvent(self, evento):
        if self.inicio_arrastre is None:
            super().mouseMoveEvent(evento)
            return

        delta = evento.scenePos() - self.inicio_arrastre
        if self.es_lazo:
            self.mover_lazo(self.punta_inicial + delta)
            evento.accept()
            return

        movimiento = QPointF.dotProduct(delta, self.normal())
        curvatura = self.curvatura_inicial + movimiento

        if self.trazado == "curva":
            self.curvatura = curvatura
            self.actualizar()
        elif abs(movimiento) >= 3:
            self.cambiar_trazado("curva", curvatura)
            self.scene().trazado_cambiado.emit()
        evento.accept()

    def mouseReleaseEvent(self, evento):
        self.inicio_arrastre = None
        super().mouseReleaseEvent(evento)


class PanelAristas(QWidget):
    def __init__(self):
        super().__init__()
        self.arista = None
        formulario = QFormLayout(self)

        self.campos_etiqueta = CamposEtiqueta(formulario)
        self.trazado = QComboBox()
        self.trazado.addItem("Recta", "recta")
        self.trazado.addItem("Curva", "curva")

        self.sentido = QComboBox()
        self.sentido.addItem("Sin flecha", "ninguno")
        self.sentido.addItem("Origen \u2192 destino", "destino")
        self.sentido.addItem("Destino \u2192 origen", "origen")
        self.sentido.addItem("Ambos extremos", "ambos")
        self.sentido.setToolTip("El origen es el primer nodo pulsado al crear la arista.")

        formulario.addRow("Trazado", self.trazado)
        formulario.addRow("Flechas", self.sentido)
        self.campos_trazo = CamposTrazo(formulario)

        self.trazado.activated.connect(self.editar_trazado)
        self.sentido.activated.connect(self.editar_sentido)

    def mostrar(self, arista):
        self.arista = arista
        self.campos_etiqueta.mostrar(arista)
        self.campos_trazo.mostrar(arista)
        if arista is None:
            return

        indice_lazo = self.trazado.findData("lazo")
        if arista.es_lazo and indice_lazo == -1:
            self.trazado.addItem("Lazo", "lazo")
        elif not arista.es_lazo and indice_lazo != -1:
            self.trazado.removeItem(indice_lazo)
        self.trazado.setEnabled(not arista.es_lazo)
        self.trazado.setCurrentIndex(self.trazado.findData(arista.trazado))
        self.sentido.setCurrentIndex(self.sentido.findData(arista.sentido))

    def editar_trazado(self, indice):
        if self.arista is not None:
            self.arista.cambiar_trazado(self.trazado.itemData(indice))

    def editar_sentido(self, indice):
        if self.arista is not None:
            self.arista.cambiar_sentido(self.sentido.itemData(indice))
