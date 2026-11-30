import sys
from itertools import count
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QObject, QPointF, QRectF, QSize, Qt, Signal, Slot
from PySide6.QtGui import (
    QActionGroup, QIcon, QKeySequence, QPainter, QPen, QPixmap, QPolygonF, QShortcut, QTransform,
)
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QLabel,
    QMdiArea,
    QMdiSubWindow,
    QStackedWidget,
    QStyle,
)
from shiboken6 import isValid

from adornos import LineaLibre, PanelLinea, PanelTexto, TextoLibre
from aristas import Arista, PanelAristas
from exportar_tikz import exportar_tikz
from nodos import Nodo, PanelNodos


class EscenaGrafo(QGraphicsScene):
    mensaje = Signal(str)
    trazado_cambiado = Signal()
    elegir_destino = "Elige el destino o repite el nodo para crear un lazo."
    elegir_fin_linea = "Haz clic en el punto final del trazo."

    instrucciones = {
        "seleccionar": "Arrastra los elementos para ajustarlos. Doble clic para crear un nodo.",
        "nodo": "Haz clic en un espacio vacio para crear un nodo.",
        "arista": "Haz clic en dos nodos para conectarlos o dos veces en uno para crear un lazo.",
        "texto": "Haz clic donde quieras colocar el texto.",
        "linea": "Haz clic en el punto inicial de la recta.",
        "flecha": "Haz clic en el punto inicial de la flecha.",
    }

    def __init__(self, parent=None):
        super().__init__(QRectF(-800, -500, 1600, 1000), parent)
        self.siguiente_numero = 1
        self.modo = "seleccionar"
        self.origen = None
        self.inicio_linea = None
        self.aristas_por_par = {}

    def cambiar_modo(self, modo):
        self.modo = modo
        self.origen = None
        self.inicio_linea = None
        self.clearSelection()
        self.mensaje.emit(self.instrucciones[modo])

    def instruccion_actual(self):
        if self.inicio_linea is not None:
            return self.elegir_fin_linea
        return self.elegir_destino if self.origen is not None else self.instrucciones[self.modo]

    def agregar_nodo(self, posicion):
        nodo = Nodo(self.siguiente_numero)
        nodo.setPos(posicion)
        self.addItem(nodo)
        self.siguiente_numero += 1

    def conectar(self, nodo):
        if nodo is None:
            self.cambiar_modo("arista")
            return

        if self.origen is None:
            self.origen = nodo
            nodo.setSelected(True)
            self.mensaje.emit(self.elegir_destino)
            return

        origen, destino = sorted((self.origen, nodo), key=lambda item: item.numero)
        clave = (origen.numero, destino.numero)
        paralelas = self.aristas_por_par.setdefault(clave, [])
        arista = Arista(origen, destino, paralelas, invertida=self.origen is not origen)
        self.addItem(arista)
        paralelas.append(arista)
        origen.aristas.append(arista)
        if not arista.es_lazo:
            destino.aristas.append(arista)
        self.cambiar_modo("arista")

    def agregar_texto(self, posicion):
        texto = TextoLibre(posicion)
        self.addItem(texto)
        self.cambiar_modo("seleccionar")
        texto.setSelected(True)

    def marcar_linea(self, posicion):
        if self.inicio_linea is None:
            self.inicio_linea = posicion
            self.mensaje.emit(self.elegir_fin_linea)
        elif (posicion - self.inicio_linea).manhattanLength() >= 2:
            self.addItem(LineaLibre(self.inicio_linea, posicion, self.modo == "flecha"))
            self.inicio_linea = None
            self.mensaje.emit(self.instrucciones[self.modo])

    @Slot()
    def borrar_seleccion(self):
        if self.modo != "seleccionar":
            return

        seleccion = self.selectedItems()
        nodos = [item for item in seleccion if isinstance(item, Nodo)]
        aristas = {item for item in seleccion if isinstance(item, Arista)}
        adornos = [item for item in seleccion if isinstance(item, (LineaLibre, TextoLibre))]
        for nodo in nodos:
            aristas.update(nodo.aristas)
        if not nodos and not aristas and not adornos:
            return

        self.clearSelection()
        pares_modificados = set()
        for arista in aristas:
            clave = (arista.origen.numero, arista.destino.numero)
            pares_modificados.add(clave)
            arista.paralelas.remove(arista)
            arista.origen.aristas.remove(arista)
            if not arista.es_lazo:
                arista.destino.aristas.remove(arista)
            self.removeItem(arista)

        for clave in pares_modificados:
            paralelas = self.aristas_por_par[clave]
            if paralelas:
                paralelas[0].distribuir_rectas()
            else:
                del self.aristas_por_par[clave]

        for item in nodos + adornos:
            self.removeItem(item)
        self.mensaje.emit("Selecci\u00f3n borrada.")

    def mousePressEvent(self, evento):
        if self.modo == "seleccionar" or evento.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(evento)
            return

        posicion = evento.scenePos()
        if self.modo == "nodo":
            if self.itemAt(posicion, QTransform()) is None:
                self.agregar_nodo(posicion)
        elif self.modo == "arista":
            self.conectar(self.nodo_en(posicion))
        elif self.modo == "texto":
            self.agregar_texto(posicion)
        else:
            self.marcar_linea(posicion)

        evento.accept()

    def nodo_en(self, posicion):
        for elemento in self.items(posicion):
            if isinstance(elemento, QGraphicsSimpleTextItem):
                elemento = elemento.parentItem()
            if isinstance(elemento, Nodo):
                return elemento
        return None

    def mouseDoubleClickEvent(self, evento):
        if self.modo != "seleccionar":
            self.mousePressEvent(evento)
            return

        posicion = evento.scenePos()
        if (
            evento.button() == Qt.MouseButton.LeftButton
            and self.itemAt(posicion, QTransform()) is None
        ):
            self.agregar_nodo(posicion)
            evento.accept()
            return

        super().mouseDoubleClickEvent(evento)


