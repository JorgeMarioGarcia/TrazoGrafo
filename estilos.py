import json

from PySide6.QtCore import QSettings

from archivos_grafo import capturar_propiedades, cargar_trazo, color


CAMPOS = {
    "nodo": ("forma", "tamano", "relleno", "trazo"),
    "arista": ("sentido", "trazo"),
    "linea": ("flecha", "trazo"),
    "texto": ("tamano_fuente", "color"),
    "elipse": ("rellena", "relleno", "trazo"),
}
for tipo in ("poligono", "forma", "rectangulo", "arco"):
    CAMPOS[tipo] = CAMPOS["elipse"]


def crear_estilo(item):
    datos = capturar_propiedades(item)
    tipo = datos["tipo"]
    estilo = {"tipo": tipo, **{campo: datos[campo] for campo in CAMPOS[tipo]}}
    if tipo == "arista":
        estilo.update(forma_punta=item.forma_punta, escala_punta=item.escala_punta, flecha_media=item.flecha_media)
    return estilo


def aplicar_estilo(item, datos):
    tipo = datos["tipo"]
    if "trazo" in datos:
        cargar_trazo(item, datos["trazo"])
    if tipo == "nodo":
        item.forma = datos["forma"]
        item.tamano = datos["tamano"]
        pincel = item.brush()
        pincel.setColor(color(datos["relleno"]))
        item.setBrush(pincel)
        item.actualizar_forma()
    elif tipo == "arista":
        item.forma_punta = datos.get("forma_punta", "triangulo")
        item.escala_punta = datos.get("escala_punta", 1.0)
        item.flecha_media = datos.get("flecha_media", False)
        item.cambiar_sentido(datos["sentido"])
    elif tipo == "linea":
        item.cambiar_flecha(datos["flecha"])
    elif tipo == "texto":
        item.cambiar_fuente(datos["tamano_fuente"])
        item.cambiar_color(color(datos["color"]))
    else:
        item.rellena = datos["rellena"]
        item.color_relleno = color(datos["relleno"])
        item.actualizar_relleno()


def leer_estilos():
    ajustes = QSettings("TrazoGrafo", "TrazoGrafo")
    try:
        return json.loads(ajustes.value("estilos", "{}"))
    except (TypeError, ValueError):
        return {}


def guardar_estilos(estilos):
    ajustes = QSettings("TrazoGrafo", "TrazoGrafo")
    ajustes.setValue("estilos", json.dumps(estilos, ensure_ascii=False))
    ajustes.sync()
    if ajustes.status() != QSettings.Status.NoError:
        raise OSError("Could not save TrazoGrafo styles.")
