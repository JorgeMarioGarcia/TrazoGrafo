"""Presentation of verified lab results, independent of the search process."""
from collections import Counter

from analisis import (
    ISO, COLOR, CLIQUE, INDEPENDIENTE, DOMINACION, PAREJAS, HAMILTON, CORTES,
    PLANO, ESPECTRO, POLINOMIO,
)
from idioma import tr


def expresion(coeficientes, latex=False):
    partes = []
    for i in reversed(range(len(coeficientes))):
        c = coeficientes[i]
        if not c:
            continue
        signo = (" - " if partes else "-") if c < 0 else (" + " if partes else "")
        valor = str(abs(c)) if abs(c) != 1 or i == 0 else ""
        potencia = "" if i < 2 else ("^{" + str(i) + "}" if latex else f"^{i}")
        partes.append(signo + valor + ("k" if i else "") + potencia)
    return "P(G,k) = " + ("".join(partes) or "0")


def evaluar(coeficientes, k):
    total = 0
    for c in reversed(coeficientes):
        total = total*k + c
    return total


def espectro(valores):
    return Counter(round(float(x), 8) or 0.0 for x in valores)


def lista(grupo, separador=", "):
    return separador.join(f"v{n}" for n in grupo) or tr("None")


def pares(datos):
    return ", ".join(f"v{a}–v{b}" for a,b in datos) or tr("None")


def detalle(tipo, r):
    if tipo == ISO:
        if not r["coincide"]:
            return tr("Not isomorphic")
        return tr("Isomorphic") + "\n" + ", ".join(f"v{a} → v{b}" for a,b in r["pares"])
    if tipo == COLOR:
        return "\n".join([f"{tr('Chromatic number')} = {r['numero']}", *[
            f"{tr('Color')} {i+1} · " + lista(v for v,c in r["clases"] if c == i)
            for i in range(r["numero"])]])
    if tipo in (CLIQUE, INDEPENDIENTE, DOMINACION):
        nombre = {CLIQUE:"Clique number", INDEPENDIENTE:"Independence number", DOMINACION:"Domination number"}[tipo]
        return f"{tr(nombre)} = {len(r['grupo'])}\n" + lista(r["grupo"])
    if tipo == PAREJAS:
        return (f"{tr('Matching size')} = {len(r['pares'])} · {tr('Perfect matching')}: "
                + tr("Yes" if r["perfecto"] else "No") + "\n" + pares(r["pares"]))
    if tipo == HAMILTON:
        return (tr("Hamiltonian path") + ": " + lista(r["camino"], " → ") + "\n" +
                tr("Hamiltonian cycle") + ": " + lista(r["ciclo"], " → "))
    if tipo == CORTES:
        return (tr("Bridges") + ": " + pares(r["puentes"]) + "\n" +
                tr("Articulation points") + ": " + lista(r["cortes"]))
    if tipo == PLANO:
        return tr("Planar · crossing-free drawing") if r["plano"] else tr("Nonplanar · Kuratowski subgraph in red")
    if tipo == POLINOMIO:
        coefs = r["coeficientes"]
        return expresion(coefs) + "\n" + "   ·   ".join(f"P(G,{k}) = {evaluar(coefs,k)}" for k in range(1,5))
    if tipo == ESPECTRO:
        def linea(valores):
            return ", ".join(f"{x:.8g} (×{m})" for x,m in espectro(valores).items())
        return (tr("Eigenvalues (multiplicity)") + "\nA: " + linea(r["adyacencia"]) +
                "\nL: " + linea(r["laplaciana"]))


def marcas(tipo, r, g, segundo=False):
    """Return badge text, marked edges and color classes indexed by source ID."""
    rotulos, aristas, colores = {}, [], {}
    if tipo == ISO:
        for i, par in enumerate(r["pares"]):
            v = par[int(segundo)]
            rotulos[v], colores[v] = i+1, i
    elif tipo == COLOR:
        colores = dict(r["clases"])
        rotulos = {v: c+1 for v,c in colores.items()}
    elif tipo in (CLIQUE, INDEPENDIENTE, DOMINACION):
        rotulos = {v: "+"  for v in r["grupo"]}
        if tipo == CLIQUE:
            aristas = list(g.subgraph(r["grupo"]).edges)
    elif tipo == PAREJAS:
        aristas = r["pares"]
        rotulos = {v: i for i,e in enumerate(aristas, 1) for v in e}
    elif tipo == HAMILTON:
        ruta = r["ciclo"] or r["camino"]
        rotulos = {v:i for i,v in enumerate(r["camino"], 1)}
        aristas = list(zip(ruta, ruta[1:]))
    elif tipo == CORTES:
        rotulos = {v:"!" for v in r["cortes"]}
        aristas = r["puentes"]
    elif tipo == PLANO and not r["plano"]:
        aristas = r["obstruccion"]
    return rotulos, aristas, colores
