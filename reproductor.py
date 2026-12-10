from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDockWidget, QWidget, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

from algoritmos import CODIGO
from idioma import tr
from exportar_tikz import mostrar_tikz
from shiboken6 import isValid


class Reproductor(QDockWidget):
    def __init__(self, ventana, vista, red, nombre, pasos):
        super().__init__(ventana)
        self.setWindowTitle(nombre)
        self.vista, self.red, self.pasos = vista, red, pasos
        self.indice = -1
        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.avanzar)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        pagina = QWidget()
        self.setWidget(pagina)
        contenido = QVBoxLayout(pagina)
        self.titulo = QLabel()
        contenido.addWidget(self.titulo)
        self.codigo = []
        for linea in CODIGO[nombre]:
            etiqueta = QLabel(linea)
            etiqueta.setWordWrap(True)
            self.codigo.append(etiqueta)
            contenido.addWidget(etiqueta)
        self.detalle = QPlainTextEdit()
        self.detalle.setReadOnly(True)
        self.detalle.setFixedHeight(95)
        contenido.addWidget(self.detalle)
        controles = QHBoxLayout()
        contenido.addLayout(controles)
        self.anterior = QPushButton("Previous")
        self.play = QPushButton("Play")
        self.siguiente = QPushButton("Next")
        self.velocidad = QComboBox()
        for factor in (0.5, 1, 2, 4):
            self.velocidad.addItem(f"{factor}×", int(1000 / factor))
        self.velocidad.setCurrentIndex(1)
        self.velocidad.currentIndexChanged.connect(lambda: self.timer.setInterval(self.velocidad.currentData()))
        for widget in (self.anterior, self.play, self.siguiente, self.velocidad):
            if isinstance(widget, QPushButton):
                widget.setAutoDefault(False)
            controles.addWidget(widget)
        self.anterior.clicked.connect(lambda: self.manual(self.indice - 1))
        self.siguiente.clicked.connect(lambda: self.manual(self.indice + 1))
        self.play.clicked.connect(self.reproducir)
        pie = QHBoxLayout()
        contenido.addLayout(pie)
        final = QPushButton("Result")
        final.clicked.connect(lambda: self.manual(len(pasos) - 1))
        cerrar = QPushButton("Close")
        cerrar.clicked.connect(self.close)
        pie.addWidget(final)
        pie.addWidget(cerrar)
        self.exportar = QPushButton("Export final result to TikZ…")
        self.exportar.clicked.connect(self.exportar_resultado)
        contenido.addWidget(self.exportar)
        animacion = QPushButton("Export animation to Beamer…")
        animacion.clicked.connect(self.exportar_beamer)
        contenido.addWidget(animacion)
        contenido.addStretch()
        vista.destroyed.connect(self.close)
        vista.reproductor = self
        vista.resultado = self.recorrido(len(pasos) - 1)
        self.mostrar(0)

    def exportar_beamer(self):
        self.pausa()
        mostrar_tikz(self, self.vista.scene(), self.vista.resultado, self)

    def exportar_resultado(self):
        self.pausa()
        mostrar_tikz(self, self.vista.scene(), self.vista.resultado)

    def closeEvent(self, evento):
        self.timer.stop()
        if isValid(self.vista) and self.vista.reproductor is self:
            self.vista.reproductor = None
            if self.vista.resultado is not None:
                self.vista.mostrar_recorrido(*self.vista.resultado)
                self.parentWidget().statusBar().showMessage(self.pasos[-1].texto.replace("\n", " "), 7000)
        super().closeEvent(evento)

    def pausa(self):
        self.timer.stop()
        self.play.setText(tr("Play"))

    def manual(self, indice):
        self.pausa()
        self.mostrar(indice)

    def avanzar(self):
        self.mostrar(self.indice + 1)

    def reproducir(self):
        if self.timer.isActive():
            self.pausa()
            return
        if self.indice == len(self.pasos) - 1:
            self.mostrar(0)
        self.play.setText(tr("Pause"))
        self.timer.start()

    def mostrar(self, indice):
        self.indice = indice
        final = indice == len(self.pasos) - 1
        if final:
            self.pausa()
            self.play.setText(tr("Replay"))
        self.anterior.setEnabled(indice > 0)
        self.siguiente.setEnabled(not final)
        self.play.setEnabled(len(self.pasos) > 1)
        titulo = tr("Result") if final else f"{tr('Step')} {indice+1} {tr('of')} {len(self.pasos)-1}"
        self.titulo.setText(f"<b>{titulo}</b>")
        for i, linea in enumerate(self.codigo):
            activo = i == (2 if final else 0 if indice == 0 else 1)
            linea.setStyleSheet("padding: 5px; border-radius: 4px;" + (
                "background: #ffe5ea; color: #991b35; font-weight: bold;" if activo else ""))
        self.detalle.setPlainText(self.pasos[indice].texto)
        self.vista.mostrar_recorrido(*self.recorrido(indice))

    def recorrido(self, indice):
        nodos, aristas, colores = [], [], {}
        inicio = indice
        while inicio and not self.pasos[inicio].reemplazar:
            inicio -= 1
        for paso in self.pasos[inicio:indice+1]:
            nodos.extend(self.red.nodos[n] for n in paso.nodos)
            aristas.extend(paso.aristas)
            if paso.color is not None:
                colores[self.red.nodos[paso.nodos[0]]] = paso.color
        return nodos, aristas, colores
