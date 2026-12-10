import os
from pathlib import Path
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from algoritmos import DIJKSTRA, pasos_algoritmo
from archivos_grafo import capturar_grafo
from exportar_tikz import generar_tikz
from formatos_latex import beamer, documento, figura, tabla
from intercambio_tikz import importar_tikz, MARCA
from main import crear_ventana
from red import Red, generar_familia
from reproductor import Reproductor


class Latex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.ventana = crear_ventana()
        cls.editor = cls.ventana.editor

    def setUp(self):
        self.vista = self.editor.crear_vista()
        self.escena = self.vista.scene()
        puntos, enlaces = generar_familia("Ciclo", 4)
        self.editor.herramientas.poblar(self.escena, puntos, enlaces, dirigidas=True, pesos=[3, 2, 4, 1])
        red = Red(self.escena)
        red.nodos[1].cambiar_etiqueta(r"\alpha_1", "latex")
        red.nodos[2].cambiar_etiqueta("A & B", "texto")
        self.escena.insertar_arista(red.nodos[2], red.nodos[2])

    def test_intercambio(self):
        codigo = generar_tikz(self.escena)
        for formato in (codigo, documento(codigo), figura(codigo, "A & B", "fig:ejemplo")):
            copia = self.editor.crear_vista()
            self.assertTrue(importar_tikz(copia.scene(), formato))
            self.assertEqual(capturar_grafo(self.escena), capturar_grafo(copia.scene()))
            copia.deleteLater()

    def test_figura_y_tabla(self):
        codigo = figura("TikZ", "A & B 30%", "fig:a b")
        self.assertIn(r"\caption{A \& B 30\%}", codigo)
        self.assertIn(r"\label{fig:a-b}", codigo)
        self.assertIn(r"$\chi$", tabla({"Chromatic number": "3 ≤ χ ≤ 5"}))

    def test_importacion_antigua(self):
        for nombre, cuenta in (("grafo", 8), ("grafo2", 5), ("grafo3", 6)):
            copia = self.editor.crear_vista()
            ruta = Path(__file__).parent / "Pruebas" / (nombre + ".tex")
            self.assertFalse(importar_tikz(copia.scene(), ruta.read_text(encoding="utf-8")))
            self.assertEqual(len(Red(copia.scene()).aristas), cuenta)
            copia.deleteLater()

    def test_datos_invalidos(self):
        for codigo in (MARCA+"abcd", r"\input{archivo}", MARCA+"%%%"):
            self.assertRaises(ValueError, importar_tikz, self.escena, codigo)

    def test_beamer(self):
        red = Red(self.escena)
        pasos = list(pasos_algoritmo(red, DIJKSTRA, 1, 3))
        panel = Reproductor(self.ventana, self.vista, red, DIJKSTRA, pasos)
        codigo = beamer(panel)
        self.assertEqual(codigo.count(r"\begin{frame}"), len(pasos))
        self.assertIn("Total weight", codigo)
        self.assertEqual(panel.indice, 0)
        copia = self.editor.crear_vista()
        self.assertTrue(importar_tikz(copia.scene(), codigo))
        self.assertEqual(capturar_grafo(self.escena), capturar_grafo(copia.scene()))
        panel.close()
