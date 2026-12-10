from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QGraphicsItem


CLAVE_GRUPO = 10
CLAVE_BLOQUEADO = 11
CLAVE_CAPA = 12
CLAVE_BOTONES = 13
MOVIBLE = QGraphicsItem.GraphicsItemFlag.ItemIsMovable
SELECCIONABLE = QGraphicsItem.GraphicsItemFlag.ItemIsSelectable


def grupo(item):
    return item.data(CLAVE_GRUPO) or 0


def siguiente_grupo(escena):
    return 1 + max((grupo(item) for item in escena.items()), default=0)


def bloquear(item, activo):
    if activo:
        item.setSelected(False)
        item.setData(CLAVE_BOTONES, item.acceptedMouseButtons())
    item.setFlag(SELECCIONABLE, not activo)
    item.setAcceptedMouseButtons(
        Qt.MouseButton.NoButton if activo else item.data(CLAVE_BOTONES)
    )
    item.setData(CLAVE_BLOQUEADO, activo)


def fijar_capa(item, nivel):
    item.setZValue(nivel)
    item.setData(CLAVE_CAPA, nivel)


def seleccionar_grupos(escena):
    seleccion = set(escena.selectedItems())
    if escena.modo != "seleccionar":
        escena.seleccion_grupos = {}
        return
    anterior = escena.seleccion_grupos
    grupos_quitados = {anterior[item] for item in anterior.keys() - seleccion}
    grupos_nuevos = {grupo(item) for item in seleccion - anterior.keys()}
    grupos_activos = grupos_nuevos | ({grupo(item) for item in seleccion} - grupos_quitados)
    grupos_activos.discard(0)
    if grupos_activos or grupos_quitados - {0}:
        with QSignalBlocker(escena):
            for item in escena.items():
                if grupo(item) and item.flags() & SELECCIONABLE:
                    item.setSelected(grupo(item) in grupos_activos)
    escena.seleccion_grupos = {item: grupo(item) for item in escena.selectedItems()}


def ordenar_capa(escena, seleccion, arriba):
    orden = [item for item in escena.items(Qt.SortOrder.AscendingOrder) if item.parentItem() is None]
    borde = (max if arriba else min)(item.zValue() for item in orden)
    elegidos = [item for item in orden if item in seleccion]
    inicio = borde + 1 if arriba else borde - len(elegidos)
    for i, item in enumerate(elegidos):
        fijar_capa(item, inicio + i)
