from PySide6.QtCore import Qt
from PySide6.QtGui import QFontInfo, QFont, QFontMetrics
from PySide6.QtWidgets import QFileDialog, QMessageBox

from intercambio_tikz import proyecto
from adornos import LineaLibre, TextoLibre
from archivos_grafo import guardar_bytes
from aristas import Arista
from formas import Arco, Elipse, FiguraEditable, Poligono, Rectangulo
from nodos import Nodo
from recorrido import ROJO, color_clase, marcadores, paralela


PUNTOS_POR_PIXEL = 0.75
TEXTO_LATEX = str.maketrans({
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "#": r"\#",
    "$": r"\$",
    "%": r"\%",
    "&": r"\&",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    "|": r"\textbar{}",
    '"': r"{\ttfamily\char34\relax}",
    "\n": " ",
    "\r": " ",
    "\t": " ",
})


def numero(valor):
    texto = f"{valor:.3f}".rstrip("0").rstrip(".")
    return "0" if texto == "-0" else texto


def puntos(pixeles):
    return f"{numero(pixeles * PUNTOS_POR_PIXEL)}bp"


def coordenada(x, y):
    # En el lienzo, el eje y crece hacia abajo.
    return f"({numero(x)},{numero(-y)})"


def nombre_color(color, colores):
    rgb = color.name()[1:].upper()
    nombre = f"grafocolor{rgb}"
    colores[nombre] = rgb
    return nombre


def opciones_contorno(lapiz, colores):
    opciones = [
        f"draw={nombre_color(lapiz.color(), colores)}",
        f"line width={puntos(lapiz.widthF())}",
    ]
    if lapiz.capStyle() == Qt.PenCapStyle.FlatCap:
        opciones.append("line cap=butt")
    patron = lapiz.dashPattern()
    if patron:
        partes = (
            f"{'on' if indice % 2 == 0 else 'off'} {puntos(lapiz.widthF() * longitud)}"
            for indice, longitud in enumerate(patron)
        )
        opciones.append("dash pattern=" + " ".join(partes))
    return opciones


def dibujar_nodo(nodo, colores):
    centro = nodo.scenePos()
    x, y = centro.x(), centro.y()
    radio = nodo.tamano / 2

    if not nodo.transform().isIdentity():
        geometria = trazado_tikz(nodo.mapToScene(nodo.path())) + " -- cycle"
    elif nodo.forma == "cuadrado":
        geometria = (
            f"{coordenada(x - radio, y - radio)} rectangle "
            f"{coordenada(x + radio, y + radio)}"
        )
    elif nodo.forma == "rombo":
        vertices = [
            coordenada(x, y - radio),
            coordenada(x + radio, y),
            coordenada(x, y + radio),
            coordenada(x - radio, y),
        ]
        geometria = " -- ".join(vertices) + " -- cycle"
    else:
        geometria = f"{coordenada(x, y)} circle[radius={puntos(radio)}]"

    opciones = opciones_contorno(nodo.pen(), colores)
    opciones.append(f"fill={nombre_color(nodo.brush().color(), colores)}")
    return rf"  \path[{', '.join(opciones)}] {geometria};"


def trazado_tikz(camino):
    partes = []
    indice = 0
    while indice < camino.elementCount():
        elemento = camino.elementAt(indice)
        punto = coordenada(elemento.x, elemento.y)

        if elemento.isMoveTo():
            partes.append(punto)
        elif elemento.isLineTo():
            partes.append(f"-- {punto}")
        elif elemento.isCurveTo():
            # QPainterPath guarda las curvas cuadraticas como segmentos cubicos.
            segundo_control = camino.elementAt(indice + 1)
            destino = camino.elementAt(indice + 2)
            control = coordenada(segundo_control.x, segundo_control.y)
            fin = coordenada(destino.x, destino.y)
            partes.append(f".. controls {punto} and {control} .. {fin}")
            indice += 2

        indice += 1

    return " ".join(partes)


def dibujar_etiqueta(etiqueta, colores):
    centro = etiqueta.mapToScene(etiqueta.boundingRect().center())
    posicion = coordenada(centro.x(), centro.y())
    if etiqueta.formato == "latex":
        texto = rf"\({etiqueta.expresion_latex()}\)"
    else:
        texto = etiqueta.text().translate(TEXTO_LATEX)
    tamano = QFontInfo(etiqueta.font()).pixelSize()
    fuente = rf"\sffamily\fontsize{{{puntos(tamano)}}}{{{puntos(1.2 * tamano)}}}\selectfont"
    color = nombre_color(etiqueta.brush().color(), colores)
    rotacion = f", rotate={numero(-etiqueta.rotation())}" if etiqueta.rotation() else ""
    matriz = etiqueta.sceneTransform()
    if not etiqueta.transform().isIdentity() or isinstance(etiqueta.parentItem(), Nodo) and not etiqueta.parentItem().transform().isIdentity():
        # TikZ tiene el eje vertical invertido respecto al lienzo.
        valores = (matriz.m11(), -matriz.m12(), -matriz.m21(), matriz.m22())
        rotacion = ", cm={" + ",".join(f"{v:.8f}" for v in valores) + ",(0,0)}"
    return rf"  \node[inner sep=0pt, text={color}, font={{{fuente}}}{rotacion}] at {posicion} {{{texto}}};"


