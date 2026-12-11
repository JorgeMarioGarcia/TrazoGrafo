"""Symbol palette with live typeset preview and visual insertion of scripts."""
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QPushButton, QVBoxLayout,
)

from idioma import tr

SIMBOLOS = dict(zip("αβγδεθλμπσφωΓΔΣΩ→↪↠⇒↦∘⊗⊕∈∞ℤℝℕℚ",
    r"\alpha \beta \gamma \delta \epsilon \theta \lambda \mu \pi \sigma \phi \omega \Gamma \Delta \Sigma \Omega \to \hookrightarrow \twoheadrightarrow \Rightarrow \mapsto \circ \otimes \oplus \in \infty \mathbb{Z} \mathbb{R} \mathbb{N} \mathbb{Q}".split(), strict=True))


def tex(texto):
    return "".join(SIMBOLOS[c]+" " if c in SIMBOLOS else c for c in texto).strip()


def notacion_visual(texto):
    inverso = {comando: simbolo for simbolo, comando in SIMBOLOS.items()}
    patron = "|".join(re.escape(c) for c in sorted(inverso, key=len, reverse=True))
    return re.sub("(?:" + patron + r")(?![A-Za-z]) *", lambda m: inverso[m[0].rstrip()], texto)


class EditorFormula(QDialog):
    def __init__(self, padre, inicial):
        super().__init__(padre)
        self.setWindowTitle(tr("Formula editor"))
        layout = QVBoxLayout(self)
        self.vista = QLabel()
        self.vista.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vista.setMinimumSize(360, 78)
        self.vista.setStyleSheet("background:white;color:#172554;border:1px solid #cbd5e1")
        layout.addWidget(self.vista)
        self.entrada = QLineEdit(notacion_visual(inicial))
        layout.addWidget(self.entrada)
        rejilla = QGridLayout()
        layout.addLayout(rejilla)
        for i, simbolo in enumerate(SIMBOLOS):
            boton = QPushButton(simbolo)
            boton.setFixedWidth(42)
            boton.setAutoDefault(False)
            boton.clicked.connect(lambda _, s=simbolo: self.insertar(s))
            rejilla.addWidget(boton, i//8, i%8)
        fila = QHBoxLayout()
        layout.addLayout(fila)
        for titulo, operacion in (("Subscript", "_"), ("Superscript", "^"), ("Fraction", "/")):
            boton = QPushButton(tr(titulo))
            boton.clicked.connect(lambda _, op=operacion: self.estructura(op))
            fila.addWidget(boton)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.entrada.textChanged.connect(self.actualizar)
        self.actualizar()
        self.entrada.setFocus()

    def insertar(self, texto):
        self.entrada.insert(texto)
        self.entrada.setFocus()

    def estructura(self, op):
        if op == "/":
            a, ok = QInputDialog.getText(self, tr("Fraction"), tr("Numerator"))
            if not ok: return
            b, ok = QInputDialog.getText(self, tr("Fraction"), tr("Denominator"))
            if ok: self.insertar(r"\frac{" + a + "}{" + b + "}")
        else:
            titulo = tr("Subscript" if op=="_" else "Superscript")
            indice, ok = QInputDialog.getText(self, titulo, titulo)
            if ok: self.insertar(op+"{"+indice+"}")

    def actualizar(self):
        from etiquetas import imagen_matematica, ANALIZADOR
        self.formula = tex(self.entrada.text())
        imagen = imagen_matematica(self.formula, 23, "#172554") if self.formula and ANALIZADOR is not None else None
        if imagen:
            pixmap = QPixmap.fromImage(imagen)
            if pixmap.deviceIndependentSize().width() > 345:
                pixmap = pixmap.scaledToWidth(round(345*pixmap.devicePixelRatio()), Qt.TransformationMode.SmoothTransformation)
            self.vista.setPixmap(pixmap)
        else:
            self.vista.setText(tr("Preview unavailable for this expression.") if self.formula else "")


def editar_formula(elemento, padre):
    from historial import registrar_edicion
    d = EditorFormula(padre, elemento.etiqueta.text())
    if d.exec():
        elemento.cambiar_etiqueta(d.formula, "latex")
        registrar_edicion(elemento, "Edit formula")
        elemento.scene().trazado_cambiado.emit()
    d.deleteLater()
