import json
from math import isfinite
from pathlib import Path

from PySide6.QtCore import QIODevice, QPointF, QSaveFile, Qt
from PySide6.QtGui import QColor, QFontInfo
from PySide6.QtWidgets import QMdiSubWindow, QMessageBox

from adornos import LineaLibre, TextoLibre
from aristas import Arista
from nodos import Nodo
from trazos import ESTILOS


FORMATO = "editor-grafos"
VERSION = 1
ESTILOS_TRAZO = {estilo.value: estilo for _, estilo in ESTILOS}
TIPOS = ("nodo", "arista", "texto", "linea")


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


def capturar_grafo(escena):
    elementos = []
    for item in escena.items(Qt.SortOrder.AscendingOrder):
        if isinstance(item, Nodo):
            elementos.append({
                "tipo": "nodo", "numero": item.numero,
                "posicion": coordenadas(item.pos()),
                "forma": item.forma, "tamano": item.tamano,
                "relleno": color_guardado(item.brush().color()),
                "trazo": trazo_guardado(item), "etiqueta": etiqueta_guardada(item),
            })
        elif isinstance(item, Arista):
            elementos.append({
                "tipo": "arista", "origen": item.origen.numero, "destino": item.destino.numero,
                "invertida": item.invertida, "sentido": item.sentido, "trazado": item.trazado,
                "curvatura": item.curvatura,
                "extension_lazo": coordenadas(item.extension_lazo) if item.es_lazo else None,
                "trazo": trazo_guardado(item), "etiqueta": etiqueta_guardada(item),
            })
        elif isinstance(item, TextoLibre):
            centro = item.mapToScene(item.boundingRect().center())
            tamano = item.font().pointSize()
            if tamano <= 0:
                tamano = QFontInfo(item.font()).pointSize()
            elementos.append({
                "tipo": "texto", "centro": coordenadas(centro), "tamano_fuente": tamano,
                "color": color_guardado(item.brush().color()), "etiqueta": etiqueta_guardada(item),
            })
        elif isinstance(item, LineaLibre):
            elementos.append({
                "tipo": "linea",
                "inicio": coordenadas(item.mapToScene(item.linea.p1())),
                "fin": coordenadas(item.mapToScene(item.linea.p2())),
                "flecha": item.flecha, "trazo": trazo_guardado(item),
            })
    return {
        "formato": FORMATO,
        "version": VERSION,
        "siguiente_numero": escena.siguiente_numero,
        "elementos": elementos,
    }


def guardar_grafo(ruta, datos):
    texto = json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False)
    contenido = (texto + "\n").encode("utf-8")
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
    exigir(
        isinstance(datos, dict) and datos.get("formato") == FORMATO,
        "El archivo no es un grafo del editor.",
    )
    version = datos.get("version")
    exigir(type(version) is int and version == VERSION, "Versi\u00f3n no compatible.")
    elementos = datos.get("elementos")
    exigir(isinstance(elementos, list), "Falta la lista de elementos.")
    for item in elementos:
        exigir(isinstance(item, dict) and item.get("tipo") in TIPOS, "Tipo de elemento desconocido.")
    return datos


def entero(valor, nombre, minimo=1, maximo=None):
    valido = type(valor) is int and valor >= minimo and (maximo is None or valor <= maximo)
    exigir(valido, f"Valor no v\u00e1lido para {nombre}.")
    return valor


def real(valor, nombre):
    exigir(
        type(valor) in (int, float) and isfinite(valor),
        f"Valor num\u00e9rico no v\u00e1lido para {nombre}.",
    )
    return valor


def punto(valor, nombre):
    exigir(isinstance(valor, list) and len(valor) == 2, f"Punto no v\u00e1lido para {nombre}.")
    return QPointF(*(real(componente, nombre) for componente in valor))


def color(valor):
    exigir(isinstance(valor, str), "El color debe ser un texto.")
    resultado = QColor(valor)
    exigir(resultado.isValid(), "Color no v\u00e1lido.")
    return resultado


def opcion(valor, valores, nombre):
    exigir(valor in valores, f"Opci\u00f3n no v\u00e1lida para {nombre}.")
    return valor


def booleano(valor, nombre):
    exigir(type(valor) is bool, f"Valor no v\u00e1lido para {nombre}.")
    return valor


def cargar_etiqueta(elemento, datos):
    exigir(isinstance(datos, dict), "Etiqueta no v\u00e1lida.")
    texto = datos["texto"]
    exigir(isinstance(texto, str), "La etiqueta debe contener texto.")
    formato = opcion(datos["formato"], ("texto", "latex"), "formato de etiqueta")
    elemento.cambiar_etiqueta(texto, formato)


