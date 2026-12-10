import os
import unittest
from itertools import combinations
from math import hypot

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import networkx as nx
from PySide6.QtCore import QLineF, QTimer
from PySide6.QtWidgets import QApplication

from biblioteca import DESCRIPCIONES, SOLIDOS, especial
from main import crear_ventana
from red import Red


class Biblioteca(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_catalogo(self):
        esperados = {
            "Petersen": (10, 15), "Heawood": (14, 21), "Grötzsch": (11, 20),
            "Hypercube": (16, 32), "Wheel": (9, 16), "Star": (8, 7),
            "Kneser": (10, 15), "Binary tree": (15, 14), "Tetrahedron": (4, 6),
            "Cube": (8, 12), "Octahedron": (6, 12), "Dodecahedron": (20, 30),
            "Icosahedron": (12, 30),
        }
        self.assertEqual(esperados.keys(), DESCRIPCIONES.keys())
        for nombre, medidas in esperados.items():
            with self.subTest(nombre=nombre):
                puntos, enlaces = especial(nombre)
                self.assertEqual((len(puntos), len(enlaces)), medidas)
                self.assertEqual(set(range(len(puntos))), set(nx.Graph(enlaces)))
                self.assertEqual(nx.Graph(enlaces).size(), len(enlaces))
                self.assertTrue(all(hypot(a.x()-b.x(), a.y()-b.y()) > 44
                                    for a, b in combinations(puntos, 2)))

    def test_poliedros_sin_cruces(self):
        for nombre in SOLIDOS:
            p, enlaces = especial(nombre)
            for (a, b), (c, d) in combinations(enlaces, 2):
                if len({a, b, c, d}) == 4:
                    tipo, _ = QLineF(p[a], p[b]).intersects(QLineF(p[c], p[d]))
                    self.assertNotEqual(tipo, QLineF.IntersectionType.BoundedIntersection, nombre)

    def test_parametros(self):
        self.assertTrue(nx.is_isomorphic(nx.Graph(especial("Kneser", 5, 2)[1]), nx.petersen_graph()))
        self.assertRaises(ValueError, especial, "Kneser", 4, 3)
        self.assertRaises(ValueError, especial, "Kneser", 100, 50)
        self.assertEqual(len(especial("Binary tree", 0)[0]), 1)
        for n in range(1, 8):
            puntos, enlaces = especial("Hypercube", n)
            self.assertEqual(len(puntos), 2**n)
            self.assertEqual(len(enlaces), n * 2**(n-1))
            self.assertTrue(all((a ^ b).bit_count() == 1 for a, b in enlaces))

    def test_documentos(self):
        ventana = crear_ventana()
        ventana.show()
        editor = ventana.editor
        editor.nuevo_grafo()
        original = editor.escena

        def elegir():
            dialogo = self.app.activeModalWidget()
            dialogo.lista.setCurrentRow(list(DESCRIPCIONES).index("Kneser"))
            dialogo.n.setValue(100)
            if dialogo.crear.isEnabled():
                dialogo.reject()
                return
            dialogo.n.setValue(6)
            dialogo.crear.click()

        QTimer.singleShot(0, elegir)
        editor.herramientas.biblioteca()
        self.assertIsNot(original, editor.escena)
        self.assertFalse(original.items())
        red = Red(editor.escena)
        self.assertEqual((len(red.nodos), len(red.aristas)), (15, 45))
        editor.escena.historial.undo()
        self.assertFalse(editor.escena.items())
        editor.escena.historial.redo()
        self.assertEqual(len(Red(editor.escena).aristas), 45)
        ventana.hide()
        ventana.deleteLater()
