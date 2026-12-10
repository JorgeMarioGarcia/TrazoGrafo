import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import networkx as nx
from PySide6.QtCore import QPointF, QTimer
from PySide6.QtWidgets import QApplication

from archivos_grafo import capturar_grafo
from dialogo_operaciones import DialogoOperaciones
from main import crear_ventana
from operaciones import (
    CARTESIANO, COMPLEMENTO, CONTRACCION, FUERTE, JOIN, LINEA, TENSORIAL, UNION,
    operar, topologia,
)
from red import generar_familia, Red


def camino(n, dirigido=False):
    g = nx.path_graph(n, create_using=nx.DiGraph if dirigido else nx.Graph)
    for v in g:
        g.nodes[v]["pos"] = QPointF(100*v, 0)
    return g


class Operaciones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ocho_operaciones(self):
        g, h = camino(3), camino(2)
        for nombre, medidas in {
            COMPLEMENTO: (3, 1), UNION: (5, 3), JOIN: (5, 9),
            CARTESIANO: (6, 7), TENSORIAL: (6, 4), FUERTE: (6, 11),
            LINEA: (2, 1), CONTRACCION: (2, 1),
        }.items():
            with self.subTest(nombre=nombre):
                puntos, enlaces, etiquetas, dirigido = operar(nombre, g, h, (1, 2))
                self.assertEqual((len(puntos), len(enlaces)), medidas)
                self.assertEqual(len(set(etiquetas)), len(puntos))
                self.assertFalse(dirigido)
        self.assertEqual(list(g.edges), [(0, 1), (1, 2)])
        self.assertEqual(list(h.edges), [(0, 1)])

    def test_dirigidos(self):
        g, h = camino(3, True), camino(2, True)
        for nombre, cantidad in ((COMPLEMENTO, 4), (JOIN, 15), (CARTESIANO, 7),
                                (TENSORIAL, 2), (FUERTE, 9), (LINEA, 1)):
            _, enlaces, _, dirigido = operar(nombre, g, h)
            self.assertTrue(dirigido)
            self.assertEqual(len(enlaces), cantidad)
        g.add_edge(1, 0)
        self.assertEqual(len(operar(CONTRACCION, g, arista=(0, 1))[1]), 1)
        self.assertRaises(ValueError, operar, UNION, g, camino(2))

    def test_limites_y_vacios(self):
        self.assertRaises(ValueError, operar, COMPLEMENTO, camino(102))
        self.assertRaises(ValueError, operar, CARTESIANO, camino(100), camino(100))
        self.assertRaises(ValueError, operar, CONTRACCION, camino(1))
        self.assertFalse(operar(LINEA, camino(1))[0])
        self.assertFalse(operar(TENSORIAL, camino(0), camino(3))[0])

    def test_documentos(self):
        ventana = crear_ventana()
        ventana.show()
        editor = ventana.editor
        for n in (2, 3):
            editor.herramientas.crear_generado(f"P{n}", *generar_familia("Camino", n))
        originales = [d.widget().scene() for d in editor.area.subWindowList()]
        estados = [capturar_grafo(s) for s in originales]
        red = Red(editor.escena)
        red.aristas[-1].setSelected(True)
        dialogo = DialogoOperaciones(editor)
        dialogo.operacion.setCurrentText(CONTRACCION)
        self.assertEqual(dialogo.arista.currentData(), (2, 3))
        self.assertEqual(len(dialogo.datos[0]), 2)
        dialogo.deleteLater()

        def crear():
            activo = self.app.activeModalWidget()
            activo.operacion.setCurrentText(CARTESIANO)
            activo.crear.click()

        QTimer.singleShot(0, crear)
        editor.herramientas.operaciones()
        self.assertEqual(estados, [capturar_grafo(s) for s in originales])
        self.assertEqual(len(editor.area.subWindowList()), 3)
        self.assertEqual(len(Red(editor.escena).aristas), 7)
        editor.escena.historial.undo()
        self.assertFalse(editor.escena.items())
        editor.escena.historial.redo()
        self.assertEqual(len(Red(editor.escena).nodos), 6)
        nodos = Red(editor.escena).nodos
        editor.escena.insertar_arista(nodos[1], nodos[1])
        self.assertRaises(ValueError, topologia, Red(editor.escena))
        self.assertEqual(topologia(Red(editor.escena), True).size(), 7)
        ventana.hide()
        ventana.deleteLater()
