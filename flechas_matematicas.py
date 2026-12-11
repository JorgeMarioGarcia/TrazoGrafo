"""Geometry shared by the canvas and TikZ export."""
from math import hypot
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath

from recorrido import paralela

FLECHAS = (("→  Simple", "math_simple"), ("⇒  Double", "math_doble"),
           ("↪  Inclusion", "math_inclusion"), ("↠  Surjection", "math_sobreyectiva"))


def parametro_borde(camino, nodo, final):
    extremo, signo = (1., -1) if final else (0., 1)
    def dentro(t):
        return nodo.shape().contains(nodo.mapFromScene(camino.pointAtPercent(t)))
    if not dentro(extremo):
        return extremo
    interior = extremo
    for paso in range(1, 65):
        exterior = extremo + signo*paso/64
        if not dentro(exterior):
            for _ in range(14):
                medio = (interior+exterior)/2
                if dentro(medio):
                    interior = medio
                else:
                    exterior = medio
            return exterior
        interior = exterior
    return 1. if not final else 0.


def recortar(camino, inicio, fin):
    if inicio >= fin:
        return QPainterPath()
    a, b = camino.pointAtPercent(inicio), camino.pointAtPercent(fin)
    resultado = QPainterPath(a)
    if camino.elementCount() == 4 and camino.elementAt(1).isCurveTo():
        puntos = [QPointF(camino.elementAt(i).x, camino.elementAt(i).y) for i in range(4)]
        def derivada(t):
            return ((puntos[1]-puntos[0])*(1-t)**2 + (puntos[2]-puntos[1])*(2*t*(1-t))
                    + (puntos[3]-puntos[2])*t*t)
        resultado.cubicTo(a + derivada(inicio)*(fin-inicio), b - derivada(fin)*(fin-inicio), b)
    else:
        resultado.lineTo(b)
    return resultado


def trazos_flecha(arista):
    camino = arista.path()
    if camino.isEmpty():
        return []
    inicio = 0. if arista.origen.forma == "formula" else parametro_borde(camino, arista.origen, False)
    fin = 1. if arista.destino.forma == "formula" else parametro_borde(camino, arista.destino, True)
    cuerpo = recortar(camino, inicio, fin)
    if cuerpo.isEmpty():
        return []
    if arista.invertida != (arista.sentido == "origen"):
        cuerpo = cuerpo.toReversed()
    grosor = arista.pen().widthF()
    largo = min((7 + grosor)*arista.escala_punta, cuerpo.length()/5)
    separacion = min(grosor/2 + 1.25, largo/3)
    doble = arista.forma_punta == "math_doble"
    if doble:
        # Stop the two shafts where they meet the sloping sides of the tip.
        margen = cuerpo.percentAtLength(max(0., cuerpo.length()-2*separacion))
        borde = recortar(cuerpo, cuerpo.percentAtLength(2*separacion) if arista.sentido=="ambos" else 0., margen)
        partes = [paralela(borde, separacion), paralela(borde, -separacion)]
    else:
        partes = [cuerpo]

    def punta(t, signo):
        p = cuerpo.pointAtPercent(t)
        delta = (cuerpo.pointAtPercent(min(1.,t+.001))-cuerpo.pointAtPercent(max(0.,t-.001))) * signo
        eje = delta / (hypot(delta.x(), delta.y()) or 1)
        normal = QPointF(-eje.y(), eje.x())
        for retroceso in ([0, largo*.7] if arista.forma_punta=="math_sobreyectiva" else [0]):
            extremo = p - eje*retroceso
            base = extremo-eje*largo
            v = QPainterPath(base+normal*(largo/2))
            v.lineTo(extremo)
            v.lineTo(base-normal*(largo/2))
            partes.append(v)
    punta(1., 1)
    if arista.sentido == "ambos":
        punta(0., -1)
    if arista.flecha_media:
        punta(.5, 1)
    if arista.forma_punta == "math_inclusion":
        p = cuerpo.pointAtPercent(0.)
        delta = cuerpo.pointAtPercent(.001)-p
        eje = delta/(hypot(delta.x(), delta.y()) or 1)
        normal = QPointF(-eje.y(), eje.x())
        radio = largo*.45
        gancho = QPainterPath(p)
        gancho.cubicTo(p-eje*radio*1.4, p+normal*radio*2-eje*radio*1.4, p+normal*radio*2)
        partes.append(gancho)
    return partes
