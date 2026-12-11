from math import atan2, cos, degrees, hypot, pi, sin, sqrt

from PySide6.QtCore import QLineF, QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPainterPath, QPainterPathStroker, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGraphicsEllipseItem, QGraphicsItem,
    QGraphicsLineItem, QPushButton, QWidget,
)

from etiquetas import CamposEtiqueta, EtiquetaGrafo
from historial import registrar_edicion
from flechas_matematicas import FLECHAS, parametro_borde, recortar, trazos_flecha
from trazos import CamposTrazo, Trazo, punta_flecha


ANGULOS_LAZO = (-pi / 2, 0, pi / 2, pi, -pi / 4, pi / 4, 3 * pi / 4, -3 * pi / 4)
FORMAS_PUNTA = (("Filled triangle", "triangulo"), ("Open tip", "abierta"), ("Diamond", "rombo")) + FLECHAS
POSICION_TEXTO = ("etiqueta", "etiqueta_peso")


class ControlBezier(QGraphicsEllipseItem):
    def __init__(self, arista, indice):
        super().__init__(-5, -5, 10, 10, arista)
        self.indice = indice
        self.setPen(QPen(QColor("#c2410c"), 1))
        self.setBrush(QColor("#fdba74"))
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip(f"B\u00e9zier control {indice + 1}")
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setZValue(2)
        self.guia = QGraphicsLineItem(arista)
        self.guia.setPen(QPen(QColor("#c2410c"), 1, Qt.PenStyle.DashLine))
        self.guia.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.ocultar()

    def ubicar(self, ancla, punto):
        self.setPos(punto)
        self.guia.setLine(QLineF(ancla, punto))
        self.guia.show()
        self.show()

    def ocultar(self):
        self.hide()
        self.guia.hide()

    def mousePressEvent(self, evento):
        self.desfase = self.pos() - evento.scenePos()
        evento.accept()

    def mouseMoveEvent(self, evento):
        self.parentItem().mover_control(self.indice, evento.scenePos() + self.desfase)
        evento.accept()


class EtiquetaArista(EtiquetaGrafo):
    def __init__(self, arista, clave):
        super().__init__(arista, "#1e293b")
        self.clave = clave
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, evento):
        arista = self.parentItem()
        if not arista.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable:
            evento.ignore()
            return
        if not arista.isSelected():
            arista.scene().clearSelection()
            arista.setSelected(True)
        self.desfase = self.mapToScene(self.boundingRect().center()) - evento.scenePos()
        evento.accept()

    def mouseMoveEvent(self, evento):
        self.parentItem().arrastrar_texto(self.clave, evento.scenePos() + self.desfase)
        evento.accept()

    def mouseReleaseEvent(self, evento):
        self.scene().trazado_cambiado.emit()
        evento.accept()


