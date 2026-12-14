from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from defusedxml.common import DefusedXmlException
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QInputDialog, QLabel, QMessageBox,
    QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
)
from shiboken6 import isValid

from algoritmos import BFS, CODIGO, DFS, DIJKSTRA, EXTREMOS, FLUJO, Paso, pasos_algoritmo
from reproductor import Reproductor
from archivos_grafo import capturar_propiedades
from dialogo_aristas import DialogoAristas
from dialogo_latex import ImportarLatex
from intercambio_tikz import importar_tikz
from dialogo_operaciones import DialogoOperaciones
from estilos import aplicar_estilo, crear_estilo, guardar_estilos, leer_estilos
from exportar_vector import guardar_vector
from exportar_tikz import mostrar_tikz
from galeria import Galeria
from idioma import tr
from distribucion import fuerzas, reducir_cruces, renumerar
from matriz import EditorMatriz
from laboratorio import Laboratorio
from graphml import guardar_graphml, importar_graphml
from lista_aristas import abrir_tabla
from nodos import Nodo
from organizacion import (
    CLAVE_BLOQUEADO, CLAVE_GRUPO, MOVIBLE, bloquear, grupo, ordenar_capa, siguiente_grupo,
)
from red import (
    ESPACIO_NODOS, FAMILIA_ALEATORIA, FAMILIAS, Red, generar_familia,
    posiciones_circulo, posiciones_columnas, texto_numero,
)


NOMBRES_FAMILIAS = {
    "Camino": "Path",
    "Ciclo": "Cycle",
    "Completo": "Complete",
    "Bipartito completo": "Complete Bipartite",
    FAMILIA_ALEATORIA: "Random",
}
NOMBRES_ELEMENTOS = {
    "arista": "Edge",
    "texto": "Text",
    "linea": "Line or arrow",
    "forma": "Freehand shape",
    "elipse": "Circle or ellipse",
    "rectangulo": "Rectangle",
    "arco": "Circular arc",
    "poligono": "Polygon",
}


def nombre_nodo(nodo):
    etiqueta = nodo.etiqueta.text().replace("\n", " ").replace("\r", " ").strip()
    return f"v{nodo.numero} ({etiqueta})" if etiqueta and etiqueta != str(nodo.numero) else f"v{nodo.numero}"


def latex_matriz(red, indice):
    filas, columnas, datos = red.matrices(indice)
    orden = ", ".join(nombre_nodo(red.nodos[n]) for n in filas)
    if indice == 0:
        leyenda = f"% Vertices (rows and columns) - {orden}"
    else:
        aristas = ", ".join(
            f"{e}: v{a}{' -> ' if dirigida else ' -- '}v{b}"
            for e, a, b, dirigida in red.columnas
        )
        leyenda = f"% Vertices (rows) - {orden}\n% Edges (columns) - {aristas}"
    if not filas or not columnas:
        return f"{leyenda}\n\\[\n\\mbox{{Empty matrix}} \\quad ({len(filas)} \\times {len(columnas)})\n\\]"
    renglones = [" & ".join(map(str, fila)) for fila in datos]
    matriz = (" " + r"\\" + "\n").join(renglones)
    alineacion = "r" * len(columnas)
    return (
        leyenda + f"\n\\[\n\\left(\\begin{{array}}{{{alineacion}}}\n"
        + matriz + "\n\\end{array}\\right)\n\\]"
    )


