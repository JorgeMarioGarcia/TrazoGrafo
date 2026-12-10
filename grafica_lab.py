"""Plots shared by the interactive laboratory and its TikZ reports."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from analisis import POLINOMIO
from resultados_lab import espectro, evaluar


class GraficaLab(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(310)
        self.series = []

    def preparar(self, tipo, resultado):
        if tipo == POLINOMIO:
            coef = resultado["coeficientes"]
            inicio = next(k for k in range(1, len(coef)) if evaluar(coef, k))
            datos = {k: evaluar(coef, k) for k in range(max(0, inicio-1), inicio+5)}
            self.series = [("P(G,k)", datos, "#2563eb")]
        else:
            self.series = [("A", espectro(resultado["adyacencia"]), "#2563eb"),
                           ("L", espectro(resultado["laplaciana"]), "#0f766e")]
        self.update()

    def elementos(self):
        for i, (titulo, datos, color) in enumerate(self.series):
            alto = 300 / len(self.series)
            base = (i+1)*alto - 30
            minimo, maximo = min(datos), max(datos)
            pico = max(datos.values())
            yield "texto", 24, i*alto+14, titulo, color
            yield "linea", 22, base, 339, "#94a3b8"
            ultimo = -100
            for x,y in sorted(datos.items()):
                pos = 180 if minimo == maximo else 35 + 290*(x-minimo)/(maximo-minimo)
                altura = (alto-68)*(y/pico)
                yield "barra", pos, base, altura, color
                if pos-ultimo >= 46:
                    yield "texto", pos, base+14, f"{x:.4g}", "#334155"
                    valor = str(y) if y < 10000 else f"{y:.1e}"
                    yield "texto", pos, base-altura-10, valor, color
                    ultimo = pos

    def paintEvent(self, evento):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#f8fafc"))
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            escala = min(self.width()/360, self.height()/300)
            p.translate((self.width()-360*escala)/2, (self.height()-300*escala)/2)
            p.scale(escala, escala)
            fuente = p.font()
            fuente.setPixelSize(11)
            p.setFont(fuente)
            for tipo,x,y,valor,color in self.elementos():
                p.setPen(QPen(QColor(color), 3 if tipo == "barra" else 1))
                if tipo == "texto":
                    p.drawText(QRectF(x-34,y-10,68,20), Qt.AlignmentFlag.AlignCenter, valor)
                else:
                    fin = QPointF(valor,y) if tipo == "linea" else QPointF(x,y-valor)
                    p.drawLine(QPointF(x,y), fin)

    def tikz(self):
        lineas = [r"\begin{tikzpicture}[x=0.7pt,y=-0.7pt,font=\scriptsize]"]
        for tipo,x,y,valor,color in self.elementos():
            tinta = {"#2563eb":"blue!75!black", "#0f766e":"teal", "#334155":"black", "#94a3b8":"gray"}[color]
            if tipo == "texto":
                lineas.append(rf"\node[text={tinta}] at ({x:.3f},{y:.3f}) {{{valor}}};")
            else:
                fin = (valor,y) if tipo == "linea" else (x,y-valor)
                ancho = 2 if tipo == "barra" else 0.6
                lineas.append(rf"\draw[{tinta},line width={ancho}pt] ({x:.3f},{y:.3f}) -- ({fin[0]:.3f},{fin[1]:.3f});")
        return "\n".join([*lineas, r"\end{tikzpicture}"])
