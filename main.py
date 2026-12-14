import sys
from itertools import count
from pathlib import Path

from PySide6.QtCore import QEvent, QFile, QIODevice, QLineF, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import (
    QActionGroup, QColor, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QShortcut,
    QUndoGroup,
)
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QLabel,
    QMdiArea,
    QMdiSubWindow,
    QMessageBox,
    QScrollArea,
    QSplashScreen,
    QStackedWidget,
    QVBoxLayout,
    QStyle,
)
from shiboken6 import isValid

from adornos import LineaLibre, PanelLinea, PanelTexto, TextoLibre
from archivos_grafo import (
    DocumentoGrafo, aplicar_organizacion, capturar_elemento, capturar_grafo, cargar_adorno, cargar_nodo, leer_grafo,
    restaurar_grafo,
)
from aristas import Arista, PanelAristas
from cuadricula import PASO_CUADRICULA, VistaGrafo, ajustar_a_cuadricula
from exportar_tikz import exportar_tikz, generar_tikz, mostrar_tikz
from formas import (
    COLOR_CONTORNO, LADO_MINIMO_RECTANGULO, Arco, Elipse, FiguraEditable, FormaLibre, PanelForma,
    Poligono, Rectangulo, barrido_arco, camino_arco, camino_poligonal, simplificar_puntos,
)
from historial import HistorialGrafo
from diagramas import PLANTILLAS, objeto, flecha, plantilla, extender
from editor_formula import EditorFormula, editar_formula
from guias import Guias
from transformar import PanelTransformar, marco as marco_unidad
from idioma import Preferencias, tr
from recuperacion import Recuperacion
from herramientas import Herramientas
from panel_grafo import PanelGrafo
from nodos import Nodo, PanelNodos
from organizacion import CLAVE_BLOQUEADO, grupo, seleccionar_grupos, siguiente_grupo


NOMBRE_APLICACION = "TrazoGrafo"
VERSION_APLICACION = "0.17.0"
ADORNOS = (LineaLibre, TextoLibre, FiguraEditable)
TIPOS_COPIABLES = (Nodo, *ADORNOS)
MODOS_FIGURA_ARRASTRADA = ("circulo", "elipse", "rectangulo")
MODOS_POLIGONO = ("poligono_abierto", "poligono_cerrado")
INSTRUCCION_POLIGONO = "Click to place each vertex. Press Enter or double-click to finish."


def unidades_alineables(seleccion):
    unidades = {}
    for item in seleccion:
        if isinstance(item, TIPOS_COPIABLES) and not item.data(CLAVE_BLOQUEADO):
            unidades.setdefault(grupo(item) or item, []).append(item)
    return list(unidades.values())


