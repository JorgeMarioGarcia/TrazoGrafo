import json
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, QProcess, QTimer, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QGraphicsScene, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QSpinBox, QVBoxLayout,
)

from analisis import ANALISIS, ISO, PLANO, POLINOMIO, ESPECTRO
from aristas import Arista
from cuadricula import VistaGrafo
from dialogo_latex import DialogoLatex
from exportar_tikz import generar_tikz
from formatos_latex import escapar
from idioma import tr
from grafica_lab import GraficaLab
from nodos import Nodo
from operaciones import topologia
from red import Red
from resultados_lab import detalle, evaluar, expresion, marcas


class DibujoLab(VistaGrafo):
    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setInteractive(False)
        self.setMinimumSize(250, 200)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(self.DragMode.ScrollHandDrag)

    def dibujar(self, g, posiciones=None):
        self.limpiar_resaltado()
        escena = self.scene()
        escena.clear()
        self.nodos, self.aristas = {}, {}
        escena.siguiente_numero = max(g, default=0)+1
        for v in g:
            nodo = Nodo(v)
            nodo.cambiar_etiqueta(str(v), "texto")
            nodo.setPos(posiciones[v] if posiciones else g.nodes[v]["pos"])
            escena.addItem(nodo)
            self.nodos[v] = nodo
        for a,b in g.edges:
            a,b = sorted((a,b))
            item = Arista(self.nodos[a], self.nodos[b], [])
            escena.addItem(item)
            self.aristas[a,b] = item
        escena.setSceneRect(escena.itemsBoundingRect().adjusted(-40,-40,40,40))
        self.encuadrar()

    def anotar(self, tipo, datos, g, segundo=False):
        rotulos, enlaces, colores = marcas(tipo, datos, g, segundo)
        self.mostrar_recorrido({self.nodos[v]: t for v,t in rotulos.items()},
                               [self.aristas[tuple(sorted(e))] for e in enlaces],
                               {self.nodos[v]: c for v,c in colores.items()})

    def showEvent(self, evento):
        super().showEvent(evento)
        self.encuadrar()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self.scene() and hasattr(self, "nodos"):
            self.encuadrar()


