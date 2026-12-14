import json
from math import isfinite
from pathlib import Path

from PySide6.QtCore import QIODevice, QPointF, QSaveFile, Qt, Signal
from PySide6.QtGui import QColor, QFontInfo, QTransform
from PySide6.QtWidgets import QMdiSubWindow, QMessageBox

from adornos import LineaLibre, TextoLibre
from aristas import FORMAS_PUNTA, POSICION_TEXTO, Arista
from formas import LADO_MINIMO_RECTANGULO, Arco, Elipse, FiguraEditable, FormaLibre, Poligono, Rectangulo
from idioma import tr
from nodos import TAMANO_MAXIMO, TAMANO_MINIMO, Nodo
from organizacion import CLAVE_BLOQUEADO, CLAVE_CAPA, CLAVE_GRUPO, bloquear, fijar_capa, grupo
from trazos import ESTILOS


FORMATO = "editor-grafos"
VERSION = 1
ESTILOS_TRAZO = {estilo.value: estilo for _, estilo in ESTILOS}
TIPOS_FIGURA = ("forma", "poligono", "elipse", "rectangulo", "arco")
TIPOS = ("nodo", "arista", "texto", "linea", *TIPOS_FIGURA)


def coordenadas(punto):
    return [punto.x(), punto.y()]


def color_guardado(color):
    return color.name(QColor.NameFormat.HexArgb)


def etiqueta_guardada(elemento):
    return {"texto": elemento.etiqueta.text(), "formato": elemento.etiqueta.formato}


def trazo_guardado(elemento):
    lapiz = elemento.pen()
    return {
        "color": color_guardado(lapiz.color()),
        "grosor": lapiz.widthF(),
        "estilo": lapiz.style().value,
    }


def capturar_elemento(item):
    registro = capturar_propiedades(item)
    if registro is not None:
        matriz = item.transform()
        if not matriz.isIdentity() and not isinstance(item, Arista):
            registro["transformacion"] = [matriz.m11(), matriz.m12(), matriz.m21(), matriz.m22()]
        if grupo(item):
            registro["grupo"] = grupo(item)
        if item.data(CLAVE_BLOQUEADO):
            registro["bloqueado"] = True
        if item.data(CLAVE_CAPA) is not None:
            registro["capa"] = item.zValue()
    return registro


def aplicar_organizacion(item, registro):
    if "transformacion" in registro:
        datos = registro["transformacion"]
        exigir(isinstance(datos, list) and len(datos) == 4 and not isinstance(item, (Arista, LineaLibre)),
               "Invalid transformation.")
        matriz = QTransform(*(real(v, "transformation") for v in datos), 0, 0)
        exigir(matriz.isInvertible(), "Invalid transformation.")
        item.setTransform(matriz)
        if isinstance(item, TextoLibre):
            centro = item.boundingRect().center()
            item.setPos(item.pos() + centro - matriz.map(centro))
        if isinstance(item, Nodo):
            item.actualizar_aristas()
    if "grupo" in registro:
        item.setData(CLAVE_GRUPO, entero(registro["grupo"], "group"))
    if "capa" in registro:
        fijar_capa(item, real(registro["capa"], "layer"))
    if booleano(registro.get("bloqueado", False), "lock state"):
        bloquear(item, True)


