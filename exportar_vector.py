from math import ceil

from PySide6.QtCore import QIODevice, QMarginsF, QRect, QRectF, QSaveFile, QSignalBlocker, QSize, QSizeF, Qt
from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgGenerator


def guardar_vector(escena, ruta, formato):
    if not escena.items():
        raise ValueError("The drawing is empty.")
    seleccion = escena.selectedItems()
    with QSignalBlocker(escena):
        escena.clearSelection()
        try:
            exportar_escena(escena, ruta, formato)
        finally:
            for item in seleccion:
                item.setSelected(True)


def exportar_escena(escena, ruta, formato):
    margen = 12
    # Las figuras muestran asas de edicion al seleccionarse.
    zona = escena.itemsBoundingRect().adjusted(-margen, -margen, margen, margen)
    ancho, alto = ceil(zona.width()), ceil(zona.height())
    if max(ancho, alto) > 250000:
        raise ValueError("The drawing exceeds the maximum export dimensions.")

    archivo = QSaveFile(str(ruta))
    if not archivo.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(archivo.errorString())
    try:
        if formato == "svg":
            destino = QSvgGenerator()
            destino.setOutputDevice(archivo)
            destino.setResolution(96)
            destino.setSize(QSize(ancho, alto))
            destino.setViewBox(QRect(0, 0, ancho, alto))
        else:
            destino = QPdfWriter(archivo)
            destino.setResolution(96)
            pagina = QPageSize(
                QSizeF(ancho * 0.75, alto * 0.75), QPageSize.Unit.Point,
                "TrazoGrafo", QPageSize.SizeMatchPolicy.ExactMatch,
            )
            destino.setPageLayout(QPageLayout(
                pagina, QPageLayout.Orientation.Portrait, QMarginsF(), QPageLayout.Unit.Point,
            ))
            if abs(destino.width() - ancho) > 1 or abs(destino.height() - alto) > 1:
                raise ValueError("Could not fit the PDF page to the drawing.")

        pintor = QPainter()
        if not pintor.begin(destino):
            raise OSError("Could not start the export.")
        try:
            pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
            escena.render(pintor, QRectF(0, 0, ancho, alto), zona, Qt.AspectRatioMode.IgnoreAspectRatio)
        finally:
            pintor.end()
        del destino
        if not archivo.commit():
            raise OSError(archivo.errorString())
    except BaseException:
        archivo.cancelWriting()
        raise