def dibujar_trazo(trazo, colores):
    camino = trazo.mapToScene(trazo.path())
    if camino.isEmpty():
        return []
    opciones = ", ".join(opciones_contorno(trazo.pen(), colores))
    if isinstance(trazo, Arista) and trazo.matematica():
        return [rf"  \path[{opciones}] {trazado_tikz(p)};" for p in trazo.trazos_math if not p.isEmpty()]
    comandos = [rf"  \path[{opciones}] {trazado_tikz(camino)};"]
    if trazo.puntas:
        color = nombre_color(trazo.pen().color(), colores)
        for punta in trazo.puntas:
            vertices = [trazo.mapToScene(punto) for punto in punta]
            contorno = " -- ".join(coordenada(punto.x(), punto.y()) for punto in vertices)
            if trazo.forma_punta == "abierta":
                ancho = puntos(trazo.pen().widthF())
                comandos.append(rf"  \path[draw={color}, line width={ancho}, line join=round] {contorno};")
            else:
                comandos.append(rf"  \path[fill={color}] {contorno} -- cycle;")
    return comandos


def dibujar_forma(forma, colores):
    opciones = opciones_contorno(forma.pen(), colores)
    opciones.append("line join=round")
    tinta = forma.pen().color()
    if tinta.alpha() < 255:
        opciones.append(f"draw opacity={numero(tinta.alphaF())}")
    if forma.tiene_relleno:
        relleno = forma.color_relleno
        opciones.extend((f"fill={nombre_color(relleno, colores)}", "even odd rule"))
        if relleno.alpha() < 255:
            opciones.append(f"fill opacity={numero(relleno.alphaF())}")
    if not forma.transform().isIdentity():
        trazado = trazado_tikz(forma.mapToScene(forma.path()))
        if forma.cerrada:
            trazado += " -- cycle"
    elif isinstance(forma, Elipse):
        centro = forma.scenePos()
        posicion = coordenada(centro.x(), centro.y())
        if forma.circular:
            trazado = f"{posicion} circle[radius={puntos(forma.radio_x)}]"
        else:
            trazado = (
                f"{posicion} ellipse[x radius={puntos(forma.radio_x)}, "
                f"y radius={puntos(forma.radio_y)}]"
            )
    elif isinstance(forma, Rectangulo):
        marco = forma.marco()
        inicio = forma.mapToScene(marco.topLeft())
        fin = forma.mapToScene(marco.bottomRight())
        trazado = f"{coordenada(inicio.x(), inicio.y())} rectangle {coordenada(fin.x(), fin.y())}"
    elif isinstance(forma, Arco):
        inicio = forma.mapToScene(forma.punto_angular(forma.inicio))
        trazado = (
            f"{coordenada(inicio.x(), inicio.y())} arc[start angle={numero(forma.inicio)}, "
            f"delta angle={numero(forma.barrido)}, radius={puntos(forma.radio)}]"
        )
        if forma.cerrada:
            if abs(forma.barrido) < 360:
                centro = forma.scenePos()
                trazado = f"{coordenada(centro.x(), centro.y())} -- {trazado}"
            trazado += " -- cycle"
    elif isinstance(forma, Poligono):
        vertices = [forma.mapToScene(punto) for punto in forma.puntos]
        trazado = " -- ".join(coordenada(punto.x(), punto.y()) for punto in vertices)
        if forma.cerrada:
            trazado += " -- cycle"
    else:
        trazado = trazado_tikz(forma.mapToScene(forma.path()))
        if forma.cerrada:
            trazado += " -- cycle"
    return rf"  \path[{', '.join(opciones)}] {trazado};"


def dibujar_resultado(escena, recorrido, colores):
    nodos, aristas, clases = recorrido
    comandos = ["  % Algorithm result"]
    rojo = nombre_color(ROJO, colores)
    if aristas:
        marco = escena.itemsBoundingRect().adjusted(-10, -10, 10, 10)
        comandos.append(r"  \begin{scope}[even odd rule]")
        contornos = [f"{coordenada(marco.left(), marco.top())} rectangle "
                     f"{coordenada(marco.right(), marco.bottom())}"]
        for nodo in dict.fromkeys([*nodos, *(n for a in aristas for n in (a.origen, a.destino))]):
            contornos.append(trazado_tikz(nodo.mapToScene(nodo.path())) + " -- cycle")
        comandos.append(r"    \clip " + "\n      ".join(contornos) + ";")
        for arista in dict.fromkeys(aristas):
            curva = paralela(arista.mapToScene(arista.path()), 4.5 + arista.pen().widthF() / 2)
            if not curva.isEmpty():
                comandos.append(rf"    \draw[{rojo}, line width={puntos(2.8)}, line join=round] {trazado_tikz(curva)};")
        comandos.append(r"  \end{scope}")
    fuente = QFont()
    fuente.setPixelSize(12)
    fuente.setBold(True)
    for nodo, texto, rect in marcadores(escena, nodos, QFontMetrics(fuente)):
        if nodo in clases:
            color = nombre_color(color_clase(clases[nodo]), colores)
            comandos.append(rf"  \draw[{color}, line width={puntos(4)}] {trazado_tikz(nodo.mapToScene(nodo.path()))} -- cycle;")
        centro = rect.center()
        comandos.append(
            rf"  \node[fill={rojo}, draw=white, text=white, line width={puntos(1.8)}, "
            rf"minimum width={puntos(rect.width())}, minimum height={puntos(rect.height())}, "
            rf"rounded corners={puntos(10.5)}, inner sep=0pt, font={{\sffamily\bfseries\fontsize{{9bp}}{{10bp}}\selectfont}}] "
            rf"at {coordenada(centro.x(), centro.y())} {{{texto}}};"
        )
    return comandos