def cargar_trazo(elemento, datos):
    exigir(isinstance(datos, dict), "Trazo no v\u00e1lido.")
    lapiz = elemento.pen()
    lapiz.setColor(color(datos["color"]))
    grosor = real(datos["grosor"], "grosor")
    exigir(grosor > 0, "El grosor debe ser positivo.")
    lapiz.setWidthF(grosor)
    estilo = entero(datos["estilo"], "estilo de trazo")
    exigir(estilo in ESTILOS_TRAZO, "Estilo de trazo desconocido.")
    lapiz.setStyle(ESTILOS_TRAZO[estilo])
    elemento.setPen(lapiz)


def cargar_nodo(datos):
    nodo = Nodo(entero(datos["numero"], "n\u00famero de nodo"))
    nodo.setPos(punto(datos["posicion"], "posici\u00f3n del nodo"))
    nodo.forma = opcion(datos["forma"], ("circulo", "cuadrado", "rombo"), "forma")
    nodo.tamano = entero(datos["tamano"], "tama\u00f1o", 24, 200)
    relleno = nodo.brush()
    relleno.setColor(color(datos["relleno"]))
    nodo.setBrush(relleno)
    cargar_trazo(nodo, datos["trazo"])
    cargar_etiqueta(nodo, datos["etiqueta"])
    nodo.actualizar_forma()
    return nodo


def cargar_arista(escena, nodos, datos):
    origen = entero(datos["origen"], "origen")
    destino = entero(datos["destino"], "destino")
    exigir(origen in nodos and destino in nodos and origen <= destino, "Extremos de arista no v\u00e1lidos.")
    invertida = booleano(datos["invertida"], "orden de la arista")
    arista = escena.insertar_arista(nodos[origen], nodos[destino], invertida)
    trazados = ("lazo",) if arista.es_lazo else ("recta", "curva")
    arista.trazado = opcion(datos["trazado"], trazados, "trazado")
    arista.curvatura = real(datos["curvatura"], "curvatura")
    if arista.es_lazo:
        extension = punto(datos["extension_lazo"], "extensi\u00f3n del lazo")
        exigir(not extension.isNull(), "El lazo debe tener una extensi\u00f3n.")
        arista.extension_lazo = extension
    arista.sentido = opcion(datos["sentido"], ("ninguno", "destino", "origen", "ambos"), "sentido")
    cargar_trazo(arista, datos["trazo"])
    cargar_etiqueta(arista, datos["etiqueta"])
    arista.actualizar()


def restaurar_grafo(escena, datos):
    nodos = {}
    for registro in datos["elementos"]:
        if registro["tipo"] == "nodo":
            nodo = cargar_nodo(registro)
            exigir(nodo.numero not in nodos, "El archivo repite un n\u00famero de nodo.")
            nodos[nodo.numero] = nodo

    escena.siguiente_numero = entero(
        datos["siguiente_numero"], "siguiente n\u00famero de nodo", max(nodos, default=0) + 1
    )
    for registro in datos["elementos"]:
        tipo = registro["tipo"]
        if tipo == "nodo":
            escena.addItem(nodos[registro["numero"]])
        elif tipo == "arista":
            cargar_arista(escena, nodos, registro)
        elif tipo == "texto":
            item = TextoLibre(punto(registro["centro"], "centro del texto"))
            cargar_etiqueta(item, registro["etiqueta"])
            item.cambiar_fuente(entero(registro["tamano_fuente"], "tama\u00f1o de fuente", 1, 72))
            item.cambiar_color(color(registro["color"]))
            escena.addItem(item)
        else:
            inicio = punto(registro["inicio"], "inicio del trazo")
            fin = punto(registro["fin"], "fin del trazo")
            exigir(inicio != fin, "Una recta debe tener extremos distintos.")
            item = LineaLibre(inicio, fin, booleano(registro["flecha"], "punta de flecha"))
            cargar_trazo(item, registro["trazo"])
            escena.addItem(item)

    for grupo in escena.aristas_por_par.values():
        grupo[0].distribuir_rectas()


class DocumentoGrafo(QMdiSubWindow):
    def __init__(self, vista, titulo, pedir_guardado, ruta=None):
        super().__init__()
        self.setWidget(vista)
        self.setWindowTitle(titulo)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.ruta = ruta
        self.estado_guardado = capturar_grafo(vista.scene())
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
            self, "Cambios sin guardar",
            f"\u00bfQuieres guardar los cambios de {self.windowTitle()}?",
            botones.Save | botones.Discard | botones.Cancel, botones.Save,
        )
        if respuesta == botones.Save:
            return self.pedir_guardado(self)
        return respuesta == botones.Discard

    def closeEvent(self, evento):
        if self.cierre_autorizado or self.confirmar_cierre():
            super().closeEvent(evento)
        else:
            evento.ignore()