class PanelPropiedades(QDockWidget):
    def __init__(self, parent):
        super().__init__("Propiedades", parent)
        self.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.setMinimumWidth(230)

        self.paginas = QStackedWidget(self)
        self.aviso = QLabel("Selecciona un elemento del dibujo.")
        self.aviso.setContentsMargins(12, 12, 12, 0)
        self.aviso.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.panel_nodos = PanelNodos()
        self.panel_aristas = PanelAristas()
        self.panel_texto = PanelTexto()
        self.panel_linea = PanelLinea()
        self.paneles = (
            (Nodo, self.panel_nodos, "Propiedades del nodo"),
            (Arista, self.panel_aristas, "Propiedades de la arista"),
            (TextoLibre, self.panel_texto, "Propiedades del texto"),
            (LineaLibre, self.panel_linea, "Propiedades del trazo"),
        )
        self.paginas.addWidget(self.aviso)
        for _, panel, _ in self.paneles:
            self.paginas.addWidget(panel)
        self.setWidget(self.paginas)

    def mostrar_elemento(self, elemento):
        titulo = "Propiedades"
        pagina = self.aviso
        for tipo, panel, nombre in self.paneles:
            seleccionado = elemento if isinstance(elemento, tipo) else None
            panel.mostrar(seleccionado)
            if seleccionado is not None:
                titulo, pagina = nombre, panel
        self.setWindowTitle(titulo)
        self.paginas.setCurrentWidget(pagina)


def icono_herramienta(modo, color):
    imagen = QPixmap(22, 22)
    imagen.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(QPen(color, 1.8))

    if modo == "seleccionar":
        pintor.setBrush(color)
        pintor.setPen(Qt.PenStyle.NoPen)
        puntos = [(4, 3), (4, 18), (8, 14), (12, 20), (14, 18), (10, 12), (17, 12)]
        pintor.drawPolygon(QPolygonF([QPointF(x, y) for x, y in puntos]))
    elif modo == "nodo":
        pintor.drawEllipse(QPointF(11, 11), 6.5, 6.5)
    elif modo == "arista":
        pintor.drawLine(QPointF(6, 15), QPointF(16, 7))
        pintor.setBrush(color)
        pintor.drawEllipse(QPointF(4, 17), 2.2, 2.2)
        pintor.drawEllipse(QPointF(18, 5), 2.2, 2.2)
    elif modo == "texto":
        pintor.drawLine(QPointF(4, 5), QPointF(18, 5))
        pintor.drawLine(QPointF(11, 5), QPointF(11, 18))
    else:
        pintor.drawLine(QPointF(4, 17), QPointF(18, 5))
        if modo == "flecha":
            pintor.drawLine(QPointF(18, 5), QPointF(11, 6))
            pintor.drawLine(QPointF(18, 5), QPointF(17, 12))

    pintor.end()
    return QIcon(imagen)