class EscenaGrafo(QGraphicsScene):
    mensaje = Signal(str)
    trazado_cambiado = Signal()
    elegir_destino = "Select the target node, or select the same node again to create a loop."
    elegir_fin_linea = "Click to place the end point."
    elegir_inicio_arco = "Click the start of the arc to set its radius."
    elegir_fin_arco = "Click the end of the arc. Use Pie sector in Shape Properties to close it."

    instrucciones = {
        "seleccionar": "Drag over an empty area to select items. Double-click to create a node. Hold Alt to drag freely.",
        "nodo": "Click on an empty area to create a node.",
        "formula": "Click the canvas to insert a formula.",
        "morfismo": "Drag from the source object to the target object.",
        "arista": "Click two nodes to connect them, or click one node twice to create a loop.",
        "texto": "Click where you want to place the text.",
        "linea": "Click to start a line. Select it afterward to add an arrowhead in Properties.",
        "forma": "Drag to draw. Finish near the start to close the shape.",
        "circulo": "Drag to draw a circle.",
        "elipse": "Drag between opposite corners of the ellipse's bounding box.",
        "rectangulo": "Drag between opposite corners to draw a rectangle.",
        "arco": "Click to place the center of the arc.",
        "poligono_abierto": INSTRUCCION_POLIGONO,
        "poligono_cerrado": INSTRUCCION_POLIGONO,
    }

    def __init__(self, parent=None):
        super().__init__(QRectF(-800, -500, 1600, 1000), parent)
        self.siguiente_numero = 1
        self.guia_flecha = None
        self.modo = "seleccionar"
        self.origen = None
        self.inicio_linea = None
        self.borrador_forma = None
        self.vertices_borrador = []
        self.inicio_arco_borrador = None
        self.guias = None
        self.opcion_guias = None
        self.arrastre_seleccion = None
        self.edicion_arrastrada = False
        self.aristas_por_par = {}
        self.seleccion_grupos = {}
        self.selectionChanged.connect(self.actualizar_grupos)
        self.historial = HistorialGrafo(self, capturar_grafo, restaurar_grafo)

    @Slot()
    def actualizar_grupos(self):
        if isValid(self):
            seleccionar_grupos(self)

    def cambiar_modo(self, modo):
        if self.guia_flecha is not None:
            self.removeItem(self.guia_flecha)
            self.guia_flecha = None
        self.modo = modo
        self.origen = None
        self.inicio_linea = None
        self.terminar_arrastre()
        self.edicion_arrastrada = False
        self.vertices_borrador.clear()
        self.inicio_arco_borrador = None
        for vista in self.views():
            vista.habilitar_recuadro(modo == "seleccionar")
        if self.borrador_forma is not None:
            self.removeItem(self.borrador_forma)
            self.borrador_forma = None
        self.clearSelection()
        self.mensaje.emit(self.instrucciones[modo])

    def instruccion_actual(self):
        if self.modo == "arco" and self.borrador_forma is not None:
            return self.elegir_inicio_arco if self.inicio_arco_borrador is None else self.elegir_fin_arco
        if self.inicio_linea is not None:
            return self.elegir_fin_linea
        return self.elegir_destino if self.origen is not None else self.instrucciones[self.modo]

    def agregar_nodo(self, posicion):
        posicion = ajustar_a_cuadricula(posicion)
        if self.nodo_en(posicion) is not None:
            return
        nodo = Nodo(self.siguiente_numero)
        nodo.setPos(posicion)
        self.addItem(nodo)
        self.siguiente_numero += 1
        self.historial.registrar("Add node")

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
        self.insertar_arista(origen, destino, invertida=self.origen is not origen)
        self.cambiar_modo("arista")
        nombre = "loop" if origen is destino else "edge"
        self.historial.registrar(f"Add {nombre}")

    def insertar_arista(self, origen, destino, invertida=False):
        clave = (origen.numero, destino.numero)
        paralelas = self.aristas_por_par.setdefault(clave, [])
        arista = Arista(origen, destino, paralelas, invertida=invertida)
        self.addItem(arista)
        paralelas.append(arista)
        origen.aristas.append(arista)
        if not arista.es_lazo:
            destino.aristas.append(arista)
        return arista

    def agregar_texto(self, posicion):
        texto = TextoLibre(posicion)
        self.addItem(texto)
        self.cambiar_modo("seleccionar")
        texto.setSelected(True)
        self.historial.registrar("Add text")

    def marcar_linea(self, posicion):
        if self.inicio_linea is None:
            self.inicio_linea = posicion
            self.mensaje.emit(self.elegir_fin_linea)
        elif (posicion - self.inicio_linea).manhattanLength() >= 2:
            self.addItem(LineaLibre(self.inicio_linea, posicion, flecha=False))
            self.inicio_linea = None
            self.mensaje.emit(self.instrucciones[self.modo])
            self.historial.registrar("Add stroke")

    def iniciar_forma(self, posicion):
        lapiz = QPen(QColor(COLOR_CONTORNO), 2)
        lapiz.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.borrador_forma = self.addPath(QPainterPath(), lapiz)
        self.borrador_forma.setPos(posicion)
        self.borrador_forma.setZValue(2)
        self.borrador_forma.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def terminar_forma(self, posicion):
        borrador = self.borrador_forma
        camino = borrador.path()
        camino.lineTo(borrador.mapFromScene(posicion))
        puntos = []
        for indice in range(camino.elementCount()):
            elemento = camino.elementAt(indice)
            puntos.append(QPointF(elemento.x, elemento.y))
        if len(puntos) < 2:
            self.cambiar_modo("forma")
            return

        cerrada = len(puntos) >= 4 and QLineF(puntos[0], puntos[-1]).length() <= 14
        anclas = simplificar_puntos(puntos[:-1] if cerrada else puntos)
        if cerrada and len(anclas) < 3:
            cerrada = False
            anclas = simplificar_puntos(puntos)

        self.agregar_figura(FormaLibre(anclas, cerrada), borrador.pos())

    def agregar_figura(self, forma, posicion):
        forma.setPos(posicion)
        self.cambiar_modo("seleccionar")
        self.addItem(forma)
        forma.setSelected(True)
        self.historial.registrar("Add shape")

    def marco_figura(self, posicion):
        if self.modo == "circulo":
            lado = max(abs(posicion.x()), abs(posicion.y()))
            posicion = QPointF(-lado if posicion.x() < 0 else lado, -lado if posicion.y() < 0 else lado)
        return QRectF(QPointF(), posicion).normalized()

    def terminar_figura_arrastrada(self, posicion):
        borrador = self.borrador_forma
        marco = self.marco_figura(borrador.mapFromScene(posicion))
        minimo = LADO_MINIMO_RECTANGULO if self.modo == "rectangulo" else 4
        if min(marco.width(), marco.height()) < minimo:
            self.cambiar_modo(self.modo)
            return
        if self.modo == "rectangulo":
            figura = Rectangulo(marco.width(), marco.height())
        else:
            figura = Elipse(marco.width() / 2, marco.height() / 2, self.modo == "circulo")
        self.agregar_figura(figura, borrador.mapToScene(marco.center()))

    def agregar_vertice_borrador(self, posicion):
        if self.borrador_forma is None:
            self.iniciar_forma(posicion)
        borrador = self.borrador_forma
        punto = borrador.mapFromScene(posicion)
        vertices = self.vertices_borrador
        if not vertices or QLineF(vertices[-1], punto).length() >= 2:
            vertices.append(punto)
        borrador.setPath(camino_poligonal(vertices))

    def marcar_arco(self, posicion):
        borrador = self.borrador_forma
        if borrador is None:
            self.iniciar_forma(posicion)
            self.mensaje.emit(self.elegir_inicio_arco)
            return
        radial = QLineF(QPointF(), borrador.mapFromScene(posicion))
        if radial.length() < 2:
            return
        if self.inicio_arco_borrador is None:
            self.inicio_arco_borrador = radial.length(), radial.angle()
            self.mensaje.emit(self.elegir_fin_arco)
        else:
            radio, inicio = self.inicio_arco_borrador
            self.agregar_figura(Arco(radio, inicio, barrido_arco(inicio, radial.angle())), borrador.pos())

    @Slot()
    def terminar_poligono(self):
        if self.modo not in MODOS_POLIGONO:
            return
        cerrada = self.modo == "poligono_cerrado"
        vertices = self.vertices_borrador
        if len(vertices) < (3 if cerrada else 2):
            self.mensaje.emit(
                ("Add at least three vertices. " if cerrada else "Add at least two vertices. ")
                + INSTRUCCION_POLIGONO
            )
            return
        self.agregar_figura(Poligono(vertices, cerrada), self.borrador_forma.pos())

    @Slot()
    def cancelar_figura(self):
        for vista in self.views():
            if vista.transformador and vista.transformador.arrastre:
                vista.transformador.cancelar()
                return
        if self.borrador_forma is not None or self.guia_flecha is not None:
            self.cambiar_modo("seleccionar")

    def pegar_elementos(self, elementos, desplazamiento):
        copias = []
        numero = self.siguiente_numero
        inicio_grupos = siguiente_grupo(self)
        grupos = {}
        for registro in elementos:
            registro = registro.copy()
            if "grupo" in registro:
                registro["grupo"] = grupos.setdefault(registro["grupo"], inicio_grupos + len(grupos))
            if registro["tipo"] == "nodo":
                copia = cargar_nodo({**registro, "numero": numero})
                copia.setPos(ajustar_a_cuadricula(copia.pos() + desplazamiento))
                numero += 1
            else:
                copia = cargar_adorno(registro)
                copia.setPos(copia.pos() + desplazamiento)
            aplicar_organizacion(copia, registro)
            copias.append(copia)

        self.cambiar_modo("seleccionar")
        self.siguiente_numero = numero
        for copia in copias:
            self.addItem(copia)
            copia.setSelected(True)
        self.historial.registrar("Paste items")
        return copias

    @Slot()
    def borrar_seleccion(self):
        if self.modo != "seleccionar":
            return

        seleccion = self.selectedItems()
        nodos = [item for item in seleccion if isinstance(item, Nodo)]
        aristas = {item for item in seleccion if isinstance(item, Arista)}
        adornos = [item for item in seleccion if isinstance(item, ADORNOS)]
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
        self.mensaje.emit("Selection deleted.")
        self.historial.registrar("Delete items")

    def mousePressEvent(self, evento):
        if evento.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(evento)
            return
        self.edicion_arrastrada = False
        if self.modo == "seleccionar":
            if evento.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.terminar_arrastre()
                evento.ignore()
            else:
                super().mousePressEvent(evento)
                self.preparar_arrastre_seleccion(evento)
            return

        posicion = evento.scenePos()
        if self.modo == "morfismo":
            self.origen = self.nodo_en(posicion)
            if self.origen is not None:
                self.guia_flecha = self.addLine(QLineF(self.origen.pos(),posicion),
                                               QPen(QColor("#2563eb"),1.5,Qt.PenStyle.DashLine))
        elif self.modo == "formula":
            dialogo = EditorFormula(self.views()[0].window(), "")
            if dialogo.exec() and dialogo.formula:
                objeto(self, ajustar_a_cuadricula(posicion), dialogo.formula)
                self.historial.registrar("Insert formula")
            dialogo.deleteLater()
        elif self.modo == "nodo":
            if self.lugar_para_nodo(posicion):
                self.agregar_nodo(posicion)
        elif self.modo == "arista":
            self.conectar(self.nodo_en(posicion))
        elif self.modo == "texto":
            self.agregar_texto(posicion)
        elif self.modo == "forma" or self.modo in MODOS_FIGURA_ARRASTRADA:
            self.iniciar_forma(posicion)
        elif self.modo in MODOS_POLIGONO:
            self.agregar_vertice_borrador(posicion)
        elif self.modo == "arco":
            self.marcar_arco(posicion)
        else:
            self.marcar_linea(posicion)

        evento.accept()

    def terminar_arrastre(self):
        self.arrastre_seleccion = None
        if self.guias is not None:
            self.guias = None
            for vista in self.views():
                vista.viewport().update()

    def preparar_arrastre_seleccion(self, evento):
        self.terminar_arrastre()
        pulsado = self.mouseGrabberItem()
        seleccion = self.selectedItems()
        if (
            pulsado not in seleccion or not isinstance(pulsado, TIPOS_COPIABLES)
            or evento.modifiers() & Qt.KeyboardModifier.ControlModifier
            or getattr(pulsado, "extremo_arrastrado", None) is not None
            or getattr(pulsado, "punto_arrastrado", None) is not None
        ):
            return

        items = [item for unidad in unidades_alineables(seleccion) for item in unidad]
        if not items:
            return
        movibles = [(item, item.pos()) for item in items]
        hay_nodos = any(isinstance(item, Nodo) for item in items)
        self.arrastre_seleccion = (evento.scenePos(), movibles, hay_nodos)
        if self.opcion_guias is None or self.opcion_guias.isChecked():
            fijos = [item for item in self.items() if not item.isSelected()]
            referencias = [marco_unidad(u) for u in unidades_alineables(fijos)]
            self.guias = Guias(marco_unidad(items), referencias)

    def mover_seleccion(self, posicion, libre=False):
        inicio, movibles, hay_nodos = self.arrastre_seleccion
        self.ultimo_cursor = posicion
        delta = posicion - inicio
        desplazamiento = delta
        if hay_nodos and not libre:
            if len(movibles) == 1:
                origen = movibles[0][1]
                desplazamiento = ajustar_a_cuadricula(origen + delta) - origen
            else:
                desplazamiento = ajustar_a_cuadricula(delta)
        if self.guias is not None:
            vistas = self.views()
            escala = vistas[0].transform().m11() if vistas else 1
            if libre:
                self.guias.trazos.clear()
            else:
                desplazamiento = self.guias.ajustar(delta, desplazamiento, escala)
            for vista in vistas:
                vista.viewport().update()
        for item, origen in movibles:
            if isinstance(item, Nodo):
                item.mover_con_grupo(origen + desplazamiento)
            else:
                item.setPos(origen + desplazamiento)

    def ordenar_objetos(self, eje, distribuir):
        if self.modo != "seleccionar":
            return
        unidades = unidades_alineables(self.selectedItems())
        if len(unidades) < (3 if distribuir else 2):
            return

        coordenada = QPointF.x if eje == "x" else QPointF.y
        transversal = QPointF.y if eje == "x" else QPointF.x
        orden = [(marco_unidad(items).center(), items) for items in unidades]
        orden.sort(key=lambda par: (coordenada(par[0]), transversal(par[0])))
        inicial = coordenada(orden[0][0])
        final = coordenada(orden[-1][0])
        if inicial == final:
            return

        for indice, (centro, items) in enumerate(orden):
            if distribuir and indice in (0, len(orden) - 1):
                continue
            fraccion = indice / (len(orden) - 1) if distribuir else 0.5
            delta = inicial + (final - inicial) * fraccion - coordenada(centro)
            desplazamiento = QPointF(delta, 0) if eje == "x" else QPointF(0, delta)
            for item in items:
                destino = item.pos() + desplazamiento
                if isinstance(item, Nodo):
                    item.mover_con_grupo(destino)
                else:
                    item.setPos(destino)

        self.historial.registrar("Distribute items" if distribuir else "Align items")

    def keyPressEvent(self, evento):
        if evento.key() == Qt.Key.Key_Alt and self.arrastre_seleccion and self.edicion_arrastrada:
            self.mover_seleccion(self.ultimo_cursor, libre=True)
            evento.accept()
            return
        super().keyPressEvent(evento)

    def keyReleaseEvent(self, evento):
        if evento.key() == Qt.Key.Key_Alt and self.arrastre_seleccion and self.edicion_arrastrada:
            self.mover_seleccion(self.ultimo_cursor)
            evento.accept()
            return
        super().keyReleaseEvent(evento)

    def mouseMoveEvent(self, evento):
        if self.guia_flecha is not None:
            self.guia_flecha.setLine(QLineF(self.origen.pos(), evento.scenePos()))
            evento.accept()
            return
        if self.modo == "seleccionar" and self.mouseGrabberItem() is not None:
            self.edicion_arrastrada = True
        if self.arrastre_seleccion is not None:
            self.mover_seleccion(evento.scenePos(), bool(evento.modifiers() & Qt.KeyboardModifier.AltModifier))
            evento.accept()
            return

        if self.borrador_forma is None:
            super().mouseMoveEvent(evento)
            return

        borrador = self.borrador_forma
        posicion = borrador.mapFromScene(evento.scenePos())
        if self.modo in MODOS_FIGURA_ARRASTRADA:
            camino = QPainterPath()
            marco = self.marco_figura(posicion)
            if self.modo == "rectangulo":
                camino.addRect(marco)
            else:
                camino.addEllipse(marco)
            borrador.setPath(camino)
        elif self.modo in MODOS_POLIGONO:
            puntos = [*self.vertices_borrador, posicion]
            borrador.setPath(camino_poligonal(puntos, self.modo == "poligono_cerrado"))
        elif self.modo == "arco":
            radial = QLineF(QPointF(), posicion)
            if self.inicio_arco_borrador is None:
                camino = QPainterPath(radial.p1())
                camino.lineTo(radial.p2())
                borrador.setPath(camino)
            elif radial.length() >= 2:
                radio, inicio = self.inicio_arco_borrador
                borrador.setPath(camino_arco(radio, inicio, barrido_arco(inicio, radial.angle())))
        else:
            camino = borrador.path()
            if QLineF(camino.currentPosition(), posicion).length() >= 3:
                camino.lineTo(posicion)
                borrador.setPath(camino)
        evento.accept()

    def mouseReleaseEvent(self, evento):
        if self.modo == "morfismo" and evento.button() == Qt.MouseButton.LeftButton:
            destino = self.nodo_en(evento.scenePos())
            origen = self.origen
            self.cambiar_modo("morfismo")
            if origen is not None and destino is not None:
                flecha(self, origen, destino)
                self.historial.registrar("Add math arrow")
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.LeftButton:
            self.terminar_arrastre()
        if self.borrador_forma is None or evento.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(evento)
            if evento.button() == Qt.MouseButton.LeftButton and self.edicion_arrastrada:
                self.edicion_arrastrada = False
                self.historial.registrar("Drag items")
            return
        if self.modo in MODOS_FIGURA_ARRASTRADA:
            self.terminar_figura_arrastrada(evento.scenePos())
        elif self.modo == "forma":
            self.terminar_forma(evento.scenePos())
        evento.accept()

    def nodo_en(self, posicion):
        for elemento in self.items(posicion):
            if isinstance(elemento, QGraphicsSimpleTextItem):
                elemento = elemento.parentItem()
            if isinstance(elemento, Nodo):
                return elemento
        return None

    def lugar_para_nodo(self, posicion):
        return all(isinstance(item, FiguraEditable) for item in self.items(posicion))

    def mouseDoubleClickEvent(self, evento):
        if self.modo in MODOS_POLIGONO and evento.button() == Qt.MouseButton.LeftButton:
            self.agregar_vertice_borrador(evento.scenePos())
            self.terminar_poligono()
            evento.accept()
            return
        if self.modo != "seleccionar":
            self.mousePressEvent(evento)
            return

        posicion = evento.scenePos()
        if (
            evento.button() == Qt.MouseButton.LeftButton
            and self.lugar_para_nodo(posicion)
        ):
            self.agregar_nodo(posicion)
            evento.accept()
            return

        if evento.button() == Qt.MouseButton.LeftButton:
            items = self.items(posicion)
            item = items[0] if items else None
            if isinstance(item, QGraphicsSimpleTextItem):
                item = item.parentItem()
            if isinstance(item, (Nodo, Arista)):
                self.clearSelection()
                item.setSelected(True)
                editar_formula(item,self.views()[0].window())
                evento.accept()
                return
        super().mouseDoubleClickEvent(evento)


