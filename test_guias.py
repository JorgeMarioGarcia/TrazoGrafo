import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from adornos import LineaLibre
from guias import Guias
from main import crear_ventana
from red import Red


class GeometriaGuias(unittest.TestCase):
    def test_borde_y_zoom(self):
        guias = Guias(QRectF(0, 0, 20, 30), [QRectF(100, 200, 60, 10)])
        libre = QPointF(104, 40)
        self.assertEqual(guias.ajustar(libre, libre, 1), QPointF(100, 40))
        self.assertEqual(guias.ajustar(libre, libre, 2), libre)

    def test_repetir_espacio_vertical(self):
        guias = Guias(QRectF(0, 0, 30, 20), [QRectF(0, 0, 30, 10), QRectF(0, 40, 30, 40)])
        libre = QPointF(2, 114)
        self.assertEqual(guias.ajustar(libre, libre, 1), QPointF(0, 110))
        self.assertEqual([b-a for _, a, b, _, tipo in guias.trazos if tipo == 'igual'], [30, 30])

    def test_centrar_entre_vecinos_de_ancho_distinto(self):
        guias = Guias(QRectF(0, 0, 30, 20), [QRectF(0, 0, 50, 20), QRectF(150, 0, 20, 20)])
        libre = QPointF(82, 0)
        self.assertEqual(guias.ajustar(libre, libre, 1), QPointF(85, 0))
        self.assertEqual([b-a for _, a, b, _, tipo in guias.trazos if tipo == 'igual'], [35, 35])


class ArrastreGuias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ventana = crear_ventana()
        self.ventana.show()
        editor = self.ventana.editor
        editor.herramientas.crear_generado("Guias", [
            QPointF(-120, 0), QPointF(120, 0), QPointF(0, 100)
        ], [], None, True)
        self.escena = editor.escena
        self.escena.opcion_guias = None
        self.vista = self.escena.views()[0]
        self.app.processEvents()
        self.vista.resetTransform()
        self.vista.centerOn(0, 0)
        self.app.processEvents()
        self.panel = self.vista.viewport()
        self.nodo = Red(self.escena).nodos[3]

    def tearDown(self):
        self.ventana.hide()
        self.ventana.deleteLater()

    def test_alt_y_deshacer(self):
        cursor = self.vista.mapFromScene(QPointF(4, 3))
        QTest.mousePress(self.panel, Qt.LeftButton, pos=self.vista.mapFromScene(self.nodo.pos()))
        QTest.mouseMove(self.panel, cursor)
        self.assertEqual(self.nodo.pos(), QPointF())
        self.assertEqual(sum(t[-1] == 'igual' for t in self.escena.guias.trazos), 2)
        QTest.keyPress(self.vista, Qt.Key_Alt)
        self.assertEqual(self.nodo.pos(), QPointF(4, 3))
        self.assertFalse(self.escena.guias.trazos)
        QTest.keyRelease(self.vista, Qt.Key_Alt)
        QTest.mouseRelease(self.panel, Qt.LeftButton, pos=cursor)
        self.assertIsNone(self.escena.guias)
        self.assertEqual(self.nodo.pos(), QPointF())
        self.escena.historial.undo()
        self.assertEqual(Red(self.escena).nodos[3].pos(), QPointF(0, 100))

    def test_seleccion_mixta(self):
        linea = LineaLibre(QPointF(30, 100), QPointF(70, 100), True)
        self.escena.addItem(linea)
        linea.setSelected(True)
        self.nodo.setSelected(True)
        cursor = self.vista.mapFromScene(QPointF(-23, 2))
        QTest.mousePress(self.panel, Qt.LeftButton, pos=self.vista.mapFromScene(self.nodo.pos()))
        QTest.mouseMove(self.panel, cursor)
        QTest.mouseRelease(self.panel, Qt.LeftButton, pos=cursor)
        self.assertEqual(self.nodo.pos(), QPointF(-25, 0))
        self.assertEqual(linea.pos() - self.nodo.pos(), QPointF(30, 0))
