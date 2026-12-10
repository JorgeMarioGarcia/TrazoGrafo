import json
from pathlib import Path
import sys

from PySide6.QtCore import QProcess
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout,
)

from archivos_grafo import guardar_bytes
from exportar_tikz import elegir_destino_tikz, generar_tikz
from formatos_latex import beamer, documento, figura, tabla
from metricas import resumen
from idioma import tr
from red import Red
from vista_latex import VistaLatex


class DialogoLatex(QDialog):
    def __init__(self, padre, escena, recorrido=None, reproductor=None, informe=None):
        super().__init__(padre)
        self.setWindowTitle("LaTeX · Algorithm result" if recorrido is not None else "LaTeX export")
        self.resize(780, 560)
        self.escena = escena
        self.tikz = generar_tikz(escena, recorrido)
        self.reproductor = reproductor
        self.informe = informe
        self.presentacion = self.tabla = None
        layout = QVBoxLayout(self)
        self.form = QFormLayout()
        layout.addLayout(self.form)
        self.formato = QComboBox()
        self.formato.addItems(["TikZ fragment", "Standalone document", "Figure with caption", "Graph properties table"])
        if informe is not None:
            self.formato.addItem(tr("Laboratory report"))
            self.formato.setCurrentIndex(4)
        elif reproductor is not None:
            self.formato.addItem("Beamer animation")
            self.formato.setCurrentIndex(4)
        self.titulo = QLineEdit("Graph")
        self.clave = QLineEdit("fig:grafo")
        for nombre, campo in (("Format", self.formato), ("Caption", self.titulo), ("Label", self.clave)):
            self.form.addRow(nombre, campo)
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.texto.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.acciones = []
        for nombre, funcion in (("Compile preview", self.previsualizar), ("Copy code", self.copiar),
                                ("Save as .tex…", self.guardar)):
            boton = botones.addButton(nombre, QDialogButtonBox.ButtonRole.ActionRole)
            boton.clicked.connect(funcion)
            self.acciones.append(boton)
        botones.rejected.connect(self.reject)
        for widget in (self.texto, self.aviso, botones):
            layout.addWidget(widget)
        self.proceso = QProcess(self)
        self.proceso.finished.connect(self.terminar_tabla)
        self.proceso.errorOccurred.connect(self.error_tabla)
        self.finished.connect(self.proceso.kill)
        self.formato.currentIndexChanged.connect(self.actualizar)
        self.titulo.textChanged.connect(self.actualizar)
        self.clave.textChanged.connect(self.actualizar)
        self.actualizar()

    def actualizar(self):
        i = self.formato.currentIndex()
        self.form.setRowVisible(self.titulo, i == 2)
        self.form.setRowVisible(self.clave, i == 2)
        codigo = ""
        self.aviso.setText(tr("Keep the TrazoGrafo comments to reopen the editable graph. Preview trusted graphs only."))
        if i == 0:
            codigo = self.tikz
        elif i == 1:
            codigo = documento(self.tikz)
        elif i == 2:
            codigo = figura(self.tikz, self.titulo.text(), self.clave.text())
        elif i == 3:
            if self.tabla is None:
                self.calcular_tabla()
            codigo = self.tabla or ""
            self.aviso.setText(tr("Unweighted, undirected properties." if codigo else "Calculating graph properties…"))
        elif i == 4 and self.informe is not None:
            codigo = self.informe
            self.aviso.setText(tr("Unweighted analysis · numbers identify the original vertices."))
        elif i == 4:
            try:
                if self.presentacion is None:
                    self.presentacion = beamer(self.reproductor)
                codigo = self.presentacion
            except ValueError as error:
                self.aviso.setText(str(error))
        self.texto.setPlainText(codigo)
        for boton in self.acciones:
            boton.setEnabled(bool(codigo))

    def calcular_tabla(self):
        if self.proceso.state() != QProcess.ProcessState.NotRunning:
            return
        red = Red(self.escena)
        vertices = list(red.nodos)
        enlaces = [(a, b) for _, a, b, _ in red.columnas]
        self.datos = resumen(vertices, enlaces)
        if not vertices:
            self.tabla = tabla(self.datos)
            return
        self.proceso.start(sys.executable, [str(Path(__file__).with_name("metricas.py"))])
        self.proceso.write(json.dumps([vertices, enlaces, "Chromatic number" not in self.datos]).encode())
        self.proceso.closeWriteChannel()

    def error_tabla(self):
        if self.formato.currentIndex() == 3:
            self.aviso.setText(tr("Could not compute graph properties."))

    def terminar_tabla(self):
        try:
            self.datos.update(json.loads(bytes(self.proceso.readAllStandardOutput())))
        except ValueError:
            self.error_tabla()
            return
        self.tabla = tabla(self.datos)
        if self.formato.currentIndex() == 3:
            self.actualizar()

    def previsualizar(self):
        codigo = self.texto.toPlainText()
        i = self.formato.currentIndex()
        if i in (0, 3):
            codigo = documento(codigo)
        elif i == 2:
            codigo = documento(codigo, "article")
        dialogo = VistaLatex(self, codigo)
        dialogo.exec()
        dialogo.deleteLater()

    def copiar(self):
        QApplication.clipboard().setText(self.texto.toPlainText())
        self.aviso.setText(tr("LaTeX code copied to the clipboard."))

    def guardar(self):
        elegir_destino_tikz(self, lambda ruta: guardar_bytes(ruta, self.texto.toPlainText().encode()),
                            self.aviso.setText)


class ImportarLatex(QDialog):
    def __init__(self, padre):
        super().__init__(padre)
        self.setWindowTitle("Import TrazoGrafo TikZ")
        self.resize(660, 420)
        layout = QVBoxLayout(self)
        self.texto = QPlainTextEdit()
        self.texto.setPlaceholderText("Paste TrazoGrafo TikZ here or open a .tex file…")
        self.aviso = QLabel("Import restores the embedded project. Manual edits to TikZ commands are ignored.")
        self.aviso.setWordWrap(True)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        abrir = botones.addButton("Open .tex…", QDialogButtonBox.ButtonRole.ActionRole)
        abrir.clicked.connect(self.abrir)
        aceptar = botones.addButton("Import graph", QDialogButtonBox.ButtonRole.AcceptRole)
        aceptar.setEnabled(False)
        self.texto.textChanged.connect(lambda: aceptar.setEnabled(not self.texto.document().isEmpty()))
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        for widget in (self.aviso, self.texto, botones):
            layout.addWidget(widget)

    def abrir(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Import TikZ", "", "LaTeX (*.tex *.tikz);;All files (*)")
        if ruta:
            try:
                self.texto.setPlainText(Path(ruta).read_text(encoding="utf-8"))
            except (OSError, UnicodeError) as error:
                self.aviso.setText(str(error))
