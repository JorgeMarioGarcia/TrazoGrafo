import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from adornos import TextoLibre, LineaLibre
from archivos_grafo import capturar_grafo, restaurar_grafo
from exportar_tikz import generar_tikz
from formas import Rectangulo
from intercambio_tikz import importar_tikz
from main import crear_ventana, EscenaGrafo
from nodos import Nodo
from transformar import Transformacion


class Transformar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.ventana = crear_ventana()
        self.ventana.show()
        self.editor = self.ventana.editor
        self.editor.nuevo_grafo()
        self.escena = self.editor.escena
        self.vista = self.escena.views()[0]
        self.rect = Rectangulo(100, 60)
        self.escena.addItem(self.rect)
        self.rect.setSelected(True)
        self.escena.historial.registrar("Rectangle")
        self.editor.transformar.trigger()
        self.panel = self.editor.panel.transformacion
        self.app.processEvents()
        self.vista.resetTransform()
        self.vista.centerOn(0, 0)
        self.app.processEvents()

    def tearDown(self):
        self.ventana.hide()
        self.ventana.deleteLater()

    def test_medidas_y_reflejos(self):
        for campo, valor in zip(self.panel.campos, (10, 20, 120, 90, 90)):
            campo.setValue(valor)
        self.panel.botones[0].click()
        self.assertEqual(self.rect.mapToScene(QPointF(50, 30)), QPointF(-35, 80))
        self.panel.botones[1].click()
        self.assertEqual(self.rect.mapToScene(QPointF(50, 30)), QPointF(55, 80))
        self.panel.botones[2].click()
        self.assertEqual(self.rect.mapToScene(QPointF(50, 30)), QPointF(55, -40))
        copia = EscenaGrafo()
        restaurar_grafo(copia, capturar_grafo(self.escena))
        self.assertEqual(copia.items()[0].sceneTransform(), self.rect.sceneTransform())

    def arrastrar(self, indice, destino, cancelar=False):
        lienzo = self.vista.viewport()
        inicio = self.panel.puntos()[indice].toPoint()
        fin = self.vista.mapFromScene(destino)
        QTest.mousePress(lienzo, Qt.LeftButton, pos=inicio)
        QTest.mouseMove(lienzo, fin)
        if cancelar:
            QTest.keyClick(self.vista, Qt.Key_Escape)
        QTest.mouseRelease(lienzo, Qt.LeftButton, pos=fin)

    def test_controles_y_deshacer(self):
        antes = capturar_grafo(self.escena)
        self.arrastrar(2, QPointF(70, 50), True)
        self.assertEqual(capturar_grafo(self.escena), antes)
        self.arrastrar(2, QPointF(70, 50))
        self.assertEqual(self.rect.mapToScene(QPointF(-50, -30)), QPointF(-50, -30))
        self.assertEqual(self.panel.campos[2].value(), 120)
        self.arrastrar(4, QPointF(90, 10))
        self.assertEqual(self.panel.campos[-1].value(), 90)
        self.escena.historial.undo()
        self.escena.historial.undo()
        self.assertEqual(capturar_grafo(self.escena), antes)

    def test_tikz_y_edicion_texto(self):
        texto = TextoLibre(QPointF(50, 50))
        linea = LineaLibre(QPointF(-50, 0), QPointF(50, 0), True)
        for item in (texto, linea):
            self.escena.addItem(item)
            item.setSelected(True)
        self.panel.campos[-1].setValue(90)
        self.panel.botones[0].click()
        self.assertEqual(linea.linea.dx(), 0)
        self.assertEqual(linea.linea.dy(), 100)
        centro = texto.sceneBoundingRect().center()
        texto.cambiar_etiqueta("Numerador", "texto")
        self.assertEqual(texto.sceneBoundingRect().center(), centro)
        codigo = generar_tikz(self.escena)
        self.assertIn("cm={", codigo)
        copia = EscenaGrafo()
        self.assertTrue(importar_tikz(copia, codigo))
        self.assertEqual(capturar_grafo(copia), capturar_grafo(self.escena))

    def test_curva_con_nodos(self):
        a, b = Nodo(1), Nodo(2)
        b.setPos(100, 0)
        self.escena.addItem(a)
        self.escena.addItem(b)
        arista = self.escena.insertar_arista(a, b)
        arista.cambiar_trazado("curva", 30)
        original = arista.path().pointAtPercent(0.5)
        base = Transformacion([a, b])
        base.aplicar(base.centro, base.ancho, base.alto, 90)
        self.assertEqual(arista.path().pointAtPercent(0.5), QPointF(50-original.y(), 0))
        self.assertEqual(a.pos(), QPointF(50, -50))
