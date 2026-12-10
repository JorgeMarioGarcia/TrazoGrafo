from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QVBoxLayout,
)

from galeria import miniatura
from idioma import tr
from operaciones import BINARIAS, CONTRACCION, OPERACIONES, operar, topologia
from red import Red, arcos_de


class DialogoOperaciones(QDialog):
    def __init__(self, editor):
        super().__init__(editor.ventana)
        self.setWindowTitle("Graph Operations")
        self.documentos = editor.area.subWindowList()
        self.redes = {}
        layout = QVBoxLayout(self)
        columnas = QHBoxLayout()
        layout.addLayout(columnas)
        self.form = QFormLayout()
        columnas.addLayout(self.form)
        self.operacion = QComboBox()
        for nombre in OPERACIONES:
            self.operacion.addItem(nombre, nombre)
        self.form.addRow("Operation", self.operacion)
        self.g, self.h, self.arista = QComboBox(), QComboBox(), QComboBox()
        for campo, texto in ((self.g, "Graph G"), (self.h, "Graph H")):
            for i, doc in enumerate(self.documentos, 1):
                campo.addItem(f"{i} · {doc.windowTitle()}")
            campo.setMaximumWidth(235)
            self.form.addRow(texto, campo)
        self.g.setCurrentIndex(self.documentos.index(editor.area.currentSubWindow()))
        self.h.setCurrentIndex((self.g.currentIndex()+1) % len(self.documentos))
        self.form.addRow("Edge", self.arista)
        self.simple = QCheckBox("Use simple undirected graphs")
        self.simple.setToolTip("Ignore directions, remove loops and merge parallel edges on copies.")
        self.form.addRow(self.simple)
        self.descripcion = QLabel()
        self.aviso = QLabel()
        for etiqueta in (self.descripcion, self.aviso):
            etiqueta.setWordWrap(True)
            etiqueta.setFixedWidth(310)
            self.form.addRow(etiqueta)
        self.imagen = QLabel()
        self.imagen.setFixedSize(320, 255)
        self.imagen.setWordWrap(True)
        columnas.addWidget(self.imagen)
        self.resumen = QLabel()
        layout.addWidget(self.resumen)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.crear = botones.addButton("Create result", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.g.currentIndexChanged.connect(self.cargar_aristas)
        self.simple.toggled.connect(self.cargar_aristas)
        self.operacion.currentIndexChanged.connect(self.actualizar)
        self.h.currentIndexChanged.connect(self.actualizar)
        self.arista.currentIndexChanged.connect(self.actualizar)
        self.cargar_aristas()

    def red(self, campo):
        i = campo.currentIndex()
        if i not in self.redes:
            self.redes[i] = Red(self.documentos[i].widget().scene())
        return self.redes[i]

    def cargar_aristas(self):
        red = self.red(self.g)
        with QSignalBlocker(self.arista):
            self.arista.clear()
            vistas = {}
            for item in red.aristas:
                for a, b, dirigida in arcos_de(item):
                    if a == b:
                        continue
                    if self.simple.isChecked() or not dirigida:
                        a, b = sorted((a, b))
                        dirigida = False
                    if (a, b) not in vistas:
                        vistas[a, b] = self.arista.count()
                        self.arista.addItem(f"v{a} {'→' if dirigida else '—'} v{b}", (a, b))
                    if item.isSelected():
                        self.arista.setCurrentIndex(vistas[a, b])
        self.actualizar()

    def actualizar(self):
        nombre = self.operacion.currentData()
        self.form.setRowVisible(self.h, nombre in BINARIAS)
        self.form.setRowVisible(self.arista, nombre == CONTRACCION)
        self.descripcion.setText(tr(OPERACIONES[nombre]))
        simple = self.simple.isChecked()
        self.aviso.setText((tr("Directions, loops and duplicate edges are removed on copies.") + " " if simple else "") +
                           tr("Labels use vertex IDs. Weights, styles and drawing objects are omitted."))
        self.datos = None
        try:
            g = topologia(self.red(self.g), simple)
            h = topologia(self.red(self.h), simple) if nombre in BINARIAS else None
            self.datos = operar(nombre, g, h, self.arista.currentData())
        except ValueError as error:
            self.imagen.setText(str(error))
            self.resumen.clear()
            self.crear.setEnabled(False)
            return
        puntos, enlaces, _, dirigida = self.datos
        if puntos:
            self.imagen.setPixmap(miniatura((puntos, enlaces), 320, 255, dirigida))
        else:
            self.imagen.setText("Empty result")
        tipo = "arcs" if dirigida else "edges"
        self.resumen.setText(f"<b>{len(puntos)}</b> {tr('vertices')} · <b>{len(enlaces)}</b> {tr(tipo)}")
        self.crear.setEnabled(True)
        self.titulo = nombre + " · " + self.documentos[self.g.currentIndex()].windowTitle()
        if nombre in BINARIAS:
            self.titulo += " / " + self.documentos[self.h.currentIndex()].windowTitle()
