from PySide6.QtCore import QPointF

from nodos import Nodo


PLANTILLAS = {
    "Commutative square": ([(0,0,"A"),(1,0,"B"),(0,1,"C"),(1,1,"D")],
                           [(0,1,"f"),(0,2,"g"),(1,3,"h"),(2,3,"k")]),
    "Commutative triangle": ([(0,0,"A"),(1,0,"B"),(1,1,"C")],
                             [(0,1,"f"),(1,2,"g"),(0,2,r"g\circ f")]),
    "Short exact sequence": ([(i,0,t) for i,t in enumerate(("0","A","B","C","0"))],
                             [(0,1,""),(1,2,"i"),(2,3,"p"),(3,4,"")]),
}


def objeto(escena, posicion, texto, celda=None):
    nodo = Nodo(escena.siguiente_numero)
    escena.siguiente_numero += 1
    nodo.forma = "formula"
    nodo.celda_diagrama = celda
    nodo.cambiar_etiqueta(texto, "latex")
    nodo.setPos(posicion)
    escena.addItem(nodo)
    return nodo


def flecha(escena, a, b, texto="", estilo="math_simple"):
    origen, destino = sorted((a,b), key=lambda n:n.numero)
    arista = escena.insertar_arista(origen, destino, invertida=origen is not a)
    arista.forma_punta = estilo
    arista.cambiar_sentido("destino")
    arista.cambiar_etiqueta(texto, "latex")
    arista.cambiar_ubicacion_texto("etiqueta", .5, -16, False)
    return arista


def plantilla(escena, nombre):
    puntos, enlaces = PLANTILLAS[nombre]
    nodos = [objeto(escena, QPointF(x*140, y*100), texto, (x,y)) for x,y,texto in puntos]
    for a,b,texto in enlaces:
        estilo = {"i":"math_inclusion","p":"math_sobreyectiva"}.get(texto, "math_simple")
        flecha(escena, nodos[a], nodos[b], texto, estilo)
    escena.historial.registrar("Create commutative diagram")


def extender(escena, fila):
    nodos = [n for n in escena.items() if isinstance(n, Nodo) and n.forma=="formula"]
    if not nodos:
        objeto(escena, QPointF(), "A", (0,0))
    else:
        def celda(n):
            return n.celda_diagrama or (round(n.x()/140), round(n.y()/100))

        eje, otro = (0,1) if fila else (1,0)
        indice = max(celda(n)[otro] for n in nodos)+1
        borde = max(n.y() if fila else n.x() for n in nodos) + (100 if fila else 140)
        nuevos = []
        for coord in sorted({celda(n)[eje] for n in nodos}):
            extremo = max((n for n in nodos if celda(n)[eje]==coord), key=lambda n:celda(n)[otro])
            pos = QPointF(extremo.x(),borde) if fila else QPointF(borde,extremo.y())
            celda_nueva = (coord,indice) if fila else (indice,coord)
            nuevo = objeto(escena,pos,f"X_{{{escena.siguiente_numero}}}",celda_nueva)
            flecha(escena,extremo,nuevo)
            if nuevos:
                flecha(escena,nuevos[-1],nuevo)
            nuevos.append(nuevo)
    escena.historial.registrar("Extend diagram")
