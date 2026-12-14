"""Transformaciones en coordenadas del lienzo, con un marco por selección."""
from math import atan2, degrees
from shiboken6 import isValid

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QLabel, QPushButton, QWidget

from adornos import LineaLibre, TextoLibre
from nodos import Nodo
from idioma import tr


def giro(grados):
    return QTransform().rotate(grados)


def direccion(vector):
    return degrees(atan2(vector.y(), vector.x()))


def limites(item, matriz):
    if isinstance(item, TextoLibre):
        return matriz.mapRect(item.boundingRect())
    return matriz.map(item.path()).boundingRect()


def marco(items, angulo=0):
    inversa = giro(-angulo)
    cajas = [limites(i, i.sceneTransform() * inversa) for i in items]
    # QRectF.united omite líneas de ancho o alto cero.
    return QRectF(QPointF(min(r.left() for r in cajas), min(r.top() for r in cajas)),
                  QPointF(max(r.right() for r in cajas), max(r.bottom() for r in cajas)))


class Transformacion:
    def __init__(self, items):
        self.angulo = 0.
        if len(items) == 1:
            item = items[0]
            if isinstance(item, LineaLibre):
                self.angulo = direccion(item.linea.p2() - item.linea.p1())
            else:
                self.angulo = direccion(item.transform().map(QPointF(1, 0)))
        caja = marco(items, self.angulo)
        self.centro = giro(self.angulo).map(caja.center())
        self.ancho, self.alto = caja.width(), caja.height()
        self.originales = [(i, i.pos(), i.transform()) for i in items]
        self.lineas = {i: QLineF(i.linea) for i in items if isinstance(i, LineaLibre)}
        nodos = {i for i in items if isinstance(i, Nodo)}
        self.curvas = {}
        for nodo in nodos:
            for arista in nodo.aristas:
                if arista.origen in nodos and arista.destino in nodos and (
                    arista.es_lazo or arista.trazado == "curva"
                ):
                    p, q = arista.puntos_bezier()
                    self.curvas[arista] = (arista.controles, p-arista.origen.pos(), q-arista.destino.pos())

    def aplicar(self, centro, ancho, alto, angulo, espejo_x=False, espejo_y=False):
        sx = ancho / self.ancho if self.ancho > 1e-7 else 1
        sy = alto / self.alto if self.alto > 1e-7 else 1
        cambio = QTransform()
        if sx != 1 or sy != 1 or angulo != self.angulo:
            cambio = giro(-self.angulo) * QTransform.fromScale(sx, sy) * giro(angulo)
        cambio *= QTransform.fromScale(-1 if espejo_x else 1, -1 if espejo_y else 1)
        if any(not (matriz * cambio).isInvertible() for _, _, matriz in self.originales):
            return False
        for item, origen, matriz in self.originales:
            posicion = origen + (centro - self.centro) if cambio.isIdentity() else centro + cambio.map(origen - self.centro)
            if isinstance(item, LineaLibre):
                item.linea = cambio.map(self.lineas[item])
                item.actualizar_linea()
            else:
                item.setTransform(matriz * cambio)
            if isinstance(item, Nodo):
                item.mover_con_grupo(posicion)
                item.actualizar_aristas()
            else:
                item.setPos(posicion)
        for arista, (original, p, q) in self.curvas.items():
            arista.controles = original if cambio.isIdentity() else (cambio.map(p), cambio.map(q))
            arista.actualizar()
        return True

    def valores(self):
        return self.centro, self.ancho, self.alto, self.angulo


