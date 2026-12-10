import re

from exportar_tikz import TEXTO_LATEX, coordenada, generar_tikz
from intercambio_tikz import proyecto


def escapar(texto):
    return texto.translate(TEXTO_LATEX).replace("→", r"$\to$").replace("←", r"$\gets$").replace(
        "≤", r"$\leq$").replace("χ", r"$\chi$").replace("·", r"$\cdot$")


def documento(cuerpo, clase="standalone"):
    cabecera = (r"\documentclass[border=6pt]{standalone}" if clase == "standalone" else
                r"\documentclass{" + clase + "}")
    return "\n".join([cabecera, r"\usepackage{tikz}", r"\usepackage{amsmath,amssymb}",
                      r"\begin{document}", cuerpo, r"\end{document}", ""])


def figura(tikz, titulo, clave):
    clave = re.sub(r"[^a-zA-Z0-9:._-]", "-", clave.strip()) or "fig:grafo"
    return "\n".join([r"\begin{figure}[htbp]", r"  \centering", tikz.rstrip(),
                      r"  \caption{" + escapar(titulo) + "}", r"  \label{" + clave + "}",
                      r"\end{figure}", ""])


def tabla(datos):
    lineas = [r"\begin{tabular}{@{}lp{6cm}@{}}", r"\hline",
              r"\textbf{Property} & \textbf{Value} \\", r"\hline"]
    for nombre in ("Order", "Size", "Maximum degree", "Minimum degree", "Degree sequence",
                   "Connected", "Bipartite", "Regular", "Planar", "Diameter", "Radius", "Chromatic number"):
        valor = datos.get(nombre, "---")
        if isinstance(valor, bool):
            valor = "Yes" if valor else "No"
        lineas.append(f"{nombre} & {escapar(str(valor))}" + r" \\")
    return "\n".join([*lineas, r"\hline", r"\end{tabular}", ""])


def beamer(reproductor):
    escena = reproductor.vista.scene()
    titulo = escapar(reproductor.windowTitle())
    frames = [r"\documentclass[aspectratio=169]{beamer}", r"\usepackage{tikz,adjustbox}",
              r"\setbeamertemplate{navigation symbols}{}", proyecto(escena), r"\begin{document}"]
    marco = escena.itemsBoundingRect().adjusted(-30, -30, 30, 30)
    caja = (r"  \path[use as bounding box] " + coordenada(marco.left(), marco.top()) +
            " rectangle " + coordenada(marco.right(), marco.bottom()) + ";")
    longitud = 0
    for i, paso in enumerate(reproductor.pasos):
        etapa = "Result" if i == len(reproductor.pasos)-1 else f"Step {i+1} of {len(reproductor.pasos)-1}"
        dibujo = generar_tikz(escena, reproductor.recorrido(i), editable=False)
        lineas = dibujo.splitlines()
        lineas.insert(2, caja)
        dibujo = "\n".join(lineas)
        longitud += len(dibujo.encode())
        if longitud > 24_000_000:
            raise ValueError("This animation exceeds 24 MB of TikZ. Try a smaller graph.")
        detalle = paso.texto.replace("\n", " · ")
        if len(detalle) > 160:
            detalle = detalle[:157] + "..."
        frames.extend([r"\begin{frame}[t]{" + titulo + " --- " + etapa + "}", r"\centering",
                       r"\begin{adjustbox}{width=0.95\linewidth,totalheight=0.65\textheight,keepaspectratio}",
                       dibujo.rstrip(), r"\end{adjustbox}\par\medskip",
                       r"\small " + escapar(detalle), r"\end{frame}"])
    return "\n".join([*frames, r"\end{document}", ""])