class Herramientas:
    def __init__(self, editor, archivo, guardar, cerrar, edicion, menu_grafo, menu_vista):
        self.editor = editor
        self.ventana = editor.ventana
        self.acciones = []

        importar_tex = archivo.addAction("Import TrazoGrafo TikZ…", self.importar_latex)
        archivo.insertAction(guardar, importar_tex)
        importar = archivo.addAction("Import GraphML\u2026", self.importar)
        archivo.insertAction(guardar, importar)
        lista = archivo.addAction("Import Edge List (CSV or Excel)\u2026", self.importar_lista)
        archivo.insertAction(guardar, lista)
        exportar = archivo.addMenu("Export to Other Formats")
        archivo.insertMenu(cerrar, exportar)
        self.exportar_resultado = archivo.addAction("Export Algorithm Result to TikZ…", self.tikz_resultado)
        archivo.insertAction(cerrar, self.exportar_resultado)
        archivo.aboutToShow.connect(self.actualizar_exportacion)
        for formato in ("svg", "pdf", "graphml"):
            self.accion(exportar, ("GraphML" if formato == "graphml" else formato.upper()) + "\u2026", lambda f=formato: self.exportar(f))

        organizacion = edicion.addMenu("Groups and Layers")
        self.accion(organizacion, "Group", self.agrupar, "Ctrl+G",
                    lambda s: sum(bool(item.flags() & MOVIBLE) for item in s) >= 2)
        self.accion(organizacion, "Ungroup", self.desagrupar, "Ctrl+Shift+G", lambda s: any(map(grupo, s)))
        organizacion.addSeparator()
        self.accion(organizacion, "Bring to Front", lambda: self.capa(True), condicion=bool)
        self.accion(organizacion, "Send to Back", lambda: self.capa(False), condicion=bool)
        organizacion.addSeparator()
        self.accion(organizacion, "Lock Selection", self.bloquear, condicion=bool)
        self.accion(organizacion, "Unlock Items\u2026", self.desbloquear)
        estilos = edicion.addMenu("Styles")
        self.accion(estilos, "Save Selection Style\u2026", self.guardar_estilo,
                    condicion=lambda s: len(s) == 1)
        self.accion(estilos, "Apply Style to Selection\u2026", self.aplicar_estilo, condicion=bool)
        self.accion(estilos, "Delete Style\u2026", self.eliminar_estilo)

        menu_grafo.addAction("Generate Graph\u2026", self.generar)
        menu_grafo.addAction("Special Graph Library…", self.biblioteca)
        self.accion(menu_grafo, "Graph Operations…", self.operaciones)
        self.accion(menu_grafo, "Graph theory laboratory…", self.laboratorio)
        self.accion(menu_grafo, "View and Copy LaTeX Matrices\u2026", self.matrices)
        menu_grafo.addAction("Matrix editor…", self.editar_matriz)
        self.accion(menu_grafo, "Renumber vertices…", self.renumerar)
        self.accion(menu_grafo, "Force-directed layout", lambda: self.ajustar(False))
        self.accion(menu_grafo, "Reduce crossings", lambda: self.ajustar(True))
        self.accion(menu_grafo, "Graph Layout\u2026", self.distribuir)
        menu_grafo.addSeparator()
        self.accion(menu_grafo, "Highlight Neighbors and Show Degrees", self.vecinos,
                    condicion=lambda s: len(s) == 1 and isinstance(s[0], Nodo))
        self.accion(menu_grafo, "Shortest Path (Dijkstra)…", lambda: self.animar(DIJKSTRA))
        algoritmos = menu_grafo.addMenu("Animated Algorithms")
        for nombre in CODIGO:
            self.accion(algoritmos, nombre + "…", lambda n=nombre: self.animar(n))

        self.accion(menu_vista, "Zoom In", lambda: self.vista.zoom(1.25), "Ctrl+=")
        self.accion(menu_vista, "Zoom Out", lambda: self.vista.zoom(0.8), "Ctrl+-")
        self.accion(menu_vista, "Fit Drawing", lambda: self.vista.encuadrar(), "Ctrl+0")
        self.accion(menu_vista, "Actual Size", lambda: self.vista.tamano_real(), "Ctrl+1")
        self.accion(menu_vista, "Clear Highlights", lambda: self.vista.limpiar_resaltado())

    @property
    def escena(self):
        return self.editor.escena

    @property
    def vista(self):
        return self.escena.views()[0]

    def accion(self, menu, texto, funcion, atajo=None, condicion=None):
        accion = menu.addAction(texto)
        accion.triggered.connect(lambda marcado=False: funcion())
        if atajo:
            accion.setShortcut(QKeySequence(atajo))
        self.acciones.append((accion, condicion))

    def actualizar(self, escena, seleccion):
        for accion, condicion in self.acciones:
            if isValid(accion):
                accion.setEnabled(escena is not None and (condicion is None or condicion(seleccion)))

    def mensaje(self, texto):
        self.editor.estado.showMessage(texto, 7000)

    def error(self, titulo, error):
        QMessageBox.warning(self.ventana, titulo, str(error))

    def seleccion(self):
        return self.escena.selectedItems()

    def agrupar(self):
        elegidos = [item for item in self.seleccion() if item.flags() & MOVIBLE]
        identificador = siguiente_grupo(self.escena)
        for item in elegidos:
            item.setData(CLAVE_GRUPO, identificador)
        self.escena.actualizar_grupos()
        self.editor.actualizar_seleccion()
        self.escena.historial.registrar("Group items")
        self.mensaje(f"Grouped {len(elegidos)} items.")

    def desagrupar(self):
        identificadores = {grupo(item) for item in self.seleccion()} - {0}
        for item in self.escena.items():
            if grupo(item) in identificadores:
                item.setData(CLAVE_GRUPO, None)
        self.escena.historial.registrar("Ungroup items")
        self.editor.actualizar_seleccion()

    def capa(self, arriba):
        seleccion = set(self.seleccion())
        if seleccion:
            ordenar_capa(self.escena, seleccion, arriba)
            self.escena.historial.registrar("Reorder layers")

    def bloquear(self):
        seleccion = self.seleccion()
        with QSignalBlocker(self.escena):
            for item in seleccion:
                bloquear(item, True)
        self.escena.selectionChanged.emit()
        self.escena.historial.registrar("Lock items")
        self.mensaje(f"Locked {len(seleccion)} items.")

    def desbloquear(self):
        objetos = [item for item in self.escena.items() if item.data(CLAVE_BLOQUEADO)]
        if not objetos:
            self.mensaje("There are no locked items.")
            return
        opciones = ["All"]
        for i, item in enumerate(objetos, 1):
            datos = capturar_propiedades(item)
            descripcion = nombre_nodo(item) if isinstance(item, Nodo) else NOMBRES_ELEMENTOS[datos["tipo"]]
            opciones.append(f"{i}. {descripcion}")
        opcion, ok = QInputDialog.getItem(self.ventana, "Unlock", "Items", opciones, 0, False)
        if ok:
            elegidos = objetos if opcion == opciones[0] else [objetos[opciones.index(opcion) - 1]]
            for item in elegidos:
                bloquear(item, False)
            self.escena.historial.registrar("Unlock items")
            self.mensaje(f"Unlocked {len(elegidos)} items.")

    def guardar_estilo(self):
        item, = self.seleccion()
        nombre, ok = QInputDialog.getText(self.ventana, "Save Style", "Name")
        nombre = nombre.strip()
        if not ok or not nombre:
            return
        estilos = leer_estilos()
        if nombre in estilos and QMessageBox.question(
            self.ventana, "Update Style", f"Replace the style \u201c{nombre}\u201d?"
        ) != QMessageBox.StandardButton.Yes:
            return
        estilos[nombre] = crear_estilo(item)
        self.persistir_estilos(estilos)

    def persistir_estilos(self, estilos):
        try:
            guardar_estilos(estilos)
        except OSError as error:
            self.error("Styles", error)

    def escoger_estilo(self, estilos, titulo):
        if not estilos:
            self.mensaje("There are no saved styles for this selection.")
            return None
        nombre, ok = QInputDialog.getItem(self.ventana, titulo, "Style", sorted(estilos), 0, False)
        return nombre if ok else None

    def aplicar_estilo(self):
        items = [(item, capturar_propiedades(item)["tipo"]) for item in self.seleccion()]
        tipos = {tipo for _, tipo in items}
        estilos = {nombre: datos for nombre, datos in leer_estilos().items() if datos["tipo"] in tipos}
        nombre = self.escoger_estilo(estilos, "Apply Style")
        if nombre:
            datos = estilos[nombre]
            for item, tipo in items:
                if tipo == datos["tipo"]:
                    aplicar_estilo(item, datos)
            self.escena.historial.registrar("Apply style")
            self.editor.actualizar_seleccion()

    def eliminar_estilo(self):
        estilos = leer_estilos()
        nombre = self.escoger_estilo(estilos, "Delete Style")
        if nombre and QMessageBox.question(
            self.ventana, "Delete Style", f"Delete the style \u201c{nombre}\u201d?"
        ) == QMessageBox.StandardButton.Yes:
            del estilos[nombre]
            self.persistir_estilos(estilos)

    def generar(self):
        dialogo = QDialog(self.ventana)
        dialogo.setWindowTitle("Generate Graph")
        formulario = QFormLayout(dialogo)
        familia = QComboBox()
        for clave in FAMILIAS:
            familia.addItem(NOMBRES_FAMILIAS[clave], clave)
        n, m = QSpinBox(), QSpinBox()
        for campo in (n, m):
            campo.setRange(1, 250)
            campo.setValue(5)
        formulario.addRow("Family", familia)
        formulario.addRow("Vertices (n)", n)
        formulario.addRow("Second set (m)", m)
        probabilidad = QDoubleSpinBox()
        probabilidad.setRange(0, 1)
        probabilidad.setDecimals(4)
        probabilidad.setSingleStep(0.05)
        probabilidad.setValue(0.3)
        probabilidad.setToolTip("A probability of 0 leaves all nodes isolated. A probability of 1 connects every pair.")
        formulario.addRow("Connection probability (0 to 1)", probabilidad)

        def configurar():
            n.setMinimum(3 if familia.currentData() == "Ciclo" else 1)
            formulario.setRowVisible(m, familia.currentData() == "Bipartito completo")
            formulario.setRowVisible(probabilidad, familia.currentData() == FAMILIA_ALEATORIA)

        familia.currentIndexChanged.connect(configurar)
        configurar()
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botones.accepted.connect(dialogo.accept)
        botones.rejected.connect(dialogo.reject)
        formulario.addRow(botones)
        if not dialogo.exec():
            return

        nombre = familia.currentData()
        posiciones, enlaces = generar_familia(nombre, n.value(), m.value(), probabilidad.value())
        if len(enlaces) > 5000:
            self.error("Generate Graph", "The requested graph exceeds 5,000 edges.")
            return
        titulo = f"{familia.currentText()} {n.value()}"
        if nombre == "Bipartito completo":
            titulo += f", {m.value()}"
        self.crear_generado(titulo, posiciones, enlaces)

    def biblioteca(self):
        dialogo = Galeria(self.ventana)
        if dialogo.exec():
            self.crear_generado(dialogo.documento, *dialogo.datos)
        dialogo.deleteLater()

    def laboratorio(self):
        dialogo = Laboratorio(self.editor)
        if dialogo.exec():
            dialogo.crear_plano()
        dialogo.deleteLater()

    def operaciones(self):
        dialogo = DialogoOperaciones(self.editor)
        if dialogo.exec():
            self.crear_generado(dialogo.titulo, *dialogo.datos)
        dialogo.deleteLater()

    def crear_generado(self, titulo, posiciones, enlaces, etiquetas=None, dirigidas=False):
        vista = self.editor.crear_vista()
        escena = vista.scene()
        self.poblar(escena, posiciones, enlaces, etiquetas, dirigidas)
        escena.historial.registrar("Generate graph")
        self.editor.mostrar_documento(vista, titulo)
        vista.encuadrar()

    @staticmethod
    def poblar(escena, posiciones, enlaces, etiquetas=None, dirigidas=False, pesos=None):
        nodos = []
        for i, posicion in enumerate(posiciones):
            nodo = Nodo(escena.siguiente_numero + i)
            nodo.setPos(posicion)
            if etiquetas is not None:
                nodo.cambiar_etiqueta(etiquetas[i], "texto")
            escena.addItem(nodo)
            nodos.append(nodo)
        escena.siguiente_numero += len(nodos)
        for indice, (a, b) in enumerate(enlaces):
            i, j = sorted((a, b))
            arista = escena.insertar_arista(nodos[i], nodos[j], invertida=dirigidas and a > b)
            if dirigidas:
                arista.cambiar_sentido("destino")
            if pesos is not None:
                arista.cambiar_peso(pesos[indice], True)
        for paralelas in escena.aristas_por_par.values():
            paralelas[0].distribuir_rectas()

    def matrices(self):
        red = Red(self.escena)
        dialogo = QDialog(self.ventana)
        dialogo.setWindowTitle("LaTeX Matrices")
        dialogo.resize(720, 450)
        contenido = QVBoxLayout(dialogo)
        opciones = QComboBox()
        opciones.addItems(["Adjacency", "Incidence"])
        texto = QPlainTextEdit()
        texto.setReadOnly(True)
        texto.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        copiar = botones.addButton("Copy LaTeX", QDialogButtonBox.ButtonRole.ActionRole)
        botones.rejected.connect(dialogo.reject)
        aviso = QLabel()
        for widget in (opciones, texto, aviso, botones):
            contenido.addWidget(widget)

        def mostrar(indice):
            dimensiones = len(red.nodos) * (len(red.columnas) if indice else len(red.nodos))
            disponible = dimensiones <= 1000000
            copiar.setEnabled(disponible)
            aviso.clear()
            texto.setPlainText(latex_matriz(red, indice) if disponible else "The matrix exceeds one million cells.")

        def copiar_latex():
            QApplication.clipboard().setText(texto.toPlainText())
            aviso.setText("LaTeX copied to the clipboard.")

        opciones.currentIndexChanged.connect(mostrar)
        copiar.clicked.connect(copiar_latex)
        mostrar(0)
        dialogo.exec()

    def editar_matriz(self):
        dialogo = EditorMatriz(self.ventana, Red(self.escena) if self.escena is not None else None)
        if dialogo.exec():
            self.crear_generado(tr("Adjacency"), *dialogo.datos)
        dialogo.deleteLater()

    def renumerar(self):
        dialogo = QDialog(self.ventana)
        dialogo.setWindowTitle(tr("Renumber vertices"))
        form = QFormLayout(dialogo)
        inicio = QSpinBox()
        inicio.setRange(1, 1000000)
        reemplazar = QCheckBox(tr("Replace custom labels"))
        form.addRow(tr("First number"), inicio)
        form.addRow(reemplazar)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botones.accepted.connect(dialogo.accept)
        botones.rejected.connect(dialogo.reject)
        form.addRow(botones)
        if dialogo.exec():
            renumerar(self.escena, inicio.value(), reemplazar.isChecked())
            self.editor.actualizar_seleccion()
        dialogo.deleteLater()

    def ajustar(self, minimizar):
        red = Red(self.escena)
        if not red.nodos:
            self.mensaje(tr("Add a vertex to begin."))
            return
        espacio = max(ESPACIO_NODOS, max(n.tamano for n in red.nodos.values()) + 36)
        if minimizar:
            if len(red.aristas) > 500:
                self.mensaje(tr("Crossing reduction supports up to 500 edges."))
                return
            posiciones, antes, despues = reducir_cruces(red, espacio)
            self.mensaje(f"{tr('Straight-line crossings')} · {antes} → {despues}")
            if antes == despues:
                return
        else:
            if len(red.nodos) > 500:
                self.mensaje(tr("Force layout supports up to 500 vertices."))
                return
            posiciones = fuerzas(red, espacio)
        self.aplicar_distribucion(red, posiciones)

    def distribuir(self):
        red = Red(self.escena)
        if not red.nodos:
            self.mensaje("Add or import vertices to apply a layout.")
            return
        opciones = ["Circular", tr("Two columns"), tr("Levels from a root")]
        opcion, ok = QInputDialog.getItem(self.ventana, tr("Graph Layout"), tr("Layout"), opciones, 0, False)
        if not ok:
            return
        espacio = max(ESPACIO_NODOS, max(n.tamano for n in red.nodos.values()) + 36)
        cantidad = len(red.nodos)
        if opcion == opciones[2]:
            nodos = list(red.nodos.values())
            nombres = list(map(nombre_nodo, nodos))
            seleccion = self.seleccion()
            sugerido = nodos.index(seleccion[0]) if len(seleccion) == 1 and seleccion[0] in nodos else 0
            raiz, ok = QInputDialog.getItem(self.ventana, "Layout by Levels", "Root", nombres, sugerido, False)
            if not ok:
                return
            posiciones = red.posiciones_niveles(nodos[nombres.index(raiz)].numero, espacio)
        elif opcion == opciones[0]:
            posiciones = dict(zip(red.nodos, posiciones_circulo(cantidad, espacio), strict=True))
        else:
            mitad = (cantidad + 1) // 2
            posiciones = dict(zip(red.nodos, posiciones_columnas(mitad, cantidad - mitad, espacio), strict=True))
        self.aplicar_distribucion(red, posiciones)

    def aplicar_distribucion(self, red, posiciones):
        for numero, posicion in posiciones.items():
            nodo = red.nodos[numero]
            if not nodo.data(CLAVE_BLOQUEADO):
                nodo.mover_con_grupo(posicion)
        self.escena.historial.registrar("Apply graph layout")
        self.vista.encuadrar()

    def vecinos(self):
        nodo, = self.seleccion()
        red = Red(self.escena)
        n = nodo.numero
        conexiones = red.incidencia(n)
        vecinos = sorted({v for v, _ in conexiones})
        self.vista.resaltar([nodo, *(red.nodos[v] for v in vecinos), *(arista for _, arista in conexiones)])
        detalle = f"Undirected degree {len(red.sin_direccion[n])}"
        if any(red.salidas.values()):
            detalle += f"  |  In-degree {len(red.entradas[n])}  |  Out-degree {len(red.salidas[n])}"
        self.mensaje(f"{nombre_nodo(nodo)}  |  Neighbors {len(vecinos)}  |  {detalle}")

    def animar(self, nombre):
        red = Red(self.escena)
        if not red.nodos:
            self.mensaje("Add or import vertices first.")
            return
        extremos = []
        if nombre in EXTREMOS or nombre in (BFS, DFS):
            dialogo = QDialog(self.ventana)
            dialogo.setWindowTitle(nombre)
            formulario = QFormLayout(dialogo)
            if nombre == FLUJO:
                formulario.addRow(QLabel("Edge weights are used as capacities."))
            campos = []
            for titulo in (("Source", "Target") if nombre in EXTREMOS else ("Start",)):
                campo = QComboBox()
                for numero, nodo in red.nodos.items():
                    campo.addItem(nombre_nodo(nodo), numero)
                if titulo == "Target":
                    campo.setCurrentIndex(campo.count() - 1)
                formulario.addRow(titulo, campo)
                campos.append(campo)
            botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
            botones.accepted.connect(dialogo.accept)
            botones.rejected.connect(dialogo.reject)
            formulario.addRow(botones)
            if not dialogo.exec():
                return
            extremos = [campo.currentData() for campo in campos]
        try:
            pasos = list(pasos_algoritmo(red, nombre, *extremos))
            pasos.insert(0, Paso(CODIGO[nombre][0], tuple(extremos[:1]), reemplazar=True))
            if len(pasos) > 1:
                pasos[1].reemplazar = True
        except ValueError as error:
            self.error(nombre, error)
            return
        self.vista.limpiar_resaltado()
        reproductor = Reproductor(self.ventana, self.vista, red, nombre, pasos)
        self.ventana.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, reproductor)
        self.ventana.tabifyDockWidget(self.editor.panel, reproductor)
        reproductor.show()
        reproductor.raise_()

    def actualizar_exportacion(self):
        self.exportar_resultado.setEnabled(self.escena is not None and self.vista.resultado is not None)

    def tikz_resultado(self):
        if self.vista.reproductor is not None:
            self.vista.reproductor.exportar_resultado()
        elif self.vista.resultado is not None:
            mostrar_tikz(self.ventana, self.escena, self.vista.resultado)

    def importar_latex(self):
        dialogo = ImportarLatex(self.ventana)
        while dialogo.exec():
            vista = self.editor.crear_vista()
            try:
                exacto = importar_tikz(vista.scene(), dialogo.texto.toPlainText())
                vista.scene().historial.registrar("Import TikZ")
            except (ValueError, TypeError, KeyError, OverflowError) as error:
                vista.deleteLater()
                dialogo.aviso.setText(str(error))
                continue
            self.editor.mostrar_documento(vista, "Imported TikZ")
            vista.encuadrar()
            if not exacto:
                self.mensaje("Legacy TikZ: recovered nodes and edges. Check styles, labels and weights.")
            break
        dialogo.deleteLater()

    def importar(self):
        archivo, _ = QFileDialog.getOpenFileName(
            self.ventana, "Import GraphML", "", "GraphML (*.graphml *.xml)"
        )
        if not archivo:
            return
        vista = self.editor.crear_vista()
        try:
            importar_graphml(vista.scene(), archivo)
        except (OSError, ValueError, ParseError, DefusedXmlException) as error:
            vista.deleteLater()
            self.error("Import GraphML", error)
            return
        vista.scene().historial.registrar("Import GraphML")
        self.editor.mostrar_documento(vista, Path(archivo).stem)
        vista.encuadrar()

    def importar_lista(self):
        nombre, _ = QFileDialog.getOpenFileName(
            self.ventana, "Import Edge List", "",
            "Edge lists (*.csv *.xlsx *.xlsm *.xls);;CSV (*.csv);;Excel (*.xlsx *.xlsm *.xls)",
        )
        if not nombre:
            return

        ruta = Path(nombre)
        try:
            with abrir_tabla(ruta) as (hojas, leer):
                hoja = hojas[0] if hojas else None
                if len(hojas) > 1:
                    hoja, ok = QInputDialog.getItem(self.ventana, "Import Excel", "Sheet", hojas, 0, False)
                    if not ok:
                        return
                filas = leer(hoja)
            if max(len(celdas) for _, celdas in filas) < 2:
                raise ValueError("The edge list needs two columns for the source and target of each edge.")
        except (OSError, ValueError, ParseError, DefusedXmlException, BadZipFile, KeyError) as error:
            self.error("Import Edge List", error)
            return

        dialogo = DialogoAristas(filas, self.ventana)
        if not dialogo.exec():
            return
        etiquetas, enlaces = dialogo.etiquetas, dialogo.aristas
        vista = self.editor.crear_vista()
        escena = vista.scene()
        self.poblar(
            escena, posiciones_circulo(len(etiquetas)), enlaces,
            etiquetas=etiquetas, dirigidas=dialogo.dirigidas.isChecked(), pesos=dialogo.pesos,
        )
        escena.historial.registrar("Import edge list")
        self.editor.mostrar_documento(vista, ruta.stem)
        vista.encuadrar()
        self.mensaje(f"Imported {len(etiquetas)} vertices and {len(enlaces)} edges.")

    def exportar(self, formato):
        documento = self.editor.area.activeSubWindow()
        nombre = Path(documento.ruta).stem if documento is not None and documento.ruta else "grafo"
        ruta, _ = QFileDialog.getSaveFileName(
            self.ventana, f"Export to {formato.upper()}", f"{nombre}.{formato}",
            f"{formato.upper()} (*.{formato})",
        )
        if not ruta:
            return
        if not ruta.lower().endswith(f".{formato}"):
            ruta += f".{formato}"
        try:
            if formato == "graphml":
                guardar_graphml(self.escena, ruta)
            else:
                guardar_vector(self.escena, ruta, formato)
        except (OSError, ValueError) as error:
            self.error(f"Export to {formato.upper()}", error)
            return
        self.mensaje(f"{formato.upper()} file exported.")
