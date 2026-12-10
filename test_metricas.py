import unittest

import networkx as nx

from metricas import avanzadas, cromatico, resumen


class Propiedades(unittest.TestCase):
    def test_bipartito_completo(self):
        g = nx.complete_bipartite_graph(3, 3)
        datos = resumen(g.nodes, g.edges) | avanzadas(g.nodes, g.edges, False)
        self.assertEqual(datos, {
            "Order": 6, "Size": 9, "Maximum degree": 3, "Minimum degree": 3,
            "Degree sequence": "(3, 3, 3, 3, 3, 3)", "Connected": True,
            "Bipartite": True, "Regular": True, "Planar": False, "Diameter": 2,
            "Radius": 2, "Chromatic number": 2,
        })

    def test_vacio_y_aislado(self):
        self.assertEqual(resumen([], []), {"Order": 0, "Size": 0})
        self.assertEqual(resumen([1], [])["Chromatic number"], 1)
        self.assertEqual(avanzadas([1], [], False), {"Planar": True, "Diameter": 0, "Radius": 0})

    def test_lazo_paralelas_y_aislado(self):
        enlaces = [(1, 1), (1, 2), (1, 2)]
        datos = resumen([1, 2, 3], enlaces)
        self.assertEqual(datos["Degree sequence"], "(4, 2, 0)")
        self.assertFalse(datos["Connected"])
        self.assertFalse(datos["Bipartite"])
        self.assertEqual(datos["Chromatic number"], "No coloring")
        self.assertEqual(avanzadas([1, 2, 3], enlaces, False), {"Planar": True})

    def test_coloracion(self):
        self.assertEqual(cromatico(nx.complete_graph(5)), 5)
        self.assertEqual(cromatico(nx.cycle_graph(5)), 3)
        self.assertEqual(cromatico(nx.mycielski_graph(4)), 4)
        self.assertEqual(cromatico(nx.mycielski_graph(4), 0), "3 ≤ χ ≤ 4")