def capturar_propiedades(item):
    if isinstance(item, Nodo):
        return {
            "tipo": "nodo", "numero": item.numero,
            **({"celda_diagrama": list(item.celda_diagrama)} if item.celda_diagrama is not None else {}),
            "posicion": coordenadas(item.pos()),
            "forma": item.forma, "tamano": item.tamano,
            "relleno": color_guardado(item.brush().color()),
            "trazo": trazo_guardado(item), "etiqueta": etiqueta_guardada(item),
        }
    if isinstance(item, Arista):
        registro = {
            "tipo": "arista", "origen": item.origen.numero, "destino": item.destino.numero,
            "invertida": item.invertida, "sentido": item.sentido, "trazado": item.trazado,
            "curvatura": item.curvatura,
            "extension_lazo": coordenadas(item.extension_lazo) if item.es_lazo else None,
            "trazo": trazo_guardado(item), "etiqueta": etiqueta_guardada(item),
        }
        if item.peso != 1 or item.mostrar_peso:
            registro.update(peso=item.peso, mostrar_peso=item.mostrar_peso)
        if item.controles is not None:
            registro["controles"] = [coordenadas(control) for control in item.controles]
        if item.posiciones_texto:
            registro["posiciones_texto"] = {
                clave: list(ubicacion) for clave, ubicacion in item.posiciones_texto.items()
            }
        if item.forma_punta != "triangulo" or item.escala_punta != 1 or item.flecha_media:
            registro.update(forma_punta=item.forma_punta, escala_punta=item.escala_punta, flecha_media=item.flecha_media)
        return registro
    if isinstance(item, TextoLibre):
        centro = item.mapToScene(item.boundingRect().center())
        tamano = item.font().pointSize()
        if tamano <= 0:
            tamano = QFontInfo(item.font()).pointSize()
        return {
            "tipo": "texto", "centro": coordenadas(centro), "tamano_fuente": tamano,
            "color": color_guardado(item.brush().color()), "etiqueta": etiqueta_guardada(item),
        }
    if isinstance(item, LineaLibre):
        return {
            "tipo": "linea",
            "inicio": coordenadas(item.mapToScene(item.linea.p1())),
            "fin": coordenadas(item.mapToScene(item.linea.p2())),
            "flecha": item.flecha, "trazo": trazo_guardado(item),
        }
    if isinstance(item, FiguraEditable):
        registro = {
            "posicion": coordenadas(item.pos()),
            "rellena": item.rellena,
            "relleno": color_guardado(item.color_relleno),
            "trazo": trazo_guardado(item),
        }
        if isinstance(item, Elipse):
            return {
                **registro, "tipo": "elipse", "circular": item.circular,
                "radio_x": item.radio_x, "radio_y": item.radio_y,
            }
        if isinstance(item, Rectangulo):
            return {**registro, "tipo": "rectangulo", "ancho": item.ancho, "alto": item.alto}
        if isinstance(item, Arco):
            return {
                **registro, "tipo": "arco", "radio": item.radio, "inicio": item.inicio,
                "barrido": item.barrido, "cerrada": item.cerrada,
            }
        return {
            **registro, "tipo": "poligono" if isinstance(item, Poligono) else "forma",
            "puntos": [coordenadas(ancla) for ancla in item.puntos],
            "cerrada": item.cerrada,
        }
    return None


def capturar_grafo(escena, objetos=None):
    elementos = []
    for item in escena.items(Qt.SortOrder.AscendingOrder):
        registro = capturar_elemento(item)
        if registro is not None:
            elementos.append(registro)
            if objetos is not None:
                objetos.append(item)
    return {
        "formato": FORMATO,
        "version": VERSION,
        "siguiente_numero": escena.siguiente_numero,
        "elementos": elementos,
    }


def guardar_grafo(ruta, datos):
    texto = json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False)
    guardar_bytes(ruta, (texto + "\n").encode("utf-8"))


def guardar_bytes(ruta, contenido):
    archivo = QSaveFile(str(ruta))
    if not archivo.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(archivo.errorString())
    if archivo.write(contenido) != len(contenido):
        detalle = archivo.errorString()
        archivo.cancelWriting()
        raise OSError(detalle)
    if not archivo.commit():
        raise OSError(archivo.errorString())


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def leer_grafo(ruta):
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return validar_grafo(datos)


def validar_grafo(datos):
    exigir(
        isinstance(datos, dict) and datos.get("formato") == FORMATO,
        "The file does not contain a TrazoGrafo graph.",
    )
    version = datos.get("version")
    exigir(type(version) is int and version == VERSION, "Unsupported graph file version.")
    elementos = datos.get("elementos")
    exigir(isinstance(elementos, list), "The list of items is missing.")
    for item in elementos:
        exigir(isinstance(item, dict) and item.get("tipo") in TIPOS, "Unknown item type.")
    return datos


def entero(valor, nombre, minimo=1, maximo=None):
    valido = type(valor) is int and valor >= minimo and (maximo is None or valor <= maximo)
    exigir(valido, f"Invalid value for {nombre}.")
    return valor


def real(valor, nombre):
    exigir(
        type(valor) in (int, float) and isfinite(valor),
        f"Invalid numeric value for {nombre}.",
    )
    return valor


def punto(valor, nombre):
    exigir(isinstance(valor, list) and len(valor) == 2, f"Invalid point for {nombre}.")
    return QPointF(*(real(componente, nombre) for componente in valor))


def color(valor):
    exigir(isinstance(valor, str), "The color must be a string.")
    resultado = QColor(valor)
    exigir(resultado.isValid(), "Invalid color.")
    return resultado


def opcion(valor, valores, nombre):
    exigir(valor in valores, f"Invalid option for {nombre}.")
    return valor


def booleano(valor, nombre):
    exigir(type(valor) is bool, f"Invalid value for {nombre}.")
    return valor


def cargar_etiqueta(elemento, datos):
    exigir(isinstance(datos, dict), "Invalid label.")
    texto = datos["texto"]
    exigir(isinstance(texto, str), "The label must contain text.")
    formato = opcion(datos["formato"], ("texto", "latex"), "label format")
    elemento.cambiar_etiqueta(texto, formato)


