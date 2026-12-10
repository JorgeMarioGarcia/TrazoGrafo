from itertools import count

from PySide6.QtCore import QSignalBlocker
from PySide6.QtGui import QUndoCommand, QUndoStack


LIMITE_HISTORIAL = 100
CLAVE_HISTORIAL = 0


def registrar_edicion(item, descripcion, fusion=None):
    historial = getattr(item.scene(), "historial", None)
    if historial is not None:
        historial.registrar(descripcion, fusion)


class CambioGrafo(QUndoCommand):
    def __init__(self, historial, antes, despues, descripcion, fusion):
        super().__init__(descripcion)
        self.historial = historial
        self.antes = antes
        self.despues = despues
        self.fusion = fusion
        self.ya_aplicado = True

    def id(self):
        return 1 if self.fusion is not None else -1

    def mergeWith(self, otro):
        if self.fusion is not otro.fusion:
            return False
        self.despues = otro.despues
        self.setObsolete(self.antes == self.despues)
        return True

    def undo(self):
        self.historial.aplicar(self.antes)

    def redo(self):
        if self.ya_aplicado:
            self.ya_aplicado = False
        else:
            self.historial.aplicar(self.despues)


class HistorialGrafo(QUndoStack):
    def __init__(self, escena, capturar, restaurar):
        super().__init__(escena)
        self.escena = escena
        self.capturar = capturar
        self.restaurar = restaurar
        self.identificadores = count(1)
        self.setUndoLimit(LIMITE_HISTORIAL)
        self.estado = self.capturar_estado()

    def capturar_estado(self):
        objetos = []
        datos = self.capturar(self.escena, objetos)
        ids = []
        for item in objetos:
            identificador = item.data(CLAVE_HISTORIAL)
            if identificador is None:
                identificador = next(self.identificadores)
                item.setData(CLAVE_HISTORIAL, identificador)
            ids.append(identificador)
        return datos, tuple(ids)

    def reiniciar(self):
        self.clear()
        self.estado = self.capturar_estado()

    def registrar(self, descripcion, fusion=None):
        antes = self.estado
        despues = self.capturar_estado()
        if antes != despues:
            self.estado = despues
            self.push(CambioGrafo(self, antes, despues, descripcion, fusion))

    def aplicar(self, estado):
        escena = self.escena
        seleccion = {item.data(CLAVE_HISTORIAL) for item in escena.selectedItems()}
        datos, ids = estado
        with QSignalBlocker(escena):
            escena.cambiar_modo(escena.modo)
            escena.aristas_por_par.clear()
            escena.clear()
            objetos = self.restaurar(escena, datos)
            for item, identificador in zip(objetos, ids, strict=True):
                item.setData(CLAVE_HISTORIAL, identificador)
                if escena.modo == "seleccionar" and identificador in seleccion:
                    item.setSelected(True)
        self.estado = estado
        escena.selectionChanged.emit()
        escena.mensaje.emit(escena.instruccion_actual())
