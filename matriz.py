from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from idioma import tr
from red import posiciones_circulo


def enlaces_matriz(datos, dirigida):
    enlaces = []
    for i, fila in enumerate(datos):
        for j, valor in enumerate(fila):
            if valor < 0:
                raise ValueError(tr("Use nonnegative integers."))
            if not dirigida:
                if valor != datos[j][i]:
                    raise ValueError(tr("An undirected matrix must be symmetric."))
                if j < i:
                    continue
                if i == j:
                    if valor % 2:
                        raise ValueError(tr("Each undirected loop contributes 2 on the diagonal."))
                    valor //= 2
            if len(enlaces)+valor > 5000:
                raise ValueError(tr("The result exceeds 5,000 edges."))
            enlaces.extend([(i, j)] * valor)
    return enlaces


class EditorMatriz(QDialog):
    def __init__(self, padre, red=None):
        super().__init__(padre)
        self.setWindowTitle(tr("Adjacency matrix editor"))
        self.resize(610, 490)
        layout = QVBoxLayout(self)
        fila = QHBoxLayout()
        layout.addLayout(fila)
        self.orden = QSpinBox()
        self.orden.setRange(1, 250)
        self.dirigida = QCheckBox(tr("Directed"))
        limpiar = QPushButton(tr("Clear matrix"))
        for control in (QLabel(tr("Vertices")), self.orden, self.dirigida, limpiar):
            fila.addWidget(control)
        self.tabla = QTableWidget()
        self.tabla.horizontalHeader().setDefaultSectionSize(50)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        botones.addButton(tr("Create graph"), QDialogButtonBox.ButtonRole.AcceptRole)
        botones.accepted.connect(self.crear)
        botones.rejected.connect(self.reject)
        for control in (self.tabla, self.aviso, botones):
            layout.addWidget(control)
        self.orden.valueChanged.connect(self.dimension)
        self.dirigida.toggled.connect(self.instruccion)
        limpiar.clicked.connect(self.tabla.clearContents)
        if red and 0 < len(red.nodos) <= self.orden.maximum():
            self.orden.setValue(len(red.nodos))
            self.dimension()
            self.dirigida.setChecked(any(red.salidas.values()))
            for i, fila in enumerate(red.matrices(0)[2]):
                for j, valor in enumerate(fila):
                    if valor:
                        self.tabla.setItem(i, j, QTableWidgetItem(str(valor)))
        else:
            self.orden.setValue(4)
        self.tabla.cellChanged.connect(self.reflejar)
        self.instruccion()

    def instruccion(self):
        self.aviso.setText(tr("Rows are sources. Empty cells count as zero.") if self.dirigida.isChecked()
                           else tr("Entries mirror automatically. Use 2 per loop. Empty cells count as zero."))

    def dimension(self):
        n = self.orden.value()
        self.tabla.setRowCount(n)
        self.tabla.setColumnCount(n)

    def reflejar(self, i, j):
        if i != j and not self.dirigida.isChecked():
            item = self.tabla.item(i, j)
            self.tabla.blockSignals(True)
            self.tabla.setItem(j, i, QTableWidgetItem(item.text() if item else ""))
            self.tabla.blockSignals(False)

    def crear(self):
        n = self.orden.value()
        datos = []
        for i in range(n):
            fila = []
            for j in range(n):
                item = self.tabla.item(i, j)
                texto = item.text().strip() if item else ""
                if texto and (not texto.isdecimal() or len(texto) > 6):
                    self.tabla.setCurrentCell(i, j)
                    self.aviso.setText(tr("Use nonnegative integers."))
                    return
                fila.append(int(texto or "0"))
            datos.append(fila)
        try:
            dirigida = self.dirigida.isChecked()
            self.datos = posiciones_circulo(n), enlaces_matriz(datos, dirigida), None, dirigida
        except ValueError as error:
            self.aviso.setText(str(error))
            return
        self.accept()
