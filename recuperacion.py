"""Periodic snapshots of committed edits, kept separate from user files."""
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QLockFile, QObject, QStandardPaths, QTimer
from PySide6.QtWidgets import QMessageBox

from archivos_grafo import guardar_grafo, leer_grafo, restaurar_grafo
from idioma import tr


class Recuperacion(QObject):
    def __init__(self, editor, carpeta=None):
        super().__init__(editor)
        self.editor = editor
        self.carpeta = carpeta or Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation)) / "recovery"
        self.copias = {}
        self.timer = QTimer(self, interval=30000)
        self.timer.timeout.connect(self.guardar)
        self.timer.start()

    def guardar(self):
        for doc in self.editor.area.subWindowList():
            datos = doc.widget().scene().historial.estado[0]
            if datos == doc.estado_guardado:
                self.limpiar(doc)
                continue
            try:
                if doc not in self.copias:
                    self.carpeta.mkdir(parents=True, exist_ok=True, mode=0o700)
                    ruta = self.carpeta / (uuid4().hex + ".grafo")
                    seguro = QLockFile(str(ruta) + ".lock")
                    seguro.setStaleLockTime(0)
                    if not seguro.tryLock(0):
                        raise OSError(tr("Cannot lock recovery file."))
                    self.copias[doc] = (ruta, seguro, None)
                ruta, seguro, anterior = self.copias[doc]
                if anterior is not datos:
                    guardar_grafo(ruta, dict(datos, titulo=doc.windowTitle()))
                    self.copias[doc] = (ruta, seguro, datos)
            except (OSError, ValueError) as error:
                self.editor.estado.showMessage(tr("Autosave failed") + f" · {error}", 10000)

    def limpiar(self, doc):
        copia = self.copias.pop(doc, None)
        if copia:
            ruta, seguro, _ = copia
            try:
                ruta.unlink(missing_ok=True)
            except OSError as error:
                self.editor.estado.showMessage(str(error), 7000)
            seguro.unlock()

    def recuperar(self):
        for ruta in sorted(self.carpeta.glob("*.grafo")):
            seguro = QLockFile(str(ruta) + ".lock")
            seguro.setStaleLockTime(0)
            if not seguro.tryLock(0):
                continue
            vista = None
            try:
                datos = leer_grafo(ruta)
                titulo = str(datos.get("titulo", ruta.stem))
                respuesta = QMessageBox.question(
                    self.editor.ventana, tr("Recover graph"),
                    tr("Open the recovery copy?") + "\n" + titulo,
                    QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel |
                    QMessageBox.StandardButton.Discard, QMessageBox.StandardButton.Open)
                if respuesta == QMessageBox.StandardButton.Discard:
                    ruta.unlink()
                elif respuesta == QMessageBox.StandardButton.Open:
                    vista = self.editor.crear_vista()
                    restaurar_grafo(vista.scene(), datos)
                    vista.scene().historial.reiniciar()
                    doc = self.editor.mostrar_documento(vista, tr("Recovered") + " · " + titulo)
                    self.copias[doc] = (ruta, seguro, vista.scene().historial.estado[0])
                    vista.encuadrar()
                    continue
            except (OSError, ValueError, KeyError, OverflowError, TypeError) as error:
                if vista is not None:
                    vista.deleteLater()
                QMessageBox.warning(self.editor.ventana, tr("Recover graph"), str(error))
            seguro.unlock()
