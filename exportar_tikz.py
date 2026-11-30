from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QFontInfo
from PySide6.QtWidgets import QFileDialog, QMessageBox

from adornos import LineaLibre, TextoLibre
from aristas import Arista
from nodos import Nodo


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

    if nodo.forma == "cuadrado":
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
    return rf"  \node[inner sep=0pt, text={color}, font={{{fuente}}}] at {posicion} {{{texto}}};"


def dibujar_trazo(trazo, colores):
    camino = trazo.mapToScene(trazo.path())
    if camino.isEmpty():
        return []
    opciones = ", ".join(opciones_contorno(trazo.pen(), colores))
    comandos = [rf"  \path[{opciones}] {trazado_tikz(camino)};"]
    if trazo.puntas:
        color = nombre_color(trazo.pen().color(), colores)
        for punta in trazo.puntas:
            vertices = [trazo.mapToScene(punto) for punto in punta]
            contorno = " -- ".join(coordenada(punto.x(), punto.y()) for punto in vertices)
            comandos.append(rf"  \path[fill={color}] {contorno} -- cycle;")
    return comandos


def generar_tikz(escena):
    colores = {}
    comandos = []

    for elemento in escena.items(Qt.SortOrder.AscendingOrder):
        if isinstance(elemento, Nodo):
            comandos.append(f"  % Nodo {elemento.numero}")
            comandos.append(dibujar_nodo(elemento, colores))
        elif isinstance(elemento, Arista):
            origen, destino = elemento.origen.numero, elemento.destino.numero
            referencia = f"Lazo en el nodo {origen}" if elemento.es_lazo else f"Arista {origen}--{destino}"
            comandos.append(f"  % {referencia}")
            comandos.extend(dibujar_trazo(elemento, colores))
        elif isinstance(elemento, LineaLibre):
            comandos.append("  % Flecha libre" if elemento.flecha else "  % Recta libre")
            comandos.extend(dibujar_trazo(elemento, colores))
            continue
        elif isinstance(elemento, TextoLibre):
            comandos.append("  % Texto libre")
        else:
            continue

        if elemento.etiqueta.text():
            comandos.append(dibujar_etiqueta(elemento.etiqueta, colores))

    unidad = puntos(1)
    lineas = [
        r"% Requiere \usepackage{tikz} en el preambulo.",
        rf"\begin{{tikzpicture}}[x={unidad}, y={unidad}, line cap=round, line join=bevel]",
    ]
    for nombre, rgb in sorted(colores.items()):
        lineas.append(rf"  \definecolor{{{nombre}}}{{HTML}}{{{rgb}}}")
    if colores:
        lineas.append("")
    lineas.extend(comandos)
    lineas.append(r"\end{tikzpicture}")
    return "\n".join(lineas) + "\n"


def guardar_tikz(escena, ruta):
    datos = generar_tikz(escena).encode("utf-8")
    archivo = QSaveFile(ruta)
    if not archivo.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(archivo.errorString())

    if archivo.write(datos) != len(datos):
        detalle = archivo.errorString()
        archivo.cancelWriting()
        raise OSError(detalle)
    if not archivo.commit():
        raise OSError(archivo.errorString())


def exportar_tikz(ventana, escena):
    dialogo = QFileDialog(ventana, "Exportar a TikZ")
    dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialogo.setNameFilter("Archivo LaTeX (*.tex)")
    dialogo.setDefaultSuffix("tex")
    dialogo.selectFile("grafo.tex")
    aceptado = dialogo.exec()
    rutas = dialogo.selectedFiles() if aceptado else []
    dialogo.deleteLater()
    if not rutas:
        return

    ruta = rutas[0]
    try:
        guardar_tikz(escena, ruta)
    except OSError as error:
        QMessageBox.critical(ventana, "Exportar a TikZ", f"No se pudo guardar el archivo.\n{error}")
        return

    ventana.statusBar().showMessage(f"TikZ exportado en {ruta}", 5000)