class PanelTransformar(QWidget):
    def __init__(self):
        super().__init__()
        self.vista = self.base = self.arrastre = None
        formulario = QFormLayout(self)
        ayuda = QLabel("Drag a corner to resize or the round handle to rotate. Hold Shift for proportions or 15° steps.")
        ayuda.setWordWrap(True)
        formulario.addRow(ayuda)
        self.campos = []
        self.etiqueta_angulo = QLabel()
        for nombre in ("Center X", "Center Y", "Width", "Height", self.etiqueta_angulo):
            campo = QDoubleSpinBox()
            campo.setDecimals(3)
            campo.setRange(0 if nombre in ("Width", "Height") else -1e7, 1e7)
            campo.setKeyboardTracking(False)
            self.campos.append(campo)
            formulario.addRow(nombre, campo)
        self.campos[-1].setSuffix("°")
        self.campos[-1].setRange(-360, 360)
        self.botones = []
        for texto, x, y in (("Apply", False, False), ("Flip horizontally", True, False),
                             ("Flip vertically", False, True)):
            boton = QPushButton(texto)
            boton.clicked.connect(lambda _, x=x, y=y: self.confirmar(x, y))
            formulario.addRow(boton)
            self.botones.append(boton)

    def vincular(self, vista, items):
        if self.vista is not None and isValid(self.vista) and self.vista is not vista:
            self.vista.transformador = None
            self.vista.viewport().update()
        self.arrastre = None
        self.vista = vista
        self.base = Transformacion(items) if items else None
        if vista is not None:
            vista.transformador = self
            self.etiqueta_angulo.setText(tr("Angle" if len(items) == 1 else "Rotate by"))
            if self.base:
                self.mostrar(*self.base.valores())
            vista.viewport().update()

    def mostrar(self, centro, ancho, alto, angulo):
        self.actual = centro, ancho, alto, angulo
        for i, (campo, valor) in enumerate(zip(self.campos, (centro.x(), centro.y(), ancho, alto, angulo))):
            if i in (2, 3):
                campo.setEnabled(valor > 1e-7)
                campo.setMinimum(0.001 if campo.isEnabled() else 0)
            campo.setValue(valor)
        self.iniciales = [c.value() for c in self.campos]

    def confirmar(self, x=False, y=False):
        if not self.base:
            return
        centro, ancho, alto, angulo = self.base.valores()
        exactos = (centro.x(), centro.y(), ancho, alto, angulo)
        cx, cy, w, h, a = [campo.value() if campo.value() != inicio else original
                           for campo, inicio, original in zip(self.campos, self.iniciales, exactos)]
        self.base.aplicar(QPointF(cx, cy), w, h, a, x, y)
        self.terminar()

    def cancelar(self):
        self.arrastre = None
        self.base.aplicar(*self.base.valores())
        self.mostrar(*self.base.valores())
        self.vista.viewport().update()

    def terminar(self):
        self.arrastre = None
        self.vista.scene().historial.registrar("Transform selection")
        self.vista.viewport().update()

    def puntos(self):
        centro, ancho, alto, angulo = self.actual
        mapa = self.vista.viewportTransform()
        cx = mapa.map(centro)
        rotar = giro(angulo)
        w, h = ancho * mapa.m11()/2, alto * mapa.m11()/2
        return [cx + rotar.map(QPointF(x, y)) for x, y in (
            (-w, -h), (w, -h), (w, h), (-w, h), (0, -h-30), (0, -h))]

    def pintar(self, pintor):
        if not self.base or self.vista.scene().arrastre_seleccion:
            return
        puntos = self.puntos()
        pintor.save()
        pintor.resetTransform()
        pintor.setPen(QPen(QColor("#2563eb"), 1.5, Qt.PenStyle.DashLine))
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawPolygon(QPolygonF(puntos[:4]))
        pintor.setPen(QPen(QColor("#1d4ed8"), 1.5))
        pintor.drawLine(puntos[4], puntos[5])
        pintor.setBrush(QColor("white"))
        for punto in puntos[:4]:
            pintor.drawRect(QRectF(punto.x()-4, punto.y()-4, 8, 8))
        pintor.setBrush(QColor("#2563eb"))
        pintor.drawEllipse(puntos[4], 5.5, 5.5)
        pintor.restore()

    def pulsar(self, evento):
        if not self.base or evento.button() != Qt.MouseButton.LeftButton:
            return False
        puntos = self.puntos()
        distancia, i = min((QLineF(evento.position(), p).length(), i) for i, p in enumerate(puntos[:5]))
        if distancia > 8:
            return False
        inversa = self.vista.viewportTransform().inverted()[0]
        self.arrastre = i, inversa.map(puntos[(i+2)%4]), puntos[i] - evento.position()
        return True

    def mover(self, evento):
        i, ancla, margen = self.arrastre
        punto = self.vista.viewportTransform().inverted()[0].map(evento.position()+margen)
        centro, w, h, angulo = self.base.valores()
        shift = evento.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if i == 4:
            angulo = direccion(punto-centro) + 90
            if shift:
                angulo = round(angulo/15)*15
            if angulo > 180:
                angulo -= 360
        else:
            local = giro(-angulo).map(punto-ancla)
            sx, sy = (-1 if i in (0, 3) else 1), (-1 if i < 2 else 1)
            ancho = max(0.1, sx*local.x()) if w > 1e-7 else 0
            alto = max(0.1, sy*local.y()) if h > 1e-7 else 0
            if shift and w > 1e-7 and h > 1e-7:
                escala = max(0.1/min(w,h), (ancho*w + alto*h)/(w*w + h*h))
                ancho, alto = w*escala, h*escala
            w, h = ancho, alto
            centro = ancla + giro(angulo).map(QPointF(sx*w/2, sy*h/2))
        if not self.base.aplicar(centro, w, h, angulo):
            return
        self.mostrar(centro, w, h, angulo)
        self.vista.viewport().update()
