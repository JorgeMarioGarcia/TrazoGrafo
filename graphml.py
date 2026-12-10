from collections import Counter
from math import isfinite
from xml.etree import ElementTree as XML

from defusedxml import ElementTree as XMLSegura
from PySide6.QtCore import QPointF

from archivos_grafo import guardar_bytes
from nodos import Nodo
from red import Red, arcos_de, posiciones_circulo


NS = "http://graphml.graphdrawing.org/xmlns"
XML.register_namespace("", NS)
CAMPOS_NODO = {"label": "string", "x": "double", "y": "double", "trazo_formato": "string"}
CAMPOS_ARISTA = {
    "label": "string", "weight": "double", "trazo_formato": "string",
    "trazo_mostrar_peso": "boolean", "trazo_tipo": "string", "trazo_par": "string",
}


def elemento(padre, etiqueta, **atributos):
    return XML.SubElement(padre, f"{{{NS}}}{etiqueta}", atributos)


def guardar_graphml(escena, ruta):
    red = Red(escena)
    raiz = XML.Element(f"{{{NS}}}graphml")
    for tipo, campos in (("node", CAMPOS_NODO), ("edge", CAMPOS_ARISTA)):
        for nombre, clase in campos.items():
            elemento(raiz, "key", **{
                "id": f"{tipo}_{nombre}", "for": tipo, "attr.name": nombre, "attr.type": clase,
            })

    dirigido = any(arista.sentido != "ninguno" for arista in red.aristas)
    grafo = elemento(raiz, "graph", id="G", edgedefault="directed" if dirigido else "undirected")
    for n, nodo in red.nodos.items():
        datos = {"label": nodo.etiqueta.text(), "x": nodo.x(), "y": nodo.y(),
                 "trazo_formato": nodo.etiqueta.formato}
        xml_nodo = elemento(grafo, "node", id=f"n{n}")
        escribir_datos(xml_nodo, "node", datos)

    for indice, arista in enumerate(red.aristas, 1):
        datos = {
            "label": arista.etiqueta.text(), "weight": arista.peso,
            "trazo_formato": arista.etiqueta.formato,
            "trazo_mostrar_peso": "true" if arista.mostrar_peso else "false",
        }
        arcos = arcos_de(arista)
        if arista.sentido == "ninguno" and dirigido:
            a, b, _ = arcos[0]
            if a != b:
                arcos += ((b, a, True),)
            datos.update(trazo_tipo="sin_direccion", trazo_par=str(indice))
        elif arista.sentido == "ambos":
            datos.update(trazo_tipo="ambos", trazo_par=str(indice))
        for j, (a, b, _) in enumerate(arcos):
            xml_arista = elemento(grafo, "edge", id=f"e{indice}_{j}", source=f"n{a}", target=f"n{b}")
            escribir_datos(xml_arista, "edge", datos)

    XML.indent(raiz, space="  ")
    guardar_bytes(ruta, XML.tostring(raiz, encoding="utf-8", xml_declaration=True) + b"\n")


def escribir_datos(xml_item, tipo, datos):
    for nombre, valor in datos.items():
        elemento(xml_item, "data", key=f"{tipo}_{nombre}").text = str(valor)


def local(etiqueta):
    return etiqueta.rsplit("}", 1)[-1]


def hijos(item, nombre):
    return [hijo for hijo in item if local(hijo.tag) == nombre]


def datos_de(item, claves):
    tipo = local(item.tag)
    datos = {nombre: valor for ambito, nombre, valor in claves.values()
             if ambito in (tipo, "all") and valor is not None}
    for child in hijos(item, "data"):
        clave = claves.get(child.get("key"))
        if clave is not None and clave[0] in (tipo, "all"):
            datos[clave[1]] = child.text or ""
        for posible in child.iter():
            if local(posible.tag) in ("NodeLabel", "EdgeLabel") and posible.text:
                datos.setdefault("label", posible.text)
    return datos


def numero_real(valor, nombre):
    try:
        real = float(valor)
        if isfinite(real) and abs(real) <= 1e100:
            return real
    except (ValueError, TypeError):
        pass
    raise ValueError(f"GraphML contains an invalid value for {nombre}.")


def formato(datos):
    return "latex" if datos.get("trazo_formato") == "latex" else "texto"


