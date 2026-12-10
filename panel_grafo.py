import json
from pathlib import Path
import sys

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtWidgets import (
    QDockWidget, QFormLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from metricas import resumen
from idioma import tr
from red import Red


class PanelGrafo(QDockWidget):
    def __init__(self, editor):
        super().__init__("Graph Properties", editor.ventana)
        self.editor = editor
        self.clave = None
        self.proceso = None
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        pagina = QWidget()
        scroll.setWidget(pagina)
        self.setWidget(scroll)
        layout = QVBoxLayout(pagina)
        self.valores = {}
        for titulo, campos in (
            ("Structure", ("Order", "Size", "Maximum degree", "Minimum degree")),
            ("Classification", ("Connected", "Bipartite", "Regular", "Planar")),
            ("Distances and coloring", ("Diameter", "Radius", "Chromatic number")),
        ):
            layout.addWidget(QLabel(f"<b>{titulo}</b>"))
            form = QFormLayout()
            layout.addLayout(form)
            for campo in campos:
                valor = QLabel("—")
                valor.setAlignment(Qt.AlignmentFlag.AlignRight)
                valor.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                form.addRow(campo, valor)
                self.valores[campo] = valor
            if titulo == "Structure":
                layout.addWidget(QLabel("Degree sequence"))
                self.secuencia = QPlainTextEdit()
                self.secuencia.setReadOnly(True)
                self.secuencia.setFixedHeight(64)
                layout.addWidget(self.secuencia)
        self.boton = QPushButton("Calculate remaining properties")
        self.boton.clicked.connect(self.calcular)
        layout.addWidget(self.boton)
        self.nota = QLabel()
        self.nota.setWordWrap(True)
        layout.addWidget(self.nota)
        layout.addStretch()
        self.timer = QTimer(self, singleShot=True, interval=180)
        self.timer.timeout.connect(self.calcular)
        self.visibilityChanged.connect(self.actualizar)

    def mostrar(self, datos):
        for campo, valor in self.valores.items():
            dato = datos.get(campo, "—")
            if isinstance(dato, bool):
                dato = "Yes" if dato else "No"
            valor.setText(tr(str(dato)))
        self.secuencia.setPlainText(datos.get("Degree sequence", ""))

    def cancelar(self):
        self.timer.stop()
        if self.proceso is not None:
            proceso, self.proceso = self.proceso, None
            proceso.kill()
            proceso.waitForFinished(100)
            proceso.deleteLater()

    def actualizar(self):
        escena = self.editor.escena
        if not self.isVisible() or escena is None or not isValid(escena):
            self.cancelar()
            self.clave = None
            self.mostrar({})
            self.nota.setText(tr("Open or create a graph."))
            self.boton.hide()
            return
        red = Red(escena)
        vertices = list(red.nodos)
        enlaces = sorted((min(a, b), max(a, b)) for _, a, b, _ in red.columnas)
        clave = (vertices, enlaces)
        if clave == self.clave:
            return
        self.cancelar()
        self.clave = clave
        self.datos = resumen(vertices, enlaces)
        self.mostrar(self.datos)
        self.nota.setText(tr("Directions and weights are ignored. Two-headed edges count twice. "
                          "Distances require a connected graph." if vertices else "Add a vertex to begin."))
        self.boton.setVisible(bool(vertices))
        self.boton.setText(tr("Calculate remaining properties"))
        if vertices and len(vertices) <= 100 and len(enlaces) <= 500:
            self.timer.start()

    def calcular(self):
        self.timer.stop()
        if not self.clave or self.proceso is not None:
            return
        self.boton.hide()
        self.mostrar({**{k: "…" for k in ("Planar", "Diameter", "Radius", "Chromatic number")},
                      **self.datos})
        proceso = self.proceso = QProcess(self)

        def terminar():
            if self.proceso is not proceso:
                return
            self.proceso = None
            proceso.deleteLater()
            try:
                resultado = json.loads(bytes(proceso.readAllStandardOutput()))
            except ValueError:
                self.mostrar(self.datos)
                self.boton.setText("Calculation failed · Retry")
                self.boton.show()
                return
            self.mostrar({**self.datos, **resultado})

        proceso.finished.connect(terminar)
        proceso.errorOccurred.connect(terminar)
        proceso.start(sys.executable, [str(Path(__file__).with_name("metricas.py"))])
        proceso.write(json.dumps([*self.clave, "Chromatic number" not in self.datos]).encode())
        proceso.closeWriteChannel()