def cargar_trazo(elemento, datos):
    exigir(isinstance(datos, dict), "Invalid stroke.")
    lapiz = elemento.pen()
    lapiz.setColor(color(datos["color"]))
    grosor = real(datos["grosor"], "stroke width")
    exigir(grosor > 0, "Stroke width must be positive.")
    lapiz.setWidthF(grosor)
    estilo = entero(datos["estilo"], "stroke style")
    exigir(estilo in ESTILOS_TRAZO, "Unknown stroke style.")
    lapiz.setStyle(ESTILOS_TRAZO[estilo])
    elemento.setPen(lapiz)


def cargar_nodo(datos):
    nodo = Nodo(entero(datos["numero"], "node ID"))
    nodo.setPos(punto(datos["posicion"], "node position"))
    if "celda_diagrama" in datos:
        celda = datos["celda_diagrama"]
        exigir(isinstance(celda, list) and len(celda)==2 and all(type(c) is int for c in celda),
               "Invalid diagram cell.")
        nodo.celda_diagrama = tuple(celda)
    nodo.forma = opcion(datos["forma"], ("circulo", "cuadrado", "rombo", "formula"), "shape")
    nodo.tamano = entero(datos["tamano"], "size", TAMANO_MINIMO, TAMANO_MAXIMO)
    relleno = nodo.brush()
    relleno.setColor(color(datos["relleno"]))
    nodo.setBrush(relleno)
    cargar_trazo(nodo, datos["trazo"])
    cargar_etiqueta(nodo, datos["etiqueta"])
    nodo.actualizar_forma()
    return nodo


def cargar_arista(escena, nodos, datos):
    origen = entero(datos["origen"], "source")
    destino = entero(datos["destino"], "target")
    exigir(origen in nodos and destino in nodos and origen <= destino, "Invalid edge endpoints.")
    invertida = booleano(datos["invertida"], "edge endpoint order")
    arista = escena.insertar_arista(nodos[origen], nodos[destino], invertida)
    trazados = ("lazo",) if arista.es_lazo else ("recta", "curva")
    arista.trazado = opcion(datos["trazado"], trazados, "edge path")
    arista.curvatura = real(datos["curvatura"], "curvature")
    if arista.es_lazo:
        extension = punto(datos["extension_lazo"], "loop extension")
        exigir(not extension.isNull(), "A loop must have a nonzero extension.")
        arista.extension_lazo = extension
    arista.sentido = opcion(datos["sentido"], ("ninguno", "destino", "origen", "ambos"), "edge direction")
    controles = datos.get("controles")
    if controles is not None:
        exigir(isinstance(controles, list) and len(controles) == 2, "An edge must have two B\u00e9zier controls.")
        arista.controles = tuple(punto(control, "edge control") for control in controles)
    posiciones = datos.get("posiciones_texto", {})
    exigir(isinstance(posiciones, dict), "Invalid edge text placement.")
    for clave, ubicacion in posiciones.items():
        exigir(clave in POSICION_TEXTO, "Unknown edge text.")
        exigir(isinstance(ubicacion, list) and len(ubicacion) == 3, "Invalid edge text placement.")
        posicion = real(ubicacion[0], "edge text position")
        exigir(0 <= posicion <= 1, "Edge text position must be between 0 and 100%.")
        arista.posiciones_texto[clave] = (
            posicion, real(ubicacion[1], "edge text offset"), booleano(ubicacion[2], "edge text rotation"),
        )
    arista.forma_punta = opcion(datos.get("forma_punta", "triangulo"), tuple(forma for _, forma in FORMAS_PUNTA), "arrowhead")
    arista.escala_punta = real(datos.get("escala_punta", 1), "arrowhead scale")
    exigir(0.4 <= arista.escala_punta <= 3, "Arrowhead size must be between 40 and 300%.")
    arista.flecha_media = booleano(datos.get("flecha_media", False), "midpoint arrow")
    cargar_trazo(arista, datos["trazo"])
    cargar_etiqueta(arista, datos["etiqueta"])
    arista.cambiar_peso(
        real(datos.get("peso", 1), "edge weight"),
        booleano(datos.get("mostrar_peso", False), "weight visibility"),
    )
    arista.actualizar()
    return arista


