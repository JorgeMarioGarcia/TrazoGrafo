from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel

from lista_aristas import detectar_columna_peso, detectar_columnas, extraer_aristas


class DialogoAristas(QDialog):
    def __init__(self, filas, parent):
        super().__init__(parent)
        self.setWindowTitle("Import Edge List")
        self.filas = filas
        self.aristas = []
        self.etiquetas = []
        self.pesos = None

        formulario = QFormLayout(self)
        self.encabezado = QCheckBox("Skip the header row")
        self.origen = QComboBox()
        self.destino = QComboBox()
        self.peso = QComboBox()
        self.dirigidas = QCheckBox("Directed edges from source to target")
        self.primera_fila = QLabel()
        self.aviso = QLabel()
        for etiqueta in (self.primera_fila, self.aviso):
            etiqueta.setTextFormat(Qt.TextFormat.PlainText)
            etiqueta.setWordWrap(True)

        formulario.addRow(self.encabezado)
        formulario.addRow("Source", self.origen)
        formulario.addRow("Target", self.destino)
        formulario.addRow("Weight (optional)", self.peso)
        formulario.addRow(self.dirigidas)
        formulario.addRow(self.primera_fila)
        formulario.addRow(self.aviso)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        formulario.addRow(botones)
        self.boton_importar = botones.button(QDialogButtonBox.StandardButton.Ok)
        self.boton_importar.setText("Import")
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)

        self.columnas = max(len(celdas) for _, celdas in filas)
        columnas_sugeridas = detectar_columnas(filas[0][1])
        self.encabezado.setChecked(columnas_sugeridas is not None)
        self.actualizar_columnas()
        origen, destino = columnas_sugeridas or (0, 1)
        self.origen.setCurrentIndex(origen)
        self.destino.setCurrentIndex(destino)
        columna_peso = detectar_columna_peso(filas[0][1]) if columnas_sugeridas else None
        if columnas_sugeridas is None and self.columnas == 3:
            columna_peso = 2
        if columna_peso is not None:
            self.peso.setCurrentIndex(columna_peso + 1)
        self.encabezado.toggled.connect(self.actualizar_columnas)
        self.encabezado.toggled.connect(self.actualizar_previa)
        self.origen.currentIndexChanged.connect(self.actualizar_previa)
        self.destino.currentIndexChanged.connect(self.actualizar_previa)
        self.peso.currentIndexChanged.connect(self.actualizar_previa)
        self.actualizar_previa()

    def ejemplo_columna(self, indice):
        celdas = self.filas[0][1]
        if 0 <= indice < len(celdas):
            return " ".join(celdas[indice].split())[:48]
        return ""

    def actualizar_columnas(self):
        opciones = []
        for i in range(self.columnas):
            ejemplo = self.ejemplo_columna(i)
            nombre = f"Column {i + 1}"
            if ejemplo:
                nombre += f"  |  {ejemplo}" if self.encabezado.isChecked() else f"  (e.g. {ejemplo})"
            opciones.append(nombre)
        for campo in (self.origen, self.destino, self.peso):
            anterior = campo.currentIndex()
            with QSignalBlocker(campo):
                campo.clear()
                if campo is self.peso:
                    campo.addItem("No column (weight 1)")
                campo.addItems(opciones)
                campo.setCurrentIndex(max(0, anterior))

    def actualizar_previa(self):
        origen, destino = self.origen.currentIndex(), self.destino.currentIndex()
        indice_peso = self.peso.currentIndex() - 1
        columna_peso = indice_peso if indice_peso >= 0 else None
        omitir = self.encabezado.isChecked()
        numero = self.filas[0][0]
        a, b = (self.ejemplo_columna(i) for i in (origen, destino))
        vacio = "empty"
        if omitir:
            primera = f"Row {numero} will be skipped ({a or vacio}, {b or vacio})."
        elif not (a or b):
            primera = f"Row {numero} is empty in the selected columns."
        else:
            primera = f"Row {numero} \u2014 ({a or vacio}, {b or vacio})"
            if columna_peso is not None:
                peso = self.ejemplo_columna(columna_peso) or "1 (default)"
                primera += f" \u2014 weight {peso}"
        self.primera_fila.setText(primera)
        try:
            self.etiquetas, self.aristas, self.pesos = extraer_aristas(
                self.filas, origen, destino, omitir, columna_peso,
            )
        except ValueError as error:
            self.etiquetas, self.aristas, self.pesos = [], [], None
            mensaje = str(error)
        else:
            mensaje = f"Nodes to import {len(self.etiquetas)} \u00b7 Edges to import {len(self.aristas)}."
        self.aviso.setText(mensaje)
        self.boton_importar.setEnabled(bool(self.aristas))

    def accept(self):
        if self.aristas:
            super().accept()