def generar_tikz(escena, recorrido=None, editable=True):
    colores = {}
    comandos = []

    for elemento in escena.items(Qt.SortOrder.AscendingOrder):
        if isinstance(elemento, Nodo):
            comandos.append(f"  % Node {elemento.numero}")
            if elemento.forma != "formula":
                comandos.append(dibujar_nodo(elemento, colores))
        elif isinstance(elemento, Arista):
            origen, destino = elemento.origen.numero, elemento.destino.numero
            referencia = f"Loop at node {origen}" if elemento.es_lazo else f"Edge {origen}--{destino}"
            comandos.append(f"  % {referencia}")
            comandos.extend(dibujar_trazo(elemento, colores))
            if elemento.mostrar_peso:
                comandos.append(dibujar_etiqueta(elemento.etiqueta_peso, colores))
        elif isinstance(elemento, LineaLibre):
            comandos.append("  % Arrow" if elemento.flecha else "  % Line")
            comandos.extend(dibujar_trazo(elemento, colores))
            continue
        elif isinstance(elemento, FiguraEditable):
            if isinstance(elemento, Elipse):
                nombre = "Circle" if elemento.circular else "Ellipse"
            elif isinstance(elemento, Rectangulo):
                nombre = "Rectangle"
            elif isinstance(elemento, Arco):
                nombre = "Pie sector" if elemento.cerrada else "Circular arc"
            elif isinstance(elemento, Poligono):
                nombre = "Closed polygon" if elemento.cerrada else "Open polygon"
            else:
                nombre = "Freehand shape"
            comandos.append(f"  % {nombre}")
            comandos.append(dibujar_forma(elemento, colores))
            continue
        elif isinstance(elemento, TextoLibre):
            comandos.append("  % Text")
        else:
            continue

        if elemento.etiqueta.text():
            comandos.append(dibujar_etiqueta(elemento.etiqueta, colores))

    if recorrido is not None:
        comandos.extend(dibujar_resultado(escena, recorrido, colores))

    unidad = puntos(1)
    lineas = [
        r"% Requires \usepackage{tikz} in the preamble.",
        rf"\begin{{tikzpicture}}[x={unidad}, y={unidad}, line cap=round, line join=bevel]",
    ]
    for nombre, rgb in sorted(colores.items()):
        lineas.append(rf"  \definecolor{{{nombre}}}{{HTML}}{{{rgb}}}")
    if colores:
        lineas.append("")
    lineas.extend(comandos)
    lineas.append(r"\end{tikzpicture}")
    return "\n".join(lineas) + "\n" + (proyecto(escena) if editable else "")


def guardar_tikz(escena, ruta):
    guardar_bytes(ruta, generar_tikz(escena).encode("utf-8"))


def elegir_destino_tikz(padre, guardar, confirmar):
    dialogo = QFileDialog(padre, "Export to TikZ")
    dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialogo.setNameFilter("LaTeX file (*.tex)")
    dialogo.setDefaultSuffix("tex")
    dialogo.selectFile("grafo.tex")
    aceptado = dialogo.exec()
    rutas = dialogo.selectedFiles() if aceptado else []
    dialogo.deleteLater()
    if not rutas:
        return

    ruta = rutas[0]
    try:
        guardar(ruta)
    except OSError as error:
        QMessageBox.critical(padre, "Export to TikZ", f"Could not save the file.\n{error}")
        return

    confirmar(f"TikZ exported to {ruta}")


def exportar_tikz(ventana, escena):
    elegir_destino_tikz(
        ventana,
        lambda ruta: guardar_tikz(escena, ruta),
        lambda mensaje: ventana.statusBar().showMessage(mensaje, 5000),
    )


def mostrar_tikz(ventana, escena, recorrido=None, reproductor=None):
    from dialogo_latex import DialogoLatex
    dialogo = DialogoLatex(ventana, escena, recorrido, reproductor)
    dialogo.exec()
    dialogo.deleteLater()