class PanelPropiedades(QDockWidget):
    def __init__(self, parent):
        super().__init__("Properties", parent)
        self.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.setMinimumWidth(230)

        self.paginas = QStackedWidget(self)
        self.aviso = QLabel("Select an item in the drawing.")
        self.aviso.setContentsMargins(12, 12, 12, 0)
        self.aviso.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.transformacion = PanelTransformar()
        self.paginas.addWidget(self.transformacion)
        self.panel_nodos = PanelNodos()
        self.panel_aristas = PanelAristas()
        self.desplazamiento_aristas = QScrollArea()
        self.desplazamiento_aristas.setWidgetResizable(True)
        self.desplazamiento_aristas.setFrameShape(QScrollArea.Shape.NoFrame)
        self.desplazamiento_aristas.setWidget(self.panel_aristas)
        self.panel_texto = PanelTexto()
        self.panel_linea = PanelLinea()
        self.panel_forma = PanelForma()
        self.paneles = (
            (Nodo, self.panel_nodos, "Node Properties"),
            (Arista, self.panel_aristas, "Edge Properties"),
            (TextoLibre, self.panel_texto, "Text Properties"),
            (LineaLibre, self.panel_linea, "Stroke Properties"),
            (FiguraEditable, self.panel_forma, "Shape Properties"),
        )
        self.paginas.addWidget(self.aviso)
        for _, panel, _ in self.paneles:
            self.paginas.addWidget(self.desplazamiento_aristas if panel is self.panel_aristas else panel)
        self.setWidget(self.paginas)

    def mostrar_elemento(self, elemento):
        titulo = "Properties"
        pagina = self.aviso
        for tipo, panel, nombre in self.paneles:
            seleccionado = elemento if isinstance(elemento, tipo) else None
            panel.mostrar(seleccionado)
            if seleccionado is not None:
                titulo = nombre
                pagina = self.desplazamiento_aristas if panel is self.panel_aristas else panel
        self.setWindowTitle(tr(titulo))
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
    elif modo == "transformar":
        pintor.drawRect(QRectF(4, 7, 14, 11))
        pintor.drawLine(QPointF(11, 7), QPointF(11, 4))
        pintor.drawEllipse(QPointF(11, 3), 1.7, 1.7)
        for x in (4, 18):
            for y in (7, 18):
                pintor.drawRect(QRectF(x-1.5, y-1.5, 3, 3))
    elif modo == "nodo":
        pintor.drawEllipse(QPointF(11, 11), 6.5, 6.5)
    elif modo == "arista":
        pintor.drawLine(QPointF(6, 15), QPointF(16, 7))
        pintor.setBrush(color)
        pintor.drawEllipse(QPointF(4, 17), 2.2, 2.2)
        pintor.drawEllipse(QPointF(18, 5), 2.2, 2.2)
    elif modo == "formula":
        pintor.drawText(3,17,"ƒ")
    elif modo == "texto":
        pintor.drawLine(QPointF(4, 5), QPointF(18, 5))
        pintor.drawLine(QPointF(11, 5), QPointF(11, 18))
    elif modo == "forma":
        camino = QPainterPath(QPointF(5, 17))
        camino.cubicTo(QPointF(1, 10), QPointF(6, 2), QPointF(12, 4))
        camino.cubicTo(QPointF(20, 2), QPointF(22, 12), QPointF(16, 14))
        camino.cubicTo(QPointF(10, 14), QPointF(13, 22), QPointF(5, 17))
        camino.closeSubpath()
        pintor.drawPath(camino)
    elif modo == "circulo":
        centro = QPointF(11, 11)
        pintor.drawEllipse(centro, 7.5, 7.5)
        pintor.drawLine(centro, QPointF(17.5, 11))
        pintor.setBrush(color)
        pintor.drawEllipse(centro, 1, 1)
    elif modo == "elipse":
        pintor.drawEllipse(QPointF(11, 11), 7, 5)
    elif modo == "rectangulo":
        pintor.drawRect(QRectF(3.5, 6, 15, 10))
    elif modo == "arco":
        pintor.drawArc(QRectF(4, 4, 14, 14), 5 * 16, 155 * 16)
    elif modo in MODOS_POLIGONO:
        puntos = [QPointF(4, 16), QPointF(7, 5), QPointF(16, 4), QPointF(18, 15), QPointF(11, 18)]
        pintor.drawPath(camino_poligonal(puntos, modo == "poligono_cerrado"))
    else:
        pintor.drawLine(QPointF(4, 17), QPointF(18, 5))
        if modo == "morfismo":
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
        self.elementos_copiados = []
        self.desplazamiento_pegado = 0
        self.historiales = QUndoGroup(self)

        self.area.setOption(QMdiArea.AreaOption.DontMaximizeSubWindowOnActivation)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.panel = PanelPropiedades(ventana)
        self.panel_grafo = PanelGrafo(self)
        ventana.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.panel_grafo)
        self.historiales.indexChanged.connect(self.panel_grafo.actualizar)
        ventana.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.panel)

        self.barra = ventana.addToolBar("Graph tools")
        self.barra.setMovable(False)
        self.barra.setIconSize(QSize(22, 22))
        self.barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.crear_menus()
        self.historiales.indexChanged.connect(self.actualizar_transformacion)
        self.recuperacion = Recuperacion(self)

        self.area.subWindowActivated.connect(self.activar_grafo)
        self.activar_grafo(None)
        ventana.installEventFilter(self)

    def icono(self, tema, alternativo):
        return QIcon.fromTheme(tema, self.ventana.style().standardIcon(alternativo))

    def crear_menus(self):
        barra_menu = self.ventana.menuBar()
        archivo = barra_menu.addMenu("&File")
        edicion = barra_menu.addMenu("&Edit")
        self.deshacer = self.historiales.createUndoAction(self.ventana, "Undo")
        self.rehacer = self.historiales.createRedoAction(self.ventana, "Redo")
        self.deshacer.setShortcuts(QKeySequence.StandardKey.Undo)
        self.rehacer.setShortcuts(QKeySequence.StandardKey.Redo)
        edicion.addActions([self.deshacer, self.rehacer])
        edicion.addSeparator()
        dibujo = barra_menu.addMenu("&Draw")
        diagramas = barra_menu.addMenu("Diagrams")
        modelos = diagramas.addMenu("New from template")
        for nombre in PLANTILLAS:
            modelos.addAction(nombre, lambda marcado=False, n=nombre: self.nuevo_diagrama(n))
        grafo = barra_menu.addMenu("&Graph")
        vista = barra_menu.addMenu("&View")
        self.menu_ventana = barra_menu.addMenu("&Window")
        ayuda = barra_menu.addMenu("&Help")
        acerca_de = ayuda.addAction(f"About {NOMBRE_APLICACION}")
        acerca_de.triggered.connect(self.mostrar_acerca_de)

        pixmap = QStyle.StandardPixmap
        self.icono_documento = self.icono("document-new", pixmap.SP_FileIcon)
        nuevo = archivo.addAction(self.icono_documento, "New")
        nuevo.setShortcut(QKeySequence(QKeySequence.StandardKey.New))
        nuevo.setAutoRepeat(False)
        nuevo.triggered.connect(self.nuevo_grafo)

        abrir = archivo.addAction(self.icono("document-open", pixmap.SP_DialogOpenButton), "Open\u2026")
        abrir.setShortcut(QKeySequence(QKeySequence.StandardKey.Open))
        abrir.triggered.connect(self.abrir_grafo)

        guardar = archivo.addAction(self.icono("document-save", pixmap.SP_DialogSaveButton), "Save")
        guardar.setShortcut(QKeySequence(QKeySequence.StandardKey.Save))
        guardar.triggered.connect(self.guardar_actual)
        guardar_como = archivo.addAction("Save As\u2026")
        guardar_como.setShortcut(QKeySequence(QKeySequence.StandardKey.SaveAs))
        guardar_como.triggered.connect(self.guardar_como_actual)
        archivo.addSeparator()

        exportar = archivo.addAction(
            self.icono("document-export", pixmap.SP_ArrowDown),
            "Export to TikZ",
        )
        exportar.triggered.connect(self.exportar_actual)

        copiar_tikz = archivo.addAction(self.icono("edit-copy", pixmap.SP_FileIcon), "Copy TikZ")
        copiar_tikz.setToolTip("Copy TikZ code to the clipboard")
        copiar_tikz.triggered.connect(self.copiar_tikz_actual)

        ver_tikz = archivo.addAction("LaTeX Export and Preview…")
        ver_tikz.triggered.connect(self.mostrar_tikz_actual)

        cerrar = archivo.addAction(
            self.icono("window-close", pixmap.SP_TitleBarCloseButton),
            "Close Graph",
        )
        cerrar.setShortcut(QKeySequence(QKeySequence.StandardKey.Close))
        cerrar.triggered.connect(self.cerrar_actual)
        archivo.addSeparator()
        salir = archivo.addAction("Quit")
        salir.setShortcut(QKeySequence(QKeySequence.StandardKey.Quit))
        salir.triggered.connect(self.ventana.close)

        self.barra.addActions([nuevo, abrir, guardar, exportar, copiar_tikz, cerrar])
        self.barra.widgetForAction(copiar_tikz).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.barra.addSeparator()

        self.transformar = edicion.addAction(icono_herramienta("transformar", self.ventana.palette().windowText().color()), "Transform")
        self.transformar.setCheckable(True)
        self.transformar.setShortcut("Ctrl+T")
        self.transformar.toggled.connect(self.activar_transformacion)
        self.barra.addAction(self.transformar)
        self.modos = {}
        grupo = QActionGroup(self.barra)
        color = self.ventana.palette().windowText().color()
        herramientas = (
            (edicion, (("Select", "seleccionar"), ("Node", "nodo"), ("Edge", "arista"))),
            (diagramas, (("Formula", "formula"), ("Math arrow", "morfismo"))),
            (dibujo, (
                ("Text", "texto"), ("Line or arrow", "linea"),
                ("Freehand Shape", "forma"),
                ("Circle", "circulo"), ("Ellipse", "elipse"), ("Rectangle", "rectangulo"),
                ("Arc", "arco"),
                ("Open Polygon", "poligono_abierto"), ("Closed Polygon", "poligono_cerrado"),
            )),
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
        self.copiar = edicion.addAction("Copy")
        self.copiar.setShortcuts(QKeySequence.StandardKey.Copy)
        self.copiar.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.copiar.setAutoRepeat(False)
        self.copiar.triggered.connect(self.copiar_seleccion)

        self.pegar = edicion.addAction("Paste")
        self.pegar.setShortcuts(QKeySequence.StandardKey.Paste)
        self.pegar.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.pegar.setAutoRepeat(False)
        self.pegar.triggered.connect(self.pegar_actual)

        ordenar = edicion.addMenu("Align and Distribute")
        self.acciones_ordenar_objetos = []
        for nombre, eje, distribuir in (
            ("Align in a Row", "y", False),
            ("Align in a Column", "x", False),
            ("Distribute Horizontally", "x", True),
            ("Distribute Vertically", "y", True),
        ):
            accion = ordenar.addAction(nombre)
            accion.triggered.connect(
                lambda marcado=False, eje=eje, distribuir=distribuir: self.ordenar_objetos(eje, distribuir)
            )
            self.acciones_ordenar_objetos.append((accion, 3 if distribuir else 2))

        self.agrandar_nodos = edicion.addAction("Enlarge Nodes")
        self.reducir_nodos = edicion.addAction("Shrink Nodes")
        for accion, tecla, incremento in (
            (self.agrandar_nodos, Qt.Key.Key_Plus, 4),
            (self.reducir_nodos, Qt.Key.Key_Minus, -4),
        ):
            accion.setShortcut(QKeySequence(tecla))
            accion.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            accion.triggered.connect(
                lambda marcado=False, paso=incremento: self.cambiar_tamano_seleccion(paso)
            )

        self.borrar = edicion.addAction(
            self.icono("edit-delete", pixmap.SP_TrashIcon),
            "Delete",
        )
        self.borrar.setToolTip("Delete the selection (Delete)")
        self.borrar.triggered.connect(self.borrar_actual)
        self.barra.addAction(self.borrar)

        cascada = self.menu_ventana.addAction("Cascade")
        mosaico = self.menu_ventana.addAction("Tile")
        cascada.triggered.connect(self.area.cascadeSubWindows)
        mosaico.triggered.connect(self.area.tileSubWindows)
        self.separador_ventanas = self.menu_ventana.addSeparator()
        self.menu_ventana.aboutToShow.connect(self.listar_ventanas)
        vista.addAction(self.panel_grafo.toggleViewAction())
        self.herramientas = Herramientas(self, archivo, guardar, cerrar, edicion, grafo, vista)
        def agregar_dimension(fila):
            extender(self.escena, fila)
            self.escena.views()[0].encuadrar()

        fila = diagramas.addAction("Add diagram row", lambda: agregar_dimension(True))
        columna = diagramas.addAction("Add diagram column", lambda: agregar_dimension(False))
        self.acciones_documento = (fila, columna, self.transformar,
            guardar, guardar_como, exportar, copiar_tikz, ver_tikz, cerrar, cascada, mosaico, *self.modos.values()
        )

        self.preferencias = Preferencias(self, vista)

    def nuevo_diagrama(self, nombre):
        vista = self.crear_vista()
        plantilla(vista.scene(),nombre)
        self.mostrar_documento(vista,tr(nombre))
        vista.encuadrar()

    def actualizar_iconos(self, color):
        self.transformar.setIcon(icono_herramienta("transformar", color))
        for modo, accion in self.modos.items():
            accion.setIcon(icono_herramienta(modo, color))

    @Slot()
    def mostrar_acerca_de(self):
        dialogo = QDialog(self.ventana)
        dialogo.setWindowTitle(tr("About TrazoGrafo"))
        layout = QVBoxLayout(dialogo)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)
        logo = QLabel()
        logo.setAccessibleName(NOMBRE_APLICACION)
        logo.setPixmap(banner_logo(440))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)
        enlace = "#93c5fd" if dialogo.palette().window().color().lightness() < 128 else "#164aa1"
        datos = QLabel(
            f"<b>{tr('Version')} {VERSION_APLICACION}</b>"
            f"<p>{tr('Visual editor for graphs and directed graphs with TikZ export.')}</p>"
            f"<p><b>{tr('Author')}</b> · Jorge Mario García Usuga<br>"
            f"<b>{tr('Contact')}</b> · <a style='color:{enlace}' href='mailto:jmgarcia@uniquindio.edu.co'>"
            "jmgarcia@uniquindio.edu.co</a></p>"
            f"<p><b>{tr('Development assistance')}</b> · ChatGPT (OpenAI)<br>"
            f"<b>{tr('Open-source license')}</b> · MIT</p>"
        )
        datos.setWordWrap(True)
        datos.setOpenExternalLinks(True)
        layout.addWidget(datos)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botones.rejected.connect(dialogo.reject)
        layout.addWidget(botones)
        dialogo.exec()
        dialogo.deleteLater()

    @Slot()
    def nuevo_grafo(self):
        numero = next(self.numeros)
        self.mostrar_documento(self.crear_vista(), f"{tr('Graph')} {numero}")

    def crear_vista(self):
        vista = VistaGrafo()
        vista.setObjectName("vistaGrafo")
        vista.setRenderHint(QPainter.RenderHint.Antialiasing)
        vista.setResizeAnchor(VistaGrafo.ViewportAnchor.AnchorViewCenter)
        escena = EscenaGrafo(vista)
        escena.opcion_guias = self.preferencias.guias
        self.historiales.addStack(escena.historial)
        vista.setScene(escena)
        escena.historial.indexChanged.connect(vista.limpiar_resaltado)
        vista.viewport().setMouseTracking(True)
        escena.mensaje.connect(self.mostrar_mensaje)
        escena.selectionChanged.connect(self.actualizar_seleccion)
        escena.trazado_cambiado.connect(self.actualizar_seleccion)
        vista.addActions([self.copiar, self.pegar, self.agrandar_nodos, self.reducir_nodos])

        for tecla, funcion in (
            (Qt.Key.Key_Delete, escena.borrar_seleccion),
            (Qt.Key.Key_Return, escena.terminar_poligono),
            (Qt.Key.Key_Enter, escena.terminar_poligono),
            (Qt.Key.Key_Escape, escena.cancelar_figura),
        ):
            atajo = QShortcut(QKeySequence(tecla), vista)
            atajo.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atajo.activated.connect(funcion)
        return vista

    def mostrar_documento(self, vista, titulo, ruta=None):
        vista.setAccessibleName(f"Canvas for {titulo}")
        documento = DocumentoGrafo(vista, titulo, self.guardar_documento, ruta)
        documento.cerrado.connect(self.recuperacion.limpiar)
        documento.setWindowIcon(self.icono_documento)
        self.area.addSubWindow(documento)

        espacio = self.area.viewport().size()
        ancho = max(320, int(0.78 * espacio.width()))
        alto = max(220, int(0.78 * espacio.height()))
        paso = 24 * ((len(self.area.subWindowList()) - 1) % 6) + 12
        documento.resize(ancho, alto)
        documento.move(
            min(paso, max(0, espacio.width() - ancho)),
            min(paso, max(0, espacio.height() - alto)),
        )
        documento.show()
        self.area.setActiveSubWindow(documento)
        escena = vista.scene()
        if escena.items():
            vista.centerOn(escena.itemsBoundingRect().center())
        else:
            vista.centerOn(0, 0)
        vista.setFocus()
        return documento

    def documento_en_ruta(self, ruta):
        return next((doc for doc in self.area.subWindowList() if doc.ruta == ruta), None)

    @Slot()
    def abrir_grafo(self):
        nombre, _ = QFileDialog.getOpenFileName(
            self.ventana, "Open Graph", "", "Graphs (*.grafo);;All files (*)"
        )
        if nombre:
            self.abrir_archivo(nombre)

    def abrir_archivo(self, nombre):
        vista = None
        try:
            ruta = Path(nombre).resolve()
            abierto = self.documento_en_ruta(ruta)
            if abierto is not None:
                self.enfocar_grafo(abierto)
                return abierto
            datos = leer_grafo(ruta)
            vista = self.crear_vista()
            restaurar_grafo(vista.scene(), datos)
            vista.scene().historial.reiniciar()
        except (OSError, ValueError, KeyError, OverflowError) as error:
            if vista is not None:
                vista.deleteLater()
            QMessageBox.critical(self.ventana, "Open Graph", f"Could not open the graph.\n{error}")
            return None

        documento = self.mostrar_documento(vista, ruta.name, ruta)
        self.estado.showMessage(f"Opened graph {ruta}", 5000)
        return documento

    @Slot()
    def guardar_actual(self):
        documento = self.area.currentSubWindow()
        if documento is not None:
            self.guardar_documento(documento)

    @Slot()
    def guardar_como_actual(self):
        documento = self.area.currentSubWindow()
        if documento is not None:
            self.guardar_documento(documento, como=True)

    def guardar_documento(self, documento, como=False):
        ruta = documento.ruta
        if como or ruta is None:
            elegido = QFileDialog(self.ventana, "Save Graph")
            elegido.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            elegido.setNameFilter("Graphs (*.grafo)")
            elegido.setDefaultSuffix("grafo")
            elegido.selectFile(str(ruta) if ruta else f"{documento.windowTitle()}.grafo")
            rutas = elegido.selectedFiles() if elegido.exec() else []
            elegido.deleteLater()
            if not rutas:
                return False
            ruta = rutas[0]

        try:
            ruta = Path(ruta).resolve()
            abierto = self.documento_en_ruta(ruta)
            if abierto is not None and abierto is not documento:
                QMessageBox.warning(self.ventana, "Save Graph", "That file is open in another document.")
                return False
            documento.guardar(ruta)
            self.recuperacion.limpiar(documento)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self.ventana, "Save Graph", f"Could not save the graph.\n{error}")
            return False

        self.estado.showMessage(f"Saved graph {ruta}", 5000)
        return True

    def eventFilter(self, objeto, evento):
        if objeto is self.ventana and evento.type() == QEvent.Type.Close:
            documentos = self.area.subWindowList()
            for documento in documentos:
                if not documento.confirmar_cierre():
                    evento.ignore()
                    return True
            for documento in documentos:
                documento.cierre_autorizado = True
            self.area.closeAllSubWindows()
        return False

    @Slot(QMdiSubWindow)
    def activar_grafo(self, documento):
        if not isValid(self.area) or not isValid(self.estado) or not isValid(self.barra):
            return
        if documento is None:
            documento = self.area.currentSubWindow()

        anterior = self.escena
        self.escena = None
        if documento is not None and isValid(documento) and documento.isVisible():
            vista = documento.widget()
            if vista is not None:
                self.escena = vista.scene()

        escena = self.escena
        if anterior is not escena and anterior is not None and isValid(anterior):
            for vista in anterior.views():
                if vista.reproductor is not None:
                    vista.reproductor.close()
        self.historiales.setActiveStack(escena.historial if escena is not None else None)
        self.panel_grafo.actualizar()
        for accion in self.acciones_documento:
            if isValid(accion):
                accion.setEnabled(escena is not None)

        modo = escena.modo if escena is not None else "seleccionar"
        if isValid(self.modos[modo]):
            self.modos[modo].setChecked(True)
        mensaje = escena.instruccion_actual() if escena is not None else "Click New to create a graph."
        self.estado.showMessage(tr(mensaje))
        self.actualizar_seleccion()

    @Slot()
    def actualizar_seleccion(self):
        if not isValid(self.panel) or not isValid(self.borrar):
            return
        escena = self.escena
        seleccion = []
        if escena is not None and isValid(escena) and escena.modo == "seleccionar":
            seleccion = escena.selectedItems()
        cantidad_nodos = sum(isinstance(item, Nodo) for item in seleccion)
        self.agrandar_nodos.setEnabled(cantidad_nodos > 0)
        self.reducir_nodos.setEnabled(cantidad_nodos > 0)
        cantidad = len(unidades_alineables(seleccion))
        for accion, minimo in self.acciones_ordenar_objetos:
            accion.setEnabled(cantidad >= minimo)
        self.copiar.setEnabled(any(isinstance(item, TIPOS_COPIABLES) for item in seleccion))
        self.pegar.setEnabled(escena is not None and bool(self.elementos_copiados))
        self.borrar.setEnabled(bool(seleccion))
        self.panel.mostrar_elemento(seleccion[0] if len(seleccion) == 1 else None)
        self.herramientas.actualizar(escena, seleccion)
        self.actualizar_transformacion()

    def activar_transformacion(self, activo):
        if activo and self.escena and self.escena.modo != "seleccionar":
            self.escena.cambiar_modo("seleccionar")
        self.actualizar_seleccion()
        if activo:
            self.estado.showMessage(tr("Select objects and drag the blue handles to transform them."))

    def actualizar_transformacion(self):
        if not isValid(self.panel) or not isValid(self.transformar):
            return
        escena = self.escena
        panel = self.panel.transformacion
        if not self.transformar.isChecked() or not escena or not isValid(escena) or escena.modo != "seleccionar":
            panel.vincular(None, [])
            return
        items = [i for unidad in unidades_alineables(escena.selectedItems()) for i in unidad]
        panel.vincular(escena.views()[0] if items and escena.views() else None, items)
        if items:
            self.panel.setWindowTitle(tr("Transform"))
            self.panel.paginas.setCurrentWidget(panel)

    @Slot(str)
    def mostrar_mensaje(self, texto):
        if self.sender() is self.escena and isValid(self.estado):
            self.modos[self.escena.modo].setChecked(True)
            self.estado.showMessage(tr(texto))

    def cambiar_modo(self, accion):
        if self.escena is not None:
            self.transformar.setChecked(False)
            self.escena.cambiar_modo(accion.data())

    def ordenar_objetos(self, eje, distribuir):
        if self.escena is not None:
            self.escena.ordenar_objetos(eje, distribuir)

    def cambiar_tamano_seleccion(self, incremento):
        if self.escena is None or self.escena.modo != "seleccionar":
            return
        for item in self.escena.selectedItems():
            if isinstance(item, Nodo):
                item.cambiar_tamano(item.tamano + incremento)
        self.escena.historial.registrar("Resize nodes")
        self.actualizar_seleccion()

    @Slot()
    def copiar_seleccion(self):
        escena = self.escena
        if escena is None or escena.modo != "seleccionar":
            return

        elementos = [
            capturar_elemento(item)
            for item in escena.items(Qt.SortOrder.AscendingOrder)
            if isinstance(item, TIPOS_COPIABLES) and item.isSelected()
        ]
        if elementos:
            self.elementos_copiados = elementos
            self.desplazamiento_pegado = 0
            self.pegar.setEnabled(True)
            self.estado.showMessage("Selection copied.", 3500)

    @Slot()
    def pegar_actual(self):
        if self.escena is None or not self.elementos_copiados:
            return

        distancia = self.desplazamiento_pegado + 2 * PASO_CUADRICULA
        copias = self.escena.pegar_elementos(self.elementos_copiados, QPointF(distancia, distancia))
        self.desplazamiento_pegado = distancia
        self.area.currentSubWindow().widget().ensureVisible(copias[0])
        self.estado.showMessage("Items pasted.", 3500)

    @Slot()
    def borrar_actual(self):
        if self.escena is not None:
            self.escena.borrar_seleccion()

    @Slot()
    def exportar_actual(self):
        if self.escena is not None:
            exportar_tikz(self.ventana, self.escena)

    @Slot()
    def copiar_tikz_actual(self):
        if self.escena is not None:
            QApplication.clipboard().setText(generar_tikz(self.escena))
            self.estado.showMessage("TikZ code copied to the clipboard.", 5000)

    @Slot()
    def mostrar_tikz_actual(self):
        if self.escena is not None:
            mostrar_tikz(self.ventana, self.escena)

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
        raise RuntimeError(f"Could not open {ruta} ({archivo.errorString()}).")

    cargador = QUiLoader()
    try:
        ventana = cargador.load(archivo)
    finally:
        archivo.close()

    if ventana is None:
        raise RuntimeError(f"Could not load {ruta} ({cargador.errorString()}).")

    area = ventana.findChild(QMdiArea, "areaGrafos")
    if area is None:
        raise RuntimeError("ventana.ui must contain a QMdiArea named areaGrafos.")

    ventana.editor = EditorGrafos(ventana, area)
    return ventana