class Laboratorio(QDialog):
    def __init__(self, editor):
        super().__init__(editor.ventana)
        self.editor = editor
        self.setWindowTitle(tr("Graph theory laboratory"))
        self.resize(950, 680)
        self.documentos = editor.area.subWindowList()
        self.proceso = None
        self.resultado = None
        self.timer = QTimer(self, singleShot=True, interval=30000)
        self.timer.timeout.connect(self.agotado)
        self.finished.connect(self.cancelar)
        layout = QVBoxLayout(self)
        controles = QHBoxLayout()
        layout.addLayout(controles)
        self.opcion = QComboBox()
        for nombre in ANALISIS[1:] + (ISO,):
            self.opcion.addItem(tr(nombre), nombre)
        self.g, self.h = QComboBox(), QComboBox()
        for campo in (self.g, self.h):
            campo.setMinimumWidth(150)
            campo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            for i, doc in enumerate(self.documentos, 1):
                campo.addItem(f"{i} · {doc.windowTitle()}")
        self.g.setCurrentIndex(self.documentos.index(editor.area.currentSubWindow()))
        self.h.setCurrentIndex((self.g.currentIndex()+1) % len(self.documentos))
        self.ejecutar = QPushButton(tr("Analyze"))
        self.ejecutar.setDefault(True)
        self.ejecutar.clicked.connect(self.iniciar)
        for control in (self.opcion, self.g, self.h, self.ejecutar):
            controles.addWidget(control, 1 if control in (self.g,self.h) else 0)
        self.simple = QCheckBox(tr("Use simple undirected graphs"))
        self.simple.setToolTip(tr("Directions, loops and duplicate edges are removed on copies."))
        layout.addWidget(self.simple)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        layout.addWidget(self.aviso)
        vistas = QHBoxLayout()
        layout.addLayout(vistas, 1)
        self.izquierda, self.derecha = DibujoLab(), DibujoLab()
        vistas.addWidget(self.izquierda)
        vistas.addWidget(self.derecha)
        self.grafica = GraficaLab()
        vistas.addWidget(self.grafica)
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setMaximumHeight(135)
        layout.addWidget(self.texto)
        pie = QHBoxLayout()
        layout.addLayout(pie)
        self.k = QSpinBox()
        self.k.setRange(0, 1000000)
        self.k.setPrefix("k = ")
        self.k.setValue(3)
        self.k.valueChanged.connect(self.evaluar)
        self.valor = QLabel()
        self.valor.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.valor.setMaximumWidth(350)
        self.abrir = QPushButton(tr("Open planar drawing"))
        self.abrir.clicked.connect(self.accept)
        self.exportar = QPushButton(tr("LaTeX report…"))
        self.exportar.clicked.connect(self.informe)
        cerrar = QPushButton(tr("Close"))
        cerrar.clicked.connect(self.reject)
        pie.addWidget(self.k)
        pie.addWidget(self.valor)
        pie.addStretch()
        for boton in (self.abrir, self.exportar, cerrar):
            pie.addWidget(boton)
        for combo in (self.opcion, self.g, self.h):
            combo.currentIndexChanged.connect(self.actualizar)
        self.simple.toggled.connect(self.actualizar)
        self.actualizar()

    def cargar(self, campo):
        red = Red(self.documentos[campo.currentIndex()].widget().scene())
        g = topologia(red, self.simple.isChecked())
        if g.is_directed():
            raise ValueError("Select the simple undirected option to ignore directions.")
        return g

    def actualizar(self):
        self.cancelar()
        self.resultado = None
        self.tipo = self.opcion.currentData()
        comparar = self.tipo == ISO
        self.h.setVisible(comparar)
        self.derecha.setVisible(comparar)
        self.grafica.hide()
        self.texto.clear()
        self.exportar.setEnabled(False)
        self.abrir.hide()
        self.k.hide()
        self.valor.clear()
        self.ejecutar.setEnabled(False)
        for vista in (self.izquierda, self.derecha):
            vista.limpiar_resaltado()
            vista.scene().clear()
        try:
            self.base = self.cargar(self.g)
            self.otro = self.cargar(self.h) if comparar else None
            if not self.base:
                raise ValueError("Add vertices before running an analysis.")
            self.izquierda.dibujar(self.base)
            if comparar:
                self.derecha.dibujar(self.otro)
        except ValueError as error:
            self.aviso.setText(tr(str(error)))
            return
        self.aviso.setText(tr("Unweighted analysis · numbers identify the original vertices."))
        self.ejecutar.setEnabled(True)

    def cancelar(self):
        self.timer.stop()
        if self.proceso is not None:
            proceso, self.proceso = self.proceso, None
            proceso.kill()
            proceso.waitForFinished(500)
            proceso.deleteLater()
        self.ejecutar.setText(tr("Analyze"))

    def agotado(self):
        self.cancelar()
        self.aviso.setText(tr("Time limit reached. No conclusion was drawn."))

    def iniciar(self):
        if self.proceso is not None:
            self.cancelar()
            self.aviso.setText(tr("Analysis cancelled."))
            return
        if self.resultado is not None:
            self.actualizar()
        if not self.ejecutar.isEnabled():
            return
        self.ejecutar.setText(tr("Cancel"))
        self.aviso.setText(tr("Computing…"))
        proceso = self.proceso = QProcess(self)
        proceso.finished.connect(lambda: self.terminar(proceso))
        proceso.errorOccurred.connect(lambda: self.terminar(proceso))
        proceso.start(sys.executable, [str(Path(__file__).with_name("analisis.py"))])
        def datos(g):
            return [list(g), list(g.edges)] if g is not None else None
        proceso.write(json.dumps([self.tipo, datos(self.base), datos(self.otro)]).encode())
        proceso.closeWriteChannel()
        self.timer.start()

    def terminar(self, proceso):
        if self.proceso is not proceso:
            return
        self.proceso = None
        self.timer.stop()
        self.ejecutar.setText(tr("Analyze"))
        proceso.deleteLater()
        try:
            r = json.loads(bytes(proceso.readAllStandardOutput()))
        except ValueError:
            self.aviso.setText(tr("Analysis failed. Try a smaller graph."))
            return
        if "error" in r:
            self.aviso.setText(tr(r["error"]))
            return
        self.resultado = r
        if self.tipo == PLANO and r["plano"]:
            self.posiciones = {v: QPointF(85*x, 85*y) for v,x,y in r["posiciones"]}
            self.izquierda.dibujar(self.base, self.posiciones)
            self.abrir.show()
        self.izquierda.anotar(self.tipo, r, self.base)
        if self.tipo == ISO:
            self.derecha.anotar(self.tipo, r, self.otro, True)
        self.aviso.setText(tr(self.tipo) + " · " + tr("Unweighted analysis · numbers identify the original vertices."))
        self.texto.setPlainText(detalle(self.tipo, r))
        if self.tipo in (ESPECTRO, POLINOMIO):
            self.grafica.preparar(self.tipo, r)
            self.grafica.show()
        if self.tipo == POLINOMIO:
            self.k.show()
            self.evaluar()
        self.exportar.setEnabled(True)

    def evaluar(self):
        if self.tipo == POLINOMIO and self.resultado:
            valor = evaluar(self.resultado["coeficientes"], self.k.value())
            self.valor.setText(f"P(G,{self.k.value()}) = {valor}")
            self.valor.setToolTip(self.valor.text())

    def codigo(self):
        lineas = [r"\documentclass{article}", r"\usepackage{tikz,adjustbox,amsmath,amssymb}",
                  r"\begin{document}", r"\section*{" + escapar(tr(self.tipo)) + "}", r"\begin{center}"]
        for vista in ([self.izquierda, self.derecha] if self.tipo == ISO else [self.izquierda]):
            lineas.extend([r"\begin{adjustbox}{max totalsize={0.95\linewidth}{0.31\textheight}}",
                           generar_tikz(vista.scene(), vista.recorrido, editable=False),
                           r"\end{adjustbox}\par\medskip"])
        if self.tipo in (POLINOMIO, ESPECTRO):
            lineas.append(self.grafica.tikz())
        lineas.append(r"\end{center}")
        if self.tipo == POLINOMIO:
            lineas.append("$" + expresion(self.resultado["coeficientes"], True) + "$")
            lineas.append(r"\par $" + self.valor.text() + "$")
        else:
            lineas.extend(escapar(linea) + r"\par" for linea in self.texto.toPlainText().splitlines())
        lineas.append(r"\end{document}")
        return "\n".join(lineas)

    def informe(self):
        dialogo = DialogoLatex(self, self.izquierda.scene(), self.izquierda.recorrido, informe=self.codigo())
        dialogo.exec()
        dialogo.deleteLater()

    def crear_plano(self):
        indices = {v:i for i,v in enumerate(self.base)}
        self.editor.herramientas.crear_generado(tr("Planar drawing"),
            [self.posiciones[v] for v in self.base], [(indices[a],indices[b]) for a,b in self.base.edges],
            list(map(str, self.base)))