class Arista(Trazo):
    def __init__(self, origen, destino, paralelas, invertida=False):
        super().__init__()
        self.trazos_math = []
        self.origen = origen
        self.destino = destino
        self.paralelas = paralelas
        self.invertida = invertida
        self.sentido = "ninguno"
        self.escala_punta = 1.0
        self.flecha_media = False
        self.controles = None
        self.posiciones_texto = {}
        self.peso = 1.0
        self.mostrar_peso = False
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
        self.etiqueta = EtiquetaArista(self, "etiqueta")
        self.etiqueta.hide()
        self.etiqueta_peso = EtiquetaArista(self, "etiqueta_peso")
        self.etiqueta_peso.hide()
        self.asas_bezier = ()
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
            if curvatura is not None:
                self.curvatura = curvatura
                self.controles = None
            elif self.controles is None:
                self.curvatura = self.curvatura_libre()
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
        if self.es_lazo or (self.trazado == "curva" and origen != destino):
            camino = QPainterPath(origen)
            camino.cubicTo(*self.puntos_bezier(), destino)
        elif origen == destino:
            camino = QPainterPath(origen)
        else:
            desplazamiento = normal * (self.carril_recto * self.separacion_rectas())
            camino = QPainterPath(origen + desplazamiento)
            camino.lineTo(destino + desplazamiento)

        if not camino.isEmpty() and "formula" in (self.origen.forma, self.destino.forma):
            inicio = parametro_borde(camino,self.origen,False) if self.origen.forma=="formula" else 0.
            fin = parametro_borde(camino,self.destino,True) if self.destino.forma=="formula" else 1.
            camino = recortar(camino,inicio,fin)
        self.setPath(camino)
        self.ubicar_etiqueta()
        self.actualizar_asas()

    def puntos_bezier(self):
        origen, destino = self.origen.scenePos(), self.destino.scenePos()
        if self.controles is not None:
            primero, segundo = self.controles
            return origen + primero, destino + segundo
        if self.es_lazo:
            punta = self.punta_lazo()
            avance = punta * (4 / 3)
            lateral = QPointF(-punta.y(), punta.x()) * 1.3
            return origen + avance - lateral, destino + avance + lateral
        cuadratico = (origen + destino) / 2 + self.normal() * (2 * self.curvatura)
        return origen + (cuadratico - origen) * (2 / 3), destino + (cuadratico - destino) * (2 / 3)

    def actualizar_asas(self):
        if self.isSelected() and self.trazado != "recta" and not self.path().isEmpty():
            if not self.asas_bezier:
                self.asas_bezier = tuple(ControlBezier(self, indice) for indice in range(2))
            anclas = (self.origen.scenePos(), self.destino.scenePos())
            for asa, ancla, punto in zip(self.asas_bezier, anclas, self.puntos_bezier()):
                asa.ubicar(ancla, punto)
        else:
            for asa in self.asas_bezier:
                asa.ocultar()

    def itemChange(self, cambio, valor):
        resultado = super().itemChange(cambio, valor)
        if cambio == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.actualizar_asas()
        return resultado

    def mover_control(self, indice, punto):
        anclas = (self.origen.scenePos(), self.destino.scenePos())
        controles = list(self.puntos_bezier())
        controles[indice] = punto
        self.controles = tuple(control - ancla for control, ancla in zip(controles, anclas))
        self.actualizar()

    def cambiar_etiqueta(self, texto, formato=None):
        self.etiqueta.cambiar(texto, formato)
        self.etiqueta.setVisible(bool(texto))
        self.ubicar_etiqueta()

    def ubicar_etiqueta(self):
        if not self.etiqueta.text() and not self.mostrar_peso:
            return
        direccion = self.direccion_texto_predeterminada()
        camino = self.path()
        punto_medio = self.origen.scenePos() if camino.isEmpty() else camino.pointAtPercent(0.5)
        for clave in POSICION_TEXTO:
            etiqueta = getattr(self, clave)
            punto = punto_medio + direccion * self.separacion_predeterminada(clave)
            angulo = 0
            if clave in self.posiciones_texto and not camino.isEmpty():
                posicion, separacion, inclinada = self.posiciones_texto[clave]
                tangente = self.tangente(posicion)
                normal = QPointF(-tangente.y(), tangente.x())
                punto = camino.pointAtPercent(posicion) + normal * separacion
                if inclinada:
                    angulo = (degrees(atan2(tangente.y(), tangente.x())) + 90) % 180 - 90
            centro = etiqueta.boundingRect().center()
            etiqueta.setTransformOriginPoint(centro)
            etiqueta.setRotation(angulo)
            etiqueta.setPos(punto - centro)

    def direccion_texto_predeterminada(self):
        lado = -1 if self.trazado == "curva" and self.curvatura < 0 else 1
        return self.direccion_lazo() if self.es_lazo else self.normal() * lado

    def separacion_predeterminada(self, clave):
        return -12 if clave == "etiqueta_peso" and self.etiqueta.text() else 12

    def tangente(self, posicion):
        camino = self.path()
        delta = camino.pointAtPercent(min(1, posicion + 0.001)) - camino.pointAtPercent(max(0, posicion - 0.001))
        longitud = hypot(delta.x(), delta.y())
        return delta / longitud if longitud > 1e-8 else QPointF(1, 0)

    def ubicacion_texto(self, clave):
        if clave in self.posiciones_texto:
            return self.posiciones_texto[clave]
        tangente = self.tangente(0.5)
        normal = QPointF(-tangente.y(), tangente.x())
        signo = 1 if QPointF.dotProduct(normal, self.direccion_texto_predeterminada()) >= 0 else -1
        return 0.5, signo * self.separacion_predeterminada(clave), False

    def cambiar_ubicacion_texto(self, clave, posicion, separacion, inclinada):
        self.posiciones_texto[clave] = (posicion, separacion, inclinada)
        self.ubicar_etiqueta()

    def arrastrar_texto(self, clave, objetivo):
        camino = self.path()
        if camino.isEmpty():
            return

        def distancia(posicion):
            delta = camino.pointAtPercent(posicion) - objetivo
            return QPointF.dotProduct(delta, delta)

        pasos = 32
        posicion = min((indice / pasos for indice in range(pasos + 1)), key=distancia)
        margen = 1 / pasos
        for _ in range(8):
            posicion = min(max(0, posicion - margen), posicion, min(1, posicion + margen), key=distancia)
            margen /= 2
        tangente = self.tangente(posicion)
        normal = QPointF(-tangente.y(), tangente.x())
        separacion = QPointF.dotProduct(objetivo - camino.pointAtPercent(posicion), normal)
        # Use the same precision as the inspector.
        posicion = round(posicion, 3)
        separacion = round(separacion, 1)
        self.cambiar_ubicacion_texto(clave, posicion, separacion, self.ubicacion_texto(clave)[2])

    def cambiar_peso(self, peso, mostrar):
        self.peso = peso
        self.mostrar_peso = mostrar
        self.etiqueta_peso.cambiar(format(peso, ".12g"), "texto")
        self.etiqueta_peso.setVisible(mostrar)
        self.ubicar_etiqueta()

    def ancho_seleccion(self):
        ancho = super().ancho_seleccion()
        if self.trazado == "recta" and self.total_rectas > 1:
            ancho = min(ancho, self.separacion_rectas())
        return ancho

    def cambiar_sentido(self, sentido):
        self.sentido = sentido
        self.actualizar_puntas()

    def matematica(self):
        return self.sentido != "ninguno" and self.forma_punta.startswith("math_")

    def actualizar_puntas(self):
        super().actualizar_puntas()
        caminos = trazos_flecha(self) if self.matematica() else []
        if self.trazos_math or caminos:
            self.prepareGeometryChange()
            self.trazos_math = caminos
            self.update()

    def boundingRect(self):
        rect = super().boundingRect()
        for camino in self.trazos_math:
            margen = self.pen().widthF()
            rect = rect.united(camino.controlPointRect().adjusted(-margen,-margen,margen,margen))
        return rect

    def shape(self):
        zona = super().shape()
        if self.trazos_math:
            trazo = QPainterPathStroker()
            trazo.setWidth(self.ancho_seleccion())
            for camino in self.trazos_math:
                zona = zona.united(trazo.createStroke(camino))
        return zona

    def paint(self, pintor, opcion, widget=None):
        if not self.matematica():
            return super().paint(pintor, opcion, widget)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        lapiz = self.pen()
        if self.isSelected():
            resalte = QPen(QColor("#93c5fd"), lapiz.widthF()+5)
            pintor.setPen(resalte)
            pintor.drawPath(self.path())
        pintor.setPen(lapiz)
        for camino in self.trazos_math:
            pintor.drawPath(camino)

    def calcular_puntas(self):
        if self.sentido == "ninguno" or self.path().isEmpty() or self.matematica():
            return ()
        extremo_destino = 0 if self.invertida else 1
        if self.sentido == "ambos":
            extremos = (0, 1)
        else:
            extremos = (extremo_destino if self.sentido == "destino" else 1 - extremo_destino,)
        puntas = [self.punta_en_extremo(extremo) for extremo in extremos]
        if self.flecha_media:
            hacia_fin = extremo_destino if self.sentido != "origen" else 1 - extremo_destino
            camino = self.path()
            longitud = camino.length()
            medio = camino.percentAtLength(longitud / 2)
            tangente = self.tangente(medio) * (1 if hacia_fin else -1)
            puntas.append(self.crear_punta(camino.pointAtPercent(medio), tangente, longitud / 4))
        return puntas

    def crear_punta(self, punto, direccion, limite):
        return punta_flecha(punto, direccion, self.pen().widthF(), limite, self.forma_punta, self.escala_punta)

    def punta_en_extremo(self, extremo):
        camino = self.path()
        nodo = self.destino if extremo else self.origen
        if nodo.forma == "formula":
            delta = self.tangente(extremo) * (1 if extremo else -1)
            return self.crear_punta(camino.pointAtPercent(extremo), delta, camino.length()*.45)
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
        return self.crear_punta(punta, punta - anterior, 0.45 * camino.length())

    def mousePressEvent(self, evento):
        super().mousePressEvent(evento)
        if evento.isAccepted() and evento.button() == Qt.MouseButton.LeftButton:
            self.inicio_arrastre = evento.scenePos()
            self.controles_iniciales = self.controles if self.trazado != "recta" else None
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
        if self.controles_iniciales is not None:
            self.controles = tuple(punto + delta for punto in self.controles_iniciales)
            self.actualizar()
            evento.accept()
            return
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
        self.trazado.addItem("Straight", "recta")
        self.trazado.addItem("Curved", "curva")

        self.sentido = QComboBox()
        self.sentido.addItem("No arrow", "ninguno")
        self.sentido.addItem("Source \u2192 target", "destino")
        self.sentido.addItem("Target \u2192 source", "origen")
        self.sentido.addItem("Both ends", "ambos")
        self.sentido.setToolTip("The source is the first node you clicked when creating the edge.")

        formulario.addRow("Path", self.trazado)
        formulario.addRow("Arrows", self.sentido)
        self.forma_punta = QComboBox()
        for texto, forma in FORMAS_PUNTA:
            self.forma_punta.addItem(texto, forma)
        self.escala_punta = QDoubleSpinBox()
        self.escala_punta.setRange(40, 300)
        self.escala_punta.setDecimals(0)
        self.escala_punta.setSingleStep(10)
        self.escala_punta.setSuffix(" %")
        self.escala_punta.setKeyboardTracking(False)
        self.flecha_media = QCheckBox("Add midpoint arrow")
        formulario.addRow("Arrowhead", self.forma_punta)
        formulario.addRow("Arrowhead size", self.escala_punta)
        formulario.addRow(self.flecha_media)
        self.forma_punta.activated.connect(self.editar_puntas)
        self.escala_punta.valueChanged.connect(self.editar_puntas)
        self.flecha_media.toggled.connect(self.editar_puntas)
        self.peso = QDoubleSpinBox()
        self.peso.setDecimals(6)
        self.peso.setRange(-1e100, 1e100)
        self.peso.setKeyboardTracking(False)
        self.mostrar_peso = QCheckBox("Show weight")
        formulario.addRow("Weight", self.peso)
        formulario.addRow(self.mostrar_peso)
        self.peso.valueChanged.connect(lambda valor: self.editar_peso(peso=valor))
        self.mostrar_peso.toggled.connect(lambda valor: self.editar_peso(mostrar=valor))
        self.campos_trazo = CamposTrazo(formulario)

        self.texto_objetivo = QComboBox()
        self.texto_objetivo.addItem("Label", "etiqueta")
        self.texto_objetivo.addItem("Weight", "etiqueta_peso")
        self.texto_posicion = QDoubleSpinBox()
        self.texto_posicion.setRange(0, 100)
        self.texto_posicion.setDecimals(1)
        self.texto_posicion.setSuffix(" %")
        self.texto_separacion = QDoubleSpinBox()
        self.texto_separacion.setRange(-1e9, 1e9)
        self.texto_separacion.setDecimals(1)
        self.texto_separacion.setSuffix(" px")
        self.texto_separacion.setToolTip("Use a negative offset to place the text on the other side.")
        self.texto_inclinado = QCheckBox("Follow edge angle")
        self.restablecer_texto = QPushButton("Reset placement")
        for campo in (self.texto_posicion, self.texto_separacion):
            campo.setKeyboardTracking(False)
            campo.valueChanged.connect(self.editar_ubicacion_texto)
        formulario.addRow("Place text", self.texto_objetivo)
        formulario.addRow("Position", self.texto_posicion)
        formulario.addRow("Offset", self.texto_separacion)
        formulario.addRow(self.texto_inclinado)
        invertir = QPushButton("Switch label side")
        invertir.clicked.connect(self.invertir_etiqueta)
        formulario.addRow(invertir)
        formulario.addRow(self.restablecer_texto)
        self.texto_objetivo.activated.connect(self.mostrar_ubicacion_texto)
        self.texto_inclinado.toggled.connect(self.editar_ubicacion_texto)
        self.restablecer_texto.clicked.connect(self.reiniciar_ubicacion_texto)
        self.campos_etiqueta.entrada.textEdited.connect(self.mostrar_ubicacion_texto)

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
            self.trazado.addItem("Loop", "lazo")
        elif not arista.es_lazo and indice_lazo != -1:
            self.trazado.removeItem(indice_lazo)
        self.trazado.setEnabled(not arista.es_lazo)
        self.trazado.setCurrentIndex(self.trazado.findData(arista.trazado))
        self.sentido.setCurrentIndex(self.sentido.findData(arista.sentido))
        self.forma_punta.setCurrentIndex(self.forma_punta.findData(arista.forma_punta))
        with QSignalBlocker(self.escala_punta), QSignalBlocker(self.flecha_media):
            self.escala_punta.setValue(arista.escala_punta * 100)
            self.flecha_media.setChecked(arista.flecha_media)
        self.activar_puntas()
        with QSignalBlocker(self.peso), QSignalBlocker(self.mostrar_peso):
            self.peso.setValue(arista.peso)
            self.mostrar_peso.setChecked(arista.mostrar_peso)
        self.mostrar_ubicacion_texto()

    def activar_puntas(self):
        dirigida = self.arista.sentido != "ninguno"
        for campo in (self.forma_punta, self.escala_punta, self.flecha_media):
            campo.setEnabled(dirigida)

    def invertir_etiqueta(self):
        if self.arista:
            clave = self.texto_objetivo.currentData()
            t, distancia, giro = self.arista.ubicacion_texto(clave)
            self.arista.cambiar_ubicacion_texto(clave,t,-distancia or -14,giro)
            self.mostrar_ubicacion_texto()
            registrar_edicion(self.arista, "Switch label side")

    def editar_puntas(self):
        arista = self.arista
        if arista is not None:
            arista.forma_punta = self.forma_punta.currentData()
            arista.escala_punta = self.escala_punta.value() / 100
            arista.flecha_media = self.flecha_media.isChecked()
            arista.actualizar_puntas()
            registrar_edicion(arista, "Change edge arrowheads")

    def mostrar_ubicacion_texto(self):
        if self.arista is None:
            return
        clave = self.texto_objetivo.currentData()
        posicion, separacion, inclinada = self.arista.ubicacion_texto(clave)
        with (
            QSignalBlocker(self.texto_posicion), QSignalBlocker(self.texto_separacion),
            QSignalBlocker(self.texto_inclinado),
        ):
            self.texto_posicion.setValue(posicion * 100)
            self.texto_separacion.setValue(separacion)
            self.texto_inclinado.setChecked(inclinada)
        self.restablecer_texto.setEnabled(clave in self.arista.posiciones_texto)

    def editar_ubicacion_texto(self):
        arista = self.arista
        if arista is not None:
            arista.cambiar_ubicacion_texto(
                self.texto_objetivo.currentData(), self.texto_posicion.value() / 100,
                self.texto_separacion.value(), self.texto_inclinado.isChecked(),
            )
            self.restablecer_texto.setEnabled(True)
            registrar_edicion(arista, "Change edge text placement")

    def reiniciar_ubicacion_texto(self):
        arista = self.arista
        if arista is not None:
            arista.posiciones_texto.pop(self.texto_objetivo.currentData(), None)
            arista.ubicar_etiqueta()
            self.mostrar_ubicacion_texto()
            registrar_edicion(arista, "Reset edge text placement")

    def editar_peso(self, peso=None, mostrar=None):
        arista = self.arista
        if arista is not None:
            arista.cambiar_peso(
                arista.peso if peso is None else peso,
                arista.mostrar_peso if mostrar is None else mostrar,
            )
            self.mostrar_ubicacion_texto()
            registrar_edicion(arista, "Change edge weight")

    def editar_trazado(self, indice):
        if self.arista is not None:
            self.arista.cambiar_trazado(self.trazado.itemData(indice))
            self.mostrar_ubicacion_texto()
            registrar_edicion(self.arista, "Change edge path")

    def editar_sentido(self, indice):
        if self.arista is not None:
            self.arista.cambiar_sentido(self.sentido.itemData(indice))
            self.activar_puntas()
            registrar_edicion(self.arista, "Change edge direction")