def banner_logo(ancho):
    original = QPixmap(str(Path(__file__).parent / "recursos" / "trazografo.png"))
    pantalla = QApplication.primaryScreen()
    ancho = min(ancho, pantalla.availableGeometry().width() - 64)
    escala = pantalla.devicePixelRatio()
    margen = 12
    alto = round((ancho - 2*margen) * original.height() / original.width()) + 2*margen
    banner = QPixmap(round(ancho * escala), round(alto * escala))
    banner.setDevicePixelRatio(escala)
    banner.fill(Qt.GlobalColor.white)
    with QPainter(banner) as pintor:
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pintor.drawPixmap(QRectF(margen, margen, ancho - 2*margen, alto - 2*margen),
                          original, QRectF(original.rect()))
    return banner


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(NOMBRE_APLICACION)
    app.setApplicationVersion(VERSION_APLICACION)
    bienvenida = QSplashScreen(banner_logo(560))
    bienvenida.setAccessibleName(NOMBRE_APLICACION)
    bienvenida.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
    bienvenida.show()
    app.processEvents()
    ventana = crear_ventana()

    def abrir_editor():
        ventana.show()
        bienvenida.finish(ventana)
        ventana.editor.recuperacion.recuperar()
        if not ventana.editor.area.subWindowList():
            ventana.editor.nuevo_grafo()

    QTimer.singleShot(1100, abrir_editor)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
