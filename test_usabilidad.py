import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication, QMessageBox, QTableWidgetItem

from adornos import LineaLibre, TextoLibre
from formas import Elipse, Rectangulo
from archivos_grafo import capturar_grafo, leer_grafo
from dialogo_operaciones import DialogoOperaciones
from distribucion import fuerzas, reducir_cruces, renumerar
from main import crear_ventana
from matriz import EditorMatriz, enlaces_matriz
from organizacion import CLAVE_BLOQUEADO
from red import Red


class Usabilidad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ventana = crear_ventana()
        self.ventana.show()
        self.editor = self.ventana.editor
        self.editor.herramientas.crear_generado("X", [
            QPointF(0, 0), QPointF(100, 100), QPointF(0, 100), QPointF(100, 0)
        ], [(0, 1), (2, 3)], None, True)
        self.escena = self.editor.escena

    def tearDown(self):
        self.ventana.hide()
        self.ventana.deleteLater()

    def test_alinear_y_distribuir_objetos(self):
        linea = LineaLibre(QPointF(10, 10), QPointF(50, 10), True)
        texto = TextoLibre(QPointF(50, 20))
        circulo = Elipse(15, 15, True)
        circulo.setPos(70, 60)
        rectangulo = Rectangulo(80, 30)
        rectangulo.setPos(150, 81)
        for item in (linea, texto, circulo, rectangulo):
            self.escena.addItem(item)
            item.setSelected(True)
        self.escena.historial.registrar("Draw")
        antes = capturar_grafo(self.escena)
        fila, columna, horizontal, vertical = [
            accion for accion, _ in self.editor.acciones_ordenar_objetos
        ]
        self.assertTrue(horizontal.isEnabled())
        self.assertFalse(self.editor.agrandar_nodos.isEnabled())
        horizontal.trigger()
        self.assertEqual(texto.sceneBoundingRect().center().x(), 70)
        self.assertEqual(circulo.pos().x(), 110)
        self.escena.historial.undo()
        self.assertEqual(capturar_grafo(self.escena), antes)
        for item in self.escena.items():
            if isinstance(item, (LineaLibre, TextoLibre, Elipse, Rectangulo)):
                item.setSelected(True)
        vertical.trigger()
        alturas = sorted(item.sceneBoundingRect().center().y() for item in self.escena.selectedItems())
        for indice, altura in enumerate(alturas):
            self.assertAlmostEqual(altura, 10 + indice * 71 / 3)
        fila.trigger()
        for item in self.escena.selectedItems():
            self.assertAlmostEqual(item.sceneBoundingRect().center().y(), 45.5)
        nodo = Red(self.escena).nodos[1]
        nodo.setSelected(True)
        columna.trigger()
        self.assertEqual(nodo.pos().x(), 75)
        for item in self.escena.selectedItems():
            self.assertAlmostEqual(item.sceneBoundingRect().center().x(), 75)

    def test_linea_flecha_y_grupo(self):
        self.assertNotIn("flecha", self.editor.modos)
        self.editor.modos["linea"].trigger()
        self.escena.marcar_linea(QPointF(0, 10))
        self.escena.marcar_linea(QPointF(0, 50))
        self.editor.modos["seleccionar"].trigger()
        linea = next(i for i in self.escena.items() if isinstance(i, LineaLibre))
        linea.setSelected(True)
        self.assertFalse(linea.flecha)
        self.editor.panel.panel_linea.flecha.click()
        self.assertTrue(linea.flecha)
        nodo = Red(self.escena).nodos[1]
        nodo.setSelected(True)
        fila = self.editor.acciones_ordenar_objetos[0][0]
        self.assertTrue(fila.isEnabled())
        self.editor.herramientas.agrupar()
        self.assertFalse(fila.isEnabled())
        otro = Red(self.escena).nodos[2]
        otro.setSelected(True)
        fila.trigger()
        self.assertEqual(linea.pos() - nodo.pos(), QPointF(0, 10))
        self.assertEqual(otro.pos().y(), 57.5)
        self.assertEqual(nodo.pos().y(), 42.5)

    def test_recuperar(self):
        with TemporaryDirectory() as tmp:
            auto = self.editor.recuperacion
            auto.carpeta = Path(tmp)
            doc = self.editor.area.currentSubWindow()
            auto.guardar()
            ruta, seguro, _ = auto.copias[doc]
            self.assertEqual(leer_grafo(ruta)["elementos"], capturar_grafo(self.escena)["elementos"])
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Open) as pregunta:
                auto.recuperar()
                pregunta.assert_not_called()
                seguro.unlock()
                auto.copias.clear()
                auto.recuperar()
            self.assertEqual(len(self.editor.area.subWindowList()), 2)
            self.assertEqual(capturar_grafo(self.escena), capturar_grafo(self.editor.escena))
            copia = self.editor.area.currentSubWindow()
            self.assertIsNone(copia.ruta)
            copia.cierre_autorizado = True
            copia.close()
            self.assertFalse(ruta.exists())

    def test_guardar_sin_sobrescribir(self):
        with TemporaryDirectory() as tmp:
            auto = self.editor.recuperacion
            auto.carpeta = Path(tmp) / "copies"
            doc = self.editor.area.currentSubWindow()
            doc.guardar(Path(tmp) / "original.grafo")
            original = doc.ruta.read_bytes()
            self.escena.agregar_nodo(QPointF(400, 0))
            auto.guardar()
            self.assertEqual(doc.ruta.read_bytes(), original)
            self.assertIn(doc, auto.copias)
            self.escena.historial.undo()
            auto.guardar()
            self.assertFalse(auto.copias)

    def test_renumerar(self):
        Red(self.escena).nodos[2].cambiar_etiqueta("X", "texto")
        self.escena.historial.registrar("Label")
        antes = capturar_grafo(self.escena)
        renumerar(self.escena, 10)
        red = Red(self.escena)
        self.assertEqual(list(red.nodos), [10, 11, 12, 13])
        self.assertEqual(red.nodos[11].etiqueta.text(), "X")
        self.assertEqual(list(self.escena.aristas_por_par), [(10, 11), (12, 13)])
        self.assertEqual(red.dijkstra(10, 11)[0], [10, 11])
        self.escena.historial.undo()
        self.assertEqual(capturar_grafo(self.escena), antes)

    def test_distribucion(self):
        red = Red(self.escena)
        puntos, antes, despues = reducir_cruces(red, 80)
        self.assertEqual((antes, despues), (1, 0))
        red.nodos[1].setData(CLAVE_BLOQUEADO, True)
        self.assertEqual(fuerzas(red, 80)[1], QPointF(0, 0))
        self.assertEqual(reducir_cruces(red, 80)[0][1], QPointF(0, 0))
        self.assertEqual(len(puntos), 4)

    def test_matriz(self):
        dialogo = EditorMatriz(self.ventana)
        dialogo.tabla.setItem(0, 1, QTableWidgetItem("2"))
        self.assertEqual(dialogo.tabla.item(1, 0).text(), "2")
        dialogo.tabla.setItem(0, 0, QTableWidgetItem("2"))
        dialogo.crear()
        self.assertEqual(dialogo.datos[1], [(0, 0), (0, 1), (0, 1)])
        self.assertEqual(enlaces_matriz([[1, 0], [1, 0]], True), [(0, 0), (1, 0)])
        self.assertRaises(ValueError, enlaces_matriz, [[1]], False)
        self.assertRaises(ValueError, enlaces_matriz, [[5001]], True)

    def test_idioma_y_tema(self):
        prefs = self.editor.preferencias
        anterior = capturar_grafo(self.escena)
        try:
            prefs.cambiar("es", False)
            prefs.aplicar_tema(True, False)
            self.app.processEvents()
            self.assertEqual(self.ventana.menuBar().actions()[0].text(), "&Archivo")
            dialogo = DialogoOperaciones(self.editor)
            dialogo.show()
            self.assertEqual(dialogo.operacion.currentText(), "Complemento")
            self.assertEqual(dialogo.operacion.currentData(), "Complement")
            self.assertTrue(self.ventana.palette().window().color().lightness() < 100)
            self.assertEqual(capturar_grafo(self.escena), anterior)
            dialogo.close()
        finally:
            prefs.cambiar("en", False)
            prefs.aplicar_tema(False, False)
        self.assertEqual(self.ventana.menuBar().actions()[0].text(), "&File")