def importar_graphml(escena, ruta):
    with open(ruta, "rb") as archivo:
        if len(archivo.read(16_000_001)) > 16_000_000:
            raise ValueError("The GraphML file exceeds 16 MB.")
        archivo.seek(0)
        raiz = XMLSegura.parse(archivo, forbid_dtd=True).getroot()
    grafos = hijos(raiz, "graph")
    if (
        local(raiz.tag) != "graphml" or len(grafos) != 1
        or any(local(item.tag) in ("hyperedge", "port") for item in raiz.iter())
        or sum(local(item.tag) == "graph" for item in raiz.iter()) != 1
    ):
        raise ValueError("Use a GraphML file with one graph and no subgraphs, ports, or hyperedges.")
    grafo = grafos[0]
    claves = {}
    for clave in hijos(raiz, "key"):
        id_clave = clave.get("id")
        if id_clave is None or id_clave in claves:
            raise ValueError("GraphML contains duplicate or empty keys.")
        defecto = next(iter(hijos(clave, "default")), None)
        valor = None if defecto is None else defecto.text
        claves[id_clave] = (clave.get("for", "all"), clave.get("attr.name", id_clave), valor)

    xml_nodos, xml_aristas = hijos(grafo, "node"), hijos(grafo, "edge")
    if len(xml_nodos) > 5000 or len(xml_aristas) > 20000:
        raise ValueError("The file exceeds 5,000 nodes or 20,000 edges.")
    posiciones = posiciones_circulo(len(xml_nodos))
    nodos = {}
    for item, pos in zip(xml_nodos, posiciones, strict=True):
        identificador = item.get("id")
        if not identificador or identificador in nodos:
            raise ValueError("GraphML contains duplicate or empty node IDs.")
        datos = datos_de(item, claves)
        if "x" in datos and "y" in datos:
            x, y = (numero_real(datos[eje], eje) for eje in ("x", "y"))
            if max(abs(x), abs(y)) > 1e6:
                raise ValueError("GraphML coordinates exceed the canvas limits.")
            pos = QPointF(x, y)
        nodo = Nodo(len(nodos) + 1)
        nodo.setPos(pos)
        nodo.cambiar_etiqueta(datos.get("label", identificador), formato(datos))
        escena.addItem(nodo)
        nodos[identificador] = nodo

    defecto = grafo.get("edgedefault")
    if defecto not in ("directed", "undirected"):
        raise ValueError("GraphML must specify the default edge direction.")
    registros = []
    pares = Counter()
    for item in xml_aristas:
        a, b = item.get("source"), item.get("target")
        if a not in nodos or b not in nodos:
            raise ValueError("A GraphML edge references an unknown node.")
        orientado = item.get("directed", "true" if defecto == "directed" else "false")
        if orientado not in ("true", "false", "1", "0"):
            raise ValueError("Invalid GraphML edge direction.")
        datos = datos_de(item, claves)
        tipo = datos.get("trazo_tipo")
        par = datos.get("trazo_par")
        peso = numero_real(datos.get("weight", 1), "the edge weight")
        firma = None
        if par and tipo in ("sin_direccion", "ambos") and orientado in ("true", "1"):
            firma = (par, tipo, peso, datos.get("label", ""), formato(datos), datos.get("trazo_mostrar_peso"))
            pares[(firma, a, b)] += 1
        registros.append((a, b, orientado, datos, peso, firma))

    for a, b, orientado, datos, peso, firma in registros:
        sentido = "destino" if orientado in ("true", "1") else "ninguno"
        if firma is not None:
            if not pares[(firma, a, b)]:
                continue
            pares[(firma, a, b)] -= 1
            if a == b or pares[(firma, b, a)]:
                if a != b:
                    pares[(firma, b, a)] -= 1
                sentido = "ninguno" if firma[1] == "sin_direccion" else "ambos"
        origen, destino = sorted((nodos[a], nodos[b]), key=lambda nodo: nodo.numero)
        arista = escena.insertar_arista(origen, destino, invertida=nodos[a] is destino and origen is not destino)
        arista.cambiar_sentido(sentido)
        arista.cambiar_etiqueta(datos.get("label", ""), formato(datos))
        visible = datos.get("trazo_mostrar_peso", "true" if "weight" in datos else "false")
        arista.cambiar_peso(peso, visible in ("true", "1"))

    escena.siguiente_numero = len(nodos) + 1
    for paralelas in escena.aristas_por_par.values():
        paralelas[0].distribuir_rectas()
