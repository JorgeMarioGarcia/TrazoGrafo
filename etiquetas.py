from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFontInfo, QImage, QPainterPath
from PySide6.QtWidgets import QComboBox, QGraphicsSimpleTextItem, QLabel, QLineEdit, QPushButton

from historial import registrar_edicion

try:
    import numpy as np
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import MathTextParser
except ImportError:
    ANALIZADOR = None
else:
    ANALIZADOR = MathTextParser("agg")


@lru_cache(maxsize=256)
def imagen_matematica(expresion, pixeles, color):
    fuente = FontProperties(size=pixeles * 0.75, math_fontfamily="cm")
    try:
        resultado = ANALIZADOR.parse(f"${expresion}$", dpi=192, prop=fuente)
    except ValueError:
        return None

    opacidad = np.asarray(resultado.image)
    alto, ancho = opacidad.shape
    rgba = np.empty((alto, ancho, 4), dtype=np.uint8)
    tinta = QColor(color)
    rgba[:, :, :3] = tinta.red(), tinta.green(), tinta.blue()
    rgba[:, :, 3] = opacidad
    imagen = QImage(
        rgba.data, ancho, alto, rgba.strides[0], QImage.Format.Format_RGBA8888
    ).copy()
    imagen.setDevicePixelRatio(2)
    return imagen


class EtiquetaGrafo(QGraphicsSimpleTextItem):
    def __init__(self, parent, color):
        self.imagen = None
        super().__init__("", parent)
        self.formato = "latex"
        self.aviso = ""
        self.setBrush(QBrush(QColor(color)))
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def expresion_latex(self):
        texto = self.text().strip()
        delimitadores = ((r"\(", r"\)"), (r"\[", r"\]"), ("$$", "$$"), ("$", "$"))
        for abre, cierra in delimitadores:
            if len(texto) >= len(abre) + len(cierra) and texto.startswith(abre) and texto.endswith(cierra):
                return texto[len(abre):-len(cierra)].strip()
        return texto

    def cambiar(self, texto, formato=None):
        formato = self.formato if formato is None else formato
        if self.text() == texto and self.formato == formato:
            return

        self.prepareGeometryChange()
        self.formato = formato
        super().setText(texto)
        self.actualizar_vista()

    def actualizar_vista(self):
        self.prepareGeometryChange()
        self.imagen = None
        self.aviso = ""

        if self.formato == "latex":
            expresion = self.expresion_latex()
            if expresion:
                if ANALIZADOR is None:
                    self.aviso = "Install Matplotlib to preview LaTeX labels on the canvas."
                else:
                    pixeles = QFontInfo(self.font()).pixelSize()
                    color = self.brush().color().name()
                    self.imagen = imagen_matematica(expresion, pixeles, color)
                    if self.imagen is None:
                        self.aviso = "Preview unavailable for this expression."

        self.setToolTip(self.aviso)
        self.update()

    def boundingRect(self):
        if self.imagen is not None:
            return QRectF(QPointF(), self.imagen.deviceIndependentSize())
        return super().boundingRect()

    def shape(self):
        if self.imagen is not None:
            forma = QPainterPath()
            forma.addRect(self.boundingRect())
            return forma
        return super().shape()

    def paint(self, pintor, opcion, widget=None):
        if self.imagen is not None:
            pintor.drawImage(QPointF(), self.imagen)
        else:
            super().paint(pintor, opcion, widget)


class CamposEtiqueta:
    def __init__(self, formulario):
        self.elemento = None
        self.fusion_texto = object()
        self.entrada = QLineEdit()
        self.formato = QComboBox()
        self.formato.addItem("LaTeX", "latex")
        self.formato.addItem("Plain text", "texto")
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)

        formulario.addRow("Label", self.entrada)
        formulario.addRow("Format", self.formato)
        boton = QPushButton("Formula editor…")
        boton.clicked.connect(self.abrir_editor)
        formulario.addRow(boton)
        formulario.addRow(self.aviso)
        self.aviso.hide()

        self.entrada.textEdited.connect(lambda: self.editar(self.fusion_texto))
        self.entrada.editingFinished.connect(self.terminar_edicion)
        self.formato.activated.connect(lambda: self.editar())

    def mostrar(self, elemento):
        if self.elemento is not elemento:
            self.terminar_edicion()
        self.elemento = elemento
        if elemento is None:
            return

        etiqueta = elemento.etiqueta
        self.entrada.setText(etiqueta.text())
        self.formato.setCurrentIndex(self.formato.findData(etiqueta.formato))
        self.actualizar_aviso()

    def abrir_editor(self):
        from editor_formula import editar_formula
        if self.elemento:
            editar_formula(self.elemento, self.entrada.window())
            self.mostrar(self.elemento)

    def terminar_edicion(self):
        self.fusion_texto = object()

    def editar(self, fusion=None):
        if self.elemento is not None:
            self.elemento.cambiar_etiqueta(self.entrada.text(), self.formato.currentData())
            self.actualizar_aviso()
            registrar_edicion(self.elemento, "Edit label", fusion)

    def actualizar_aviso(self):
        etiqueta = self.elemento.etiqueta
        self.entrada.setPlaceholderText(r"\alpha_1" if etiqueta.formato == "latex" else "")
        self.aviso.setText(etiqueta.aviso)
        self.aviso.setVisible(bool(etiqueta.aviso))
