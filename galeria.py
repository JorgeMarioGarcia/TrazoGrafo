from math import hypot

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QListView,
    QListWidget, QListWidgetItem, QSpinBox, QVBoxLayout,
)

from idioma import tr
from biblioteca import DESCRIPCIONES, PARAMETROS, especial


def miniatura(datos, ancho, alto, dirigida=False):
    puntos, enlaces = datos
    imagen = QPixmap(ancho, alto)
    imagen.fill(QColor("#f5f8fe"))
    x = [p.x() for p in puntos]
    y = [p.y() for p in puntos]
    centro = QPointF((min(x)+max(x))/2, (min(y)+max(y))/2)
    escala = min((ancho-22)/max(1, max(x)-min(x)), (alto-18)/max(1, max(y)-min(y)))
    posiciones = [(p-centro)*escala + QPointF(ancho/2, alto/2) for p in puntos]
    radio = min(7 if alto > 100 else 3, max(1.3, 17 * escala))
    with QPainter(imagen) as pintor:
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(QPen(QColor("#637b9d" if len(enlaces) < 100 else "#55637b9d"), 1.4 if alto > 100 else 1))
        for a, b in enlaces:
            pintor.drawLine(posiciones[a], posiciones[b])
            if dirigida:
                delta = posiciones[b] - posiciones[a]
                largo = hypot(delta.x(), delta.y())
                if largo > 2*radio + 8:
                    eje = delta / largo
                    punta = posiciones[b] - eje * (radio + 1)
                    lado = QPointF(-eje.y(), eje.x()) * 3
                    pintor.drawLine(punta, punta - eje*6 + lado)
                    pintor.drawLine(punta, punta - eje*6 - lado)
        pintor.setPen(QPen(QColor("#1d4ed8"), 1.3))
        pintor.setBrush(QColor("#dbeafe"))
        for punto in posiciones:
            pintor.drawEllipse(punto, radio, radio)
    return imagen


class Galeria(QDialog):
    def __init__(self, padre):
        super().__init__(padre)
        self.setWindowTitle("Special Graph Library")
        layout = QVBoxLayout(self)
        columnas = QHBoxLayout()
        layout.addLayout(columnas)
        self.lista = QListWidget()
        self.lista.setViewMode(QListView.ViewMode.IconMode)
        self.lista.setMovement(QListView.Movement.Static)
        self.lista.setResizeMode(QListView.ResizeMode.Adjust)
        self.lista.setGridSize(QSize(125, 94))
        self.lista.setIconSize(QSize(108, 66))
        self.lista.setMinimumWidth(399)
        self.lista.setMinimumHeight(340)
        columnas.addWidget(self.lista, 1)
        for nombre, descripcion in DESCRIPCIONES.items():
            item = QListWidgetItem(QIcon(miniatura(especial(nombre), 108, 66)), tr(nombre))
            item.setToolTip(tr(descripcion))
            self.lista.addItem(item)
        panel = QVBoxLayout()
        columnas.addLayout(panel)
        self.titulo = QLabel()
        self.imagen = QLabel()
        self.imagen.setFixedSize(314, 218)
        self.resumen = QLabel()
        self.descripcion = QLabel()
        for widget in (self.titulo, self.imagen, self.resumen, self.descripcion):
            widget.setWordWrap(True)
            widget.setFixedWidth(314)
            panel.addWidget(widget)
        self.formulario = QFormLayout()
        panel.addLayout(self.formulario)
        self.n, self.k = QSpinBox(), QSpinBox()
        self.k.setRange(1, 50)
        self.k.setValue(2)
        self.etiqueta = QLabel()
        self.formulario.addRow(self.etiqueta, self.n)
        self.formulario.addRow("Subset size (k)", self.k)
        panel.addStretch()
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.crear = botones.addButton("Create graph", QDialogButtonBox.ButtonRole.AcceptRole)
        self.crear.setDefault(True)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.lista.currentRowChanged.connect(lambda i: self.seleccionar(list(DESCRIPCIONES)[i]))
        self.lista.itemDoubleClicked.connect(lambda: self.crear.click())
        self.n.valueChanged.connect(self.actualizar)
        self.k.valueChanged.connect(self.actualizar)
        self.lista.setCurrentRow(0)
        self.resize(750, 544)

    def seleccionar(self, nombre):
        self.nombre = nombre
        self.descripcion.setText(tr(DESCRIPCIONES[nombre]))
        self.formulario.setRowVisible(self.n, nombre in PARAMETROS)
        self.formulario.setRowVisible(self.k, nombre == "Kneser")
        if nombre in PARAMETROS:
            texto, minimo, maximo, valor = PARAMETROS[nombre]
            self.etiqueta.setText(tr(texto))
            self.n.setRange(minimo, maximo)
            self.n.setValue(valor)
            if nombre == "Kneser":
                self.k.setValue(2)
        self.actualizar()

    def actualizar(self):
        n, k = self.n.value(), self.k.value()
        self.documento = tr(self.nombre)
        if self.nombre in PARAMETROS:
            self.documento += f" ({n}, {k})" if self.nombre == "Kneser" else f" ({n})"
        self.titulo.setText(f"<h2>{self.documento}</h2>")
        try:
            self.datos = especial(self.nombre, n, k)
        except ValueError as error:
            self.datos = None
            self.imagen.setText(str(error))
            self.resumen.clear()
            self.crear.setEnabled(False)
            return
        puntos, enlaces = self.datos
        self.imagen.setPixmap(miniatura(self.datos, 314, 218))
        self.resumen.setText(f"<b>{len(puntos)}</b> {tr('vertices')}   ·   <b>{len(enlaces)}</b> {tr('edges')}")
        self.crear.setEnabled(True)
