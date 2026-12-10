import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from algoritmos import (
    BELLMAN, BFS, COLOR, DFS, DIJKSTRA, EULER, FLOYD, FLUJO, KRUSKAL, PRIM,
    pasos_algoritmo,
)
from main import crear_ventana
from exportar_tikz import generar_tikz
from red import Red
from reproductor import Reproductor


class Animaciones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.ventana = crear_ventana()
        cls.editor = cls.ventana.editor

    def grafo(self, enlaces, pesos, dirigido=False):
        self.vista = self.editor.crear_vista()
        escena = self.vista.scene()
        puntos = [QPointF(100 * i, 0) for i in range(4)]
        self.editor.herramientas.poblar(escena, puntos, enlaces, dirigidas=dirigido, pesos=pesos)
        self.red = Red(escena)

    def pasos(self, nombre, s=1, t=4):
        return list(pasos_algoritmo(self.red, nombre, s, t))

    def test_ruta_y_reproduccion(self):
        self.grafo([(0, 1), (0, 1), (1, 3), (0, 2)], [8, 2, 3, 1], True)
        for nombre in (DIJKSTRA, BELLMAN, FLOYD):
            pasos = self.pasos(nombre)
            self.assertEqual(pasos[-1].nodos, (1, 2, 4))
            self.assertEqual([a.peso for a in pasos[-1].aristas], [2, 3])
            self.assertFalse(self.pasos(nombre, 4, 1)[-1].nodos)
            self.assertEqual(self.pasos(nombre, 2, 2)[-1].nodos, (2,))
        pasos = self.pasos(DIJKSTRA)
        d = Reproductor(self.ventana, self.vista, self.red, DIJKSTRA, pasos)
        d.velocidad.setCurrentIndex(3)
        d.play.click()
        QTest.qWait(330)
        d.play.click()
        self.assertEqual(d.indice, 1)
        self.assertFalse(d.timer.isActive())
        d.anterior.click()
        self.assertEqual(d.indice, 0)
        d.manual(len(pasos)-1)
        self.assertEqual([n.numero for n in self.vista.recorrido[0]], [1, 2, 4])
        self.vista.grab()
        self.vista.limpiar_resaltado()
        self.assertIsNone(self.vista.recorrido)
        d.close()

    def test_exportacion_final(self):
        self.grafo([(0, 1), (0, 1), (1, 3)], [7, 2, 3], True)
        pasos = self.pasos(DIJKSTRA)
        d = Reproductor(self.ventana, self.vista, self.red, DIJKSTRA, pasos)
        escena = self.vista.scene()
        self.assertEqual(len(self.vista.recorrido[0]), 1)
        codigo = generar_tikz(escena, self.vista.resultado)
        self.assertEqual(codigo.count("fill=grafocolorDC1935"), 3)
        self.assertEqual(codigo.count(r"\draw[grafocolorDC1935"), 2)
        self.assertNotIn("Algorithm result", generar_tikz(escena))
        d.close()
        self.assertEqual(self.vista.recorrido, self.vista.resultado)
        self.vista.limpiar_resaltado()
        self.assertIsNone(self.vista.resultado)

    def test_recorridos(self):
        self.grafo([(0, 1), (0, 2), (1, 3)], [1, 1, 1], True)
        for nombre, orden in ((BFS, [1, 2, 3, 4]), (DFS, [1, 2, 4, 3])):
            self.assertEqual([v for p in self.pasos(nombre) for v in p.nodos], orden)
        self.assertRaises(ValueError, self.pasos, PRIM)
        self.assertRaises(ValueError, self.pasos, EULER)

    def test_arbol_color_euler(self):
        self.grafo([(0, 1), (1, 2), (2, 3), (3, 0)], [1, 2, 3, 4])
        for nombre in (PRIM, KRUSKAL):
            self.assertEqual(sum(a.peso for p in self.pasos(nombre) for a in p.aristas), 6)
        self.assertEqual(len({p.color for p in self.pasos(COLOR)[:-1]}), 2)
        ruta = [v for p in self.pasos(EULER) for v in p.nodos]
        self.assertEqual(len(ruta), 5)
        self.assertEqual(ruta[0], ruta[-1])

    def test_flujo_y_pesos_negativos(self):
        self.grafo([(0, 1), (0, 1), (1, 3), (0, 3)], [2, 3, 4, 2], True)
        self.assertEqual(self.pasos(FLUJO)[-1].texto, "Maximum flow: 6")
        self.grafo([(0, 1), (1, 3), (3, 1)], [1, -2, 1], True)
        for nombre in (DIJKSTRA, FLUJO, BELLMAN, FLOYD):
            self.assertRaises(ValueError, self.pasos, nombre)