class EditorGrafos(QObject):
    def __init__(self, ventana, area):
        super().__init__(ventana)
        self.ventana = ventana
        self.area = area
        self.estado = ventana.statusBar()
        self.numeros = count(1)
        self.escena = None
        self.acciones_ventanas = []

        self.area.setOption(QMdiArea.AreaOption.DontMaximizeSubWindowOnActivation)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.panel = PanelPropiedades(ventana)
        ventana.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.panel)

        self.barra = ventana.addToolBar("Herramientas del grafo")
        self.barra.setMovable(False)
        self.barra.setIconSize(QSize(22, 22))
        self.barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.crear_menus()

        self.area.subWindowActivated.connect(self.activar_grafo)
        self.activar_grafo(None)

    def icono(self, tema, alternativo):
        return QIcon.fromTheme(tema, self.ventana.style().standardIcon(alternativo))

    def crear_menus(self):
        barra_menu = self.ventana.menuBar()
        archivo = barra_menu.addMenu("&Archivo")
        edicion = barra_menu.addMenu("&Edici\u00f3n")
        dibujo = barra_menu.addMenu("&Dibujo")
        self.menu_ventana = barra_menu.addMenu("&Ventana")

        pixmap = QStyle.StandardPixmap
        self.icono_documento = self.icono("document-new", pixmap.SP_FileIcon)
        nuevo = archivo.addAction(self.icono_documento, "Nuevo")
        nuevo.setShortcut(QKeySequence(QKeySequence.StandardKey.New))
        nuevo.setAutoRepeat(False)
        nuevo.triggered.connect(self.nuevo_grafo)

        exportar = archivo.addAction(
            self.icono("document-export", pixmap.SP_DialogSaveButton),
            "Exportar a TikZ",
        )
        exportar.triggered.connect(self.exportar_actual)

        cerrar = archivo.addAction(
            self.icono("window-close", pixmap.SP_TitleBarCloseButton),
            "Cerrar grafo",
        )
        cerrar.setShortcut(QKeySequence(QKeySequence.StandardKey.Close))
        cerrar.triggered.connect(self.cerrar_actual)
        archivo.addSeparator()
        salir = archivo.addAction("Salir")
        salir.setShortcut(QKeySequence(QKeySequence.StandardKey.Quit))
        salir.triggered.connect(self.ventana.close)

        self.barra.addActions([nuevo, exportar, cerrar])
        self.barra.addSeparator()

        self.modos = {}
        grupo = QActionGroup(self.barra)
        color = self.ventana.palette().windowText().color()
        herramientas = (
            (edicion, (("Seleccionar", "seleccionar"), ("Nodo", "nodo"), ("Arista", "arista"))),
            (dibujo, (("Texto", "texto"), ("Recta libre", "linea"), ("Flecha libre", "flecha"))),
        )
        for menu, modos in herramientas:
            for texto, modo in modos:
                accion = menu.addAction(icono_herramienta(modo, color), texto)
                accion.setCheckable(True)
                accion.setData(modo)
                grupo.addAction(accion)
                self.modos[modo] = accion
                self.barra.addAction(accion)
            self.barra.addSeparator()
        grupo.triggered.connect(self.cambiar_modo)

        edicion.addSeparator()
        self.borrar = edicion.addAction(
            self.icono("edit-delete", pixmap.SP_TrashIcon),
            "Borrar",
        )
        self.borrar.setToolTip("Borrar la selecci\u00f3n (Supr)")
        self.borrar.triggered.connect(self.borrar_actual)
        self.barra.addAction(self.borrar)

        cascada = self.menu_ventana.addAction("Cascada")
        mosaico = self.menu_ventana.addAction("Mosaico")
        cascada.triggered.connect(self.area.cascadeSubWindows)
        mosaico.triggered.connect(self.area.tileSubWindows)
        self.separador_ventanas = self.menu_ventana.addSeparator()
        self.menu_ventana.aboutToShow.connect(self.listar_ventanas)
        self.acciones_documento = (exportar, cerrar, cascada, mosaico, *self.modos.values())

    @Slot()
    def nuevo_grafo(self):
        numero = next(self.numeros)
        vista = QGraphicsView()
        vista.setObjectName("vistaGrafo")
        vista.setAccessibleName(f"Lienzo de Grafo {numero}")
        vista.setRenderHint(QPainter.RenderHint.Antialiasing)
        vista.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        escena = EscenaGrafo(vista)
        vista.setScene(escena)
        escena.mensaje.connect(self.mostrar_mensaje)
        escena.selectionChanged.connect(self.actualizar_seleccion)
        escena.trazado_cambiado.connect(self.actualizar_seleccion)

        supr = QShortcut(QKeySequence(Qt.Key.Key_Delete), vista)
        supr.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        supr.activated.connect(escena.borrar_seleccion)

        documento = self.area.addSubWindow(vista)
        documento.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        documento.setWindowTitle(f"Grafo {numero}")
        documento.setWindowIcon(self.icono_documento)

        espacio = self.area.viewport().size()
        ancho = max(320, int(0.78 * espacio.width()))
        alto = max(220, int(0.78 * espacio.height()))
        paso = 24 * ((numero - 1) % 6) + 12
        documento.resize(ancho, alto)
        documento.move(
            min(paso, max(0, espacio.width() - ancho)),
            min(paso, max(0, espacio.height() - alto)),
        )
        documento.show()
        self.area.setActiveSubWindow(documento)
        vista.centerOn(0, 0)
        vista.setFocus()

    @Slot(QMdiSubWindow)
    def activar_grafo(self, documento):
        if not isValid(self.area) or not isValid(self.estado) or not isValid(self.barra):
            return
        if documento is None:
            documento = self.area.currentSubWindow()

        self.escena = None
        if documento is not None and isValid(documento) and documento.isVisible():
            vista = documento.widget()
            if vista is not None:
                self.escena = vista.scene()

        escena = self.escena
        for accion in self.acciones_documento:
            if isValid(accion):
                accion.setEnabled(escena is not None)

        modo = escena.modo if escena is not None else "seleccionar"
        if isValid(self.modos[modo]):
            self.modos[modo].setChecked(True)
        mensaje = escena.instruccion_actual() if escena is not None else "Pulsa Nuevo para crear un grafo."
        self.estado.showMessage(mensaje)
        self.actualizar_seleccion()

    @Slot()
    def actualizar_seleccion(self):
        if not isValid(self.panel) or not isValid(self.borrar):
            return
        escena = self.escena
        seleccion = []
        if escena is not None and isValid(escena) and escena.modo == "seleccionar":
            seleccion = escena.selectedItems()
        self.borrar.setEnabled(bool(seleccion))
        self.panel.mostrar_elemento(seleccion[0] if len(seleccion) == 1 else None)

    @Slot(str)
    def mostrar_mensaje(self, texto):
        if self.sender() is self.escena and isValid(self.estado):
            self.modos[self.escena.modo].setChecked(True)
            self.estado.showMessage(texto)

    def cambiar_modo(self, accion):
        if self.escena is not None:
            self.escena.cambiar_modo(accion.data())

    @Slot()
    def borrar_actual(self):
        if self.escena is not None:
            self.escena.borrar_seleccion()

    @Slot()
    def exportar_actual(self):
        if self.escena is not None:
            exportar_tikz(self.ventana, self.escena)

    @Slot()
    def cerrar_actual(self):
        documento = self.area.currentSubWindow()
        if documento is not None:
            documento.close()

    @Slot()
    def listar_ventanas(self):
        for accion in self.acciones_ventanas:
            self.menu_ventana.removeAction(accion)
            accion.deleteLater()
        self.acciones_ventanas.clear()

        documentos = self.area.subWindowList()
        self.separador_ventanas.setVisible(bool(documentos))
        actual = self.area.currentSubWindow()
        for documento in documentos:
            accion = self.menu_ventana.addAction(documento.windowTitle())
            accion.setCheckable(True)
            accion.setChecked(documento is actual)
            accion.triggered.connect(
                lambda marcado=False, destino=documento: self.enfocar_grafo(destino)
            )
            self.acciones_ventanas.append(accion)

    def enfocar_grafo(self, documento):
        if not isValid(documento):
            return
        if documento.isMinimized():
            documento.showNormal()
        self.area.setActiveSubWindow(documento)
        documento.widget().setFocus()


def crear_ventana():
    ruta = Path(__file__).with_name("ventana.ui")
    archivo = QFile(str(ruta))
    if not archivo.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError(f"No se pudo abrir {ruta}: {archivo.errorString()}")

    cargador = QUiLoader()
    try:
        ventana = cargador.load(archivo)
    finally:
        archivo.close()

    if ventana is None:
        raise RuntimeError(f"No se pudo cargar {ruta}: {cargador.errorString()}")

    area = ventana.findChild(QMdiArea, "areaGrafos")
    if area is None:
        raise RuntimeError("ventana.ui debe tener un QMdiArea llamado areaGrafos.")

    ventana.editor = EditorGrafos(ventana, area)
    return ventana


def main():
    app = QApplication(sys.argv)
    ventana = crear_ventana()
    ventana.show()
    ventana.editor.nuevo_grafo()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