def cargar_adorno(datos):
    if datos["tipo"] == "texto":
        item = TextoLibre(punto(datos["centro"], "text center"))
        cargar_etiqueta(item, datos["etiqueta"])
        item.cambiar_fuente(entero(datos["tamano_fuente"], "font size", 1, 72))
        item.cambiar_color(color(datos["color"]))
        return item

    if datos["tipo"] in TIPOS_FIGURA:
        if datos["tipo"] == "elipse":
            circular = booleano(datos["circular"], "circle")
            radio_x = real(datos["radio_x"], "horizontal radius")
            radio_y = real(datos["radio_y"], "vertical radius")
            exigir(min(radio_x, radio_y) >= 2, "Each radius must be at least 2 px.")
            exigir(not circular or radio_x == radio_y, "The circle must have equal horizontal and vertical radii.")
            item = Elipse(radio_x, radio_y, circular)
        elif datos["tipo"] == "rectangulo":
            ancho = real(datos["ancho"], "rectangle width")
            alto = real(datos["alto"], "rectangle height")
            exigir(min(ancho, alto) >= LADO_MINIMO_RECTANGULO, "Each side must be at least 4 px.")
            item = Rectangulo(ancho, alto)
        elif datos["tipo"] == "arco":
            radio = real(datos["radio"], "arc radius")
            inicio = real(datos["inicio"], "arc start")
            barrido = real(datos["barrido"], "arc sweep")
            exigir(radio >= 2 and 0 < abs(barrido) <= 360, "Invalid arc geometry.")
            item = Arco(radio, inicio, barrido, booleano(datos["cerrada"], "pie sector"))
        else:
            cerrada = booleano(datos["cerrada"], "outline closure")
            puntos = datos["puntos"]
            minimo = 3 if cerrada else 2
            exigir(isinstance(puntos, list) and len(puntos) >= minimo, "The shape has too few points.")
            clase = Poligono if datos["tipo"] == "poligono" else FormaLibre
            item = clase([punto(valor, "shape point") for valor in puntos], cerrada)
        item.setPos(punto(datos["posicion"], "shape position"))
        item.rellena = booleano(datos["rellena"], "fill state")
        item.color_relleno = color(datos["relleno"])
        item.actualizar_relleno()
        cargar_trazo(item, datos["trazo"])
        return item

    inicio = punto(datos["inicio"], "stroke start")
    fin = punto(datos["fin"], "stroke end")
    exigir(inicio != fin, "A line must have distinct endpoints.")
    item = LineaLibre(inicio, fin, booleano(datos["flecha"], "arrowhead"))
    cargar_trazo(item, datos["trazo"])
    return item


def restaurar_grafo(escena, datos):
    nodos = {}
    for registro in datos["elementos"]:
        if registro["tipo"] == "nodo":
            nodo = cargar_nodo(registro)
            exigir(nodo.numero not in nodos, "The file contains a duplicate node ID.")
            nodos[nodo.numero] = nodo

    escena.siguiente_numero = entero(
        datos["siguiente_numero"], "next node ID", max(nodos, default=0) + 1
    )
    objetos = []
    for registro in datos["elementos"]:
        tipo = registro["tipo"]
        if tipo == "nodo":
            item = nodos[registro["numero"]]
            escena.addItem(item)
        elif tipo == "arista":
            item = cargar_arista(escena, nodos, registro)
        else:
            item = cargar_adorno(registro)
            escena.addItem(item)
        aplicar_organizacion(item, registro)
        objetos.append(item)

    for grupo in escena.aristas_por_par.values():
        grupo[0].distribuir_rectas()
    return objetos


class DocumentoGrafo(QMdiSubWindow):
    cerrado = Signal(object)

    def __init__(self, vista, titulo, pedir_guardado, ruta=None):
        super().__init__()
        self.setWidget(vista)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.ruta = ruta
        self.estado_guardado = capturar_grafo(vista.scene())
        if ruta is None:
            self.estado_guardado.update(siguiente_numero=1, elementos=[])
        self.pedir_guardado = pedir_guardado
        self.cierre_autorizado = False

    def guardar(self, ruta):
        estado = capturar_grafo(self.widget().scene())
        guardar_grafo(ruta, estado)
        self.ruta = ruta
        self.estado_guardado = estado
        self.setWindowTitle(ruta.name)

    def confirmar_cierre(self):
        if capturar_grafo(self.widget().scene()) == self.estado_guardado:
            return True
        botones = QMessageBox.StandardButton
        respuesta = QMessageBox.question(
            self, "Unsaved Changes",
            f"{tr('Save changes to')} {self.windowTitle()}?",
            botones.Save | botones.Discard | botones.Cancel, botones.Save,
        )
        if respuesta == botones.Save:
            return self.pedir_guardado(self)
        return respuesta == botones.Discard

    def closeEvent(self, evento):
        if self.cierre_autorizado or self.confirmar_cierre():
            super().closeEvent(evento)
            if evento.isAccepted():
                self.cerrado.emit(self)
        else:
            evento.ignore()
