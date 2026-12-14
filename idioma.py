"""UI strings only. Graph labels, filenames and algorithm identifiers stay unchanged."""
from shiboken6 import isValid
from PySide6.QtCore import QEvent, QObject, QSettings, QSignalBlocker
from PySide6.QtGui import QAction, QColor, QPalette
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QComboBox, QDialog, QDockWidget, QInputDialog,
    QLabel, QMenu, QFileDialog, QToolBar,
)


ES = dict(linea.split("|", 1) for linea in """Diagrams|Diagramas
New from template|Nuevo desde plantilla
Commutative square|Cuadrado conmutativo
Commutative triangle|Triángulo conmutativo
Short exact sequence|Sucesión exacta corta
Formula|Fórmula
Math arrow|Flecha matemática
Add diagram row|Añadir fila al diagrama
Add diagram column|Añadir columna al diagrama
Insert formula|Insertar fórmula
Edit formula|Editar fórmula
Formula editor|Editor de fórmulas
Switch label side|Cambiar etiqueta de lado
Subscript|Subíndice
Superscript|Superíndice
Fraction|Fracción
Numerator|Numerador
Denominator|Denominador
→  Simple|→  Simple
⇒  Double|⇒  Doble
↪  Inclusion|↪  Inclusión
↠  Surjection|↠  Sobreyectiva
Click the canvas to insert a formula.|Haz clic en el lienzo para insertar una fórmula.
Drag from the source object to the target object.|Arrastra desde el objeto de origen hasta el objeto de destino.
Preview unavailable for this expression.|Vista previa no disponible para esta expresión.
Graph theory laboratory|Laboratorio de teoría de grafos
Analyze|Analizar
Computing…|Calculando…
Analysis cancelled.|Análisis cancelado.
Time limit reached. No conclusion was drawn.|Se agotó el tiempo. No se obtuvo una conclusión.
Analysis failed. Try a smaller graph.|El análisis falló. Prueba con un grafo más pequeño.
Search depth exceeded. Try a smaller graph.|Se superó la profundidad de búsqueda. Prueba con un grafo más pequeño.
Unweighted analysis · numbers identify the original vertices.|Análisis sin pesos · los números identifican los vértices originales.
Add vertices before running an analysis.|Agrega vértices antes de iniciar el análisis.
Select the simple undirected option to ignore directions.|Activa la opción de grafos simples no dirigidos para ignorar las direcciones.
Mixed graph. Select the simple undirected option.|Grafo mixto. Activa la opción de grafos simples no dirigidos.
Loops or parallel edges detected. Select the simple undirected option.|Hay lazos o aristas paralelas. Activa la opción de grafos simples no dirigidos.
Isomorphism|Isomorfismo
Isomorphic|Isomorfos
Not isomorphic|No son isomorfos
Optimal coloring|Coloración óptima
Maximum independent set|Conjunto independiente máximo
Maximum clique|Clique máxima
Minimum dominating set|Conjunto dominante mínimo
Maximum and perfect matching|Emparejamiento máximo y perfecto
Hamiltonian path and cycle|Camino y ciclo hamiltonianos
Bridges and articulation points|Puentes y vértices de corte
Chromatic polynomial|Polinomio cromático
Adjacency and Laplacian spectra|Espectros de adyacencia y laplaciano
Planarity and embedding|Planaridad y dibujo sin cruces
None|Ninguno
Clique number|Número de clique
Independence number|Número de independencia
Domination number|Número de dominación
Matching size|Tamaño del emparejamiento
Perfect matching|Emparejamiento perfecto
Hamiltonian path|Camino hamiltoniano
Hamiltonian cycle|Ciclo hamiltoniano
Bridges|Puentes
Articulation points|Vértices de corte
Planar · crossing-free drawing|Planar · dibujo sin cruces
Nonplanar · Kuratowski subgraph in red|No planar · subgrafo de Kuratowski en rojo
Eigenvalues (multiplicity)|Valores propios (multiplicidad)
Planar drawing|Dibujo planar
Open planar drawing|Abrir dibujo planar
LaTeX report…|Informe LaTeX…
Laboratory report|Informe del laboratorio
An outer pentagon and an inner five-pointed star joined by five spokes.|Un pentágono exterior y una estrella interior de cinco puntas unidos por cinco aristas.
The incidence graph of the Fano plane. Each vertex has degree three.|Grafo de incidencia del plano de Fano. Cada vértice tiene grado tres.
A triangle-free graph that needs four colors.|Un grafo sin triángulos que necesita cuatro colores.
Binary strings of length n are adjacent when they differ in exactly one bit.|Dos cadenas binarias de longitud n son adyacentes si difieren en un solo bit.
A cycle of n − 1 vertices joined to a central vertex.|Un ciclo de n − 1 vértices unidos a un vértice central.
One central vertex joined to n leaves.|Un vértice central unido a n hojas.
Vertices are k-element subsets of an n-element set. Disjoint subsets are adjacent.|Los vértices son subconjuntos de k elementos de un conjunto de tamaño n. Los subconjuntos disjuntos son adyacentes.
A perfect binary tree. Height counts edges from the root to a leaf.|Árbol binario perfecto. La altura cuenta las aristas desde la raíz hasta una hoja.
The vertices and edges of a regular polyhedron, drawn in the plane without crossings.|Vértices y aristas de un poliedro regular dibujados en el plano sin cruces.
Set source distance to 0|Fijar en 0 la distancia del origen
Settle nearest vertex · relax outgoing edges|Fijar el vértice más cercano y relajar las aristas salientes
Trace predecessors to target|Reconstruir el camino hasta el destino
Enqueue source|Encolar el origen
Dequeue · enqueue unseen neighbors|Desencolar y encolar vecinos sin visitar
Return discovery order|Devolver el orden de descubrimiento
Visit source|Visitar el origen
Visit unseen neighbor or backtrack|Visitar un vecino nuevo o retroceder
Start a tree in each component|Iniciar un árbol en cada componente
Add lightest edge leaving the tree|Agregar la arista saliente de menor peso
Return minimum spanning forest|Devolver el bosque de expansión mínima
Sort edges by weight|Ordenar aristas por peso
Join distinct components by lightest edge|Unir componentes por la arista de menor peso
Relax all edges until stable|Relajar aristas hasta que no haya cambios
Check cycles · trace predecessors|Comprobar ciclos y reconstruir el camino
Initialize direct distances|Inicializar distancias directas
Reconstruct selected shortest path|Reconstruir el camino mínimo seleccionado
Order by decreasing degree|Ordenar por grado decreciente
Choose first unused neighbor color|Elegir el primer color libre entre los vecinos
Count colors used|Contar los colores utilizados
Check degrees and connectivity|Comprobar grados y conexidad
Follow the next edge of the Euler trail|Seguir la siguiente arista del camino euleriano
Return trail or circuit|Devolver el camino o circuito
Initialize zero flow|Iniciar con flujo cero
Find residual path · augment flow|Buscar camino residual y aumentar el flujo
Return maximum flow|Devolver el flujo máximo
Edge weights are used as capacities.|Los pesos se usan como capacidades.
LaTeX · Algorithm result|LaTeX · Resultado del algoritmo
Keep the TrazoGrafo comments to reopen the editable graph. Preview trusted graphs only.|Conserva los comentarios de TrazoGrafo para volver a editar el grafo. Compila solo grafos de confianza.
Unweighted, undirected properties.|Propiedades sin pesos ni direcciones.
Calculating graph properties…|Calculando propiedades del grafo…
Could not compute graph properties.|No se pudieron calcular las propiedades del grafo.
LaTeX code copied to the clipboard.|Código LaTeX copiado al portapapeles.
Import restores the embedded project. Manual edits to TikZ commands are ignored.|La importación recupera el proyecto incluido. Se ignoran las modificaciones manuales del código TikZ.
Import Edge List|Importar lista de aristas
Skip the header row|Omitir la fila de encabezado
Directed edges from source to target|Dirigir las aristas del origen al destino
Weight (optional)|Peso (opcional)
Import|Importar
Select the target node, or select the same node again to create a loop.|Selecciona el destino o el mismo nodo para crear un lazo.
Click to place the end point.|Haz clic para colocar el extremo final.
Click the start of the arc to set its radius.|Haz clic en el inicio del arco para definir el radio.
Click the end of the arc. Use Pie sector in Shape Properties to close it.|Haz clic en el extremo del arco. Usa Sector circular para cerrarlo.
Crossing reduction supports up to 500 edges.|La reducción de cruces admite hasta 500 aristas.
Force layout supports up to 500 vertices.|La distribución por fuerzas admite hasta 500 vértices.
Graph tools|Herramientas de grafos
Graph|Grafo
Step|Paso
of|de
Add node|Agregar nodo
Add edge|Agregar arista
Delete items|Eliminar elementos
Apply graph layout|Distribuir grafo
Generate graph|Generar grafo
Drag items|Mover elementos
Save changes to|Guardar cambios en
&Cancel|&Cancelar
&Close|&Cerrar
&Save|&Guardar
&Open|&Abrir
Join|Suma de grafos
Hypercube|Hipercubo
Wheel|Rueda
Star|Estrella
Binary tree|Árbol binario
Tetrahedron|Tetraedro
Cube|Cubo
Octahedron|Octaedro
Dodecahedron|Dodecaedro
Icosahedron|Icosaedro
Dimension (n)|Dimensión (n)
Leaves (n)|Hojas (n)
Set size (n)|Tamaño del conjunto (n)
Subset size (k)|Tamaño del subconjunto (k)
Height (h)|Altura (h)
vertices|vértices
edges|aristas
arcs|arcos
Connect distinct vertices exactly where G has no edge.|Conecta los pares de vértices distintos que no son adyacentes en G.
Keep separate copies of G and H with no edges between them.|Mantiene dos copias separadas de G y H sin aristas entre ellas.
Join every vertex of G to every vertex of H. Directed joins add arcs both ways.|Une cada vértice de G con cada vértice de H. En grafos dirigidos se agregan arcos en ambos sentidos.
One coordinate stays fixed and the other follows an edge.|Una coordenada permanece fija y la otra recorre una arista.
Both coordinates follow edges simultaneously.|Ambas coordenadas recorren aristas simultáneamente.
Combine the edges of the Cartesian and tensor products.|Combina las aristas de los productos cartesiano y tensorial.
Each edge becomes a vertex. Connect incident edges or consecutive directed arcs.|Cada arista pasa a ser un vértice. Se conectan aristas incidentes o arcos consecutivos.
Merge the chosen endpoints, removing loops and duplicate edges.|Fusiona los extremos elegidos y elimina los lazos y las aristas duplicadas.
Labels use vertex IDs. Weights, styles and drawing objects are omitted.|Se usan los números de los vértices. Se omiten pesos, estilos y objetos de dibujo.
Directions, loops and duplicate edges are removed on copies.|Las copias se crean sin direcciones, lazos ni aristas duplicadas.
&File|&Archivo
&Edit|&Editar
&Draw|&Dibujar
&Graph|&Grafo
&View|&Ver
Smart guides|Guías inteligentes
Transform|Transformar
Center X|Centro X
Center Y|Centro Y
Angle|Ángulo
Rotate by|Girar
Apply|Aplicar
Flip horizontally|Reflejar horizontalmente
Flip vertically|Reflejar verticalmente
Select objects and drag the blue handles to transform them.|Selecciona objetos y arrastra los controles azules para transformarlos.
Drag a corner to resize or the round handle to rotate. Hold Shift for proportions or 15° steps.|Arrastra una esquina para cambiar el tamaño o el círculo para girar. Mantén Mayús para conservar las proporciones o girar en pasos de 15°.
&Window|Ve&ntana
&Help|A&yuda
New|Nuevo
Open|Abrir
Save|Guardar
Save As|Guardar como
Save Graph|Guardar grafo
Open Graph|Abrir grafo
Close Graph|Cerrar grafo
Quit|Salir
About TrazoGrafo|Acerca de TrazoGrafo
Version|Versión
Author|Autor
Contact|Contacto
Development assistance|Asistencia en el desarrollo
Open-source license|Licencia de código abierto
Visual editor for graphs and directed graphs with TikZ export.|Editor visual de grafos dirigidos y no dirigidos con exportación a TikZ.
Import TrazoGrafo TikZ|Importar TikZ de TrazoGrafo
Import GraphML|Importar GraphML
Import Edge List (CSV or Excel)|Importar lista de aristas (CSV o Excel)
Export to TikZ|Exportar a TikZ
Copy TikZ|Copiar TikZ
LaTeX Export and Preview|Exportación y vista previa de LaTeX
Export to Other Formats|Exportar a otros formatos
Export Algorithm Result to TikZ|Exportar resultado del algoritmo a TikZ
Undo|Deshacer
Redo|Rehacer
Select|Seleccionar
Node|Nodo
Edge|Arista
Copy|Copiar
Paste|Pegar
Delete|Eliminar
Align and Distribute|Alinear y distribuir
Align in a Row|Alinear en fila
Align in a Column|Alinear en columna
Distribute Horizontally|Distribuir horizontalmente
Distribute Vertically|Distribuir verticalmente
Enlarge Nodes|Agrandar nodos
Shrink Nodes|Reducir nodos
Groups and Layers|Grupos y capas
Group|Agrupar
Ungroup|Desagrupar
Bring to Front|Traer al frente
Send to Back|Enviar al fondo
Lock Selection|Bloquear selección
Unlock Items|Desbloquear elementos
Styles|Estilos
Save Selection Style|Guardar estilo de la selección
Apply Style to Selection|Aplicar estilo a la selección
Delete Style|Eliminar estilo
Text|Texto
Line|Línea
Line or arrow|Línea o flecha
Arrow|Flecha
Freehand Shape|Forma a mano alzada
Circle|Círculo
Ellipse|Elipse
Rectangle|Rectángulo
Arc|Arco
Open Polygon|Polígono abierto
Closed Polygon|Polígono cerrado
Generate Graph|Generar grafo
Special Graph Library|Biblioteca de grafos especiales
Graph Operations|Operaciones con grafos
View and Copy LaTeX Matrices|Ver y copiar matrices LaTeX
Graph Layout|Distribución del grafo
Highlight Neighbors and Show Degrees|Resaltar vecinos y mostrar grados
Shortest Path (Dijkstra)|Camino mínimo (Dijkstra)
Animated Algorithms|Algoritmos animados
Breadth-first search (BFS)|Recorrido en anchura (BFS)
Depth-first search (DFS)|Recorrido en profundidad (DFS)
Greedy coloring|Coloración voraz
Euler trail or circuit|Camino o circuito euleriano
Maximum flow|Flujo máximo
Zoom In|Acercar
Zoom Out|Alejar
Fit Drawing|Ajustar dibujo
Actual Size|Tamaño real
Clear Highlights|Quitar resaltado
Cascade|Cascada
Tile|Mosaico
Language|Idioma
Dark theme|Tema oscuro
Graph Properties|Propiedades del grafo
Properties|Propiedades
Node Properties|Propiedades del nodo
Edge Properties|Propiedades de la arista
Text Properties|Propiedades del texto
Stroke Properties|Propiedades del trazo
Shape Properties|Propiedades de la figura
Select an item in the drawing.|Selecciona un elemento del dibujo.
Structure|Estructura
Order|Orden
Size|Tamaño
Maximum degree|Grado máximo
Minimum degree|Grado mínimo
Degree sequence|Secuencia de grados
Classification|Clasificación
Connected|Conexo
Bipartite|Bipartito
Regular|Regular
Planar|Planar
Distances and coloring|Distancias y coloración
Diameter|Diámetro
Radius|Radio
Chromatic number|Número cromático
Yes|Sí
No coloring|Sin coloración
Calculate remaining properties|Calcular las demás propiedades
Open or create a graph.|Abre o crea un grafo.
Add a vertex to begin.|Agrega un vértice para empezar.
Directions and weights are ignored. Two-headed edges count twice. Distances require a connected graph.|Se ignoran direcciones y pesos. Las aristas con dos flechas cuentan dos veces. Las distancias requieren un grafo conexo.
Shape|Forma
Square|Cuadrado
Diamond|Rombo
Fill|Relleno
Border|Borde
Border width|Grosor del borde
Label|Etiqueta
Format|Formato
Plain text|Texto normal
Path|Camino
Straight|Recta
Curved|Curva
Arrows|Flechas
No arrow|Sin flecha
Source → target|Origen → destino
Target → source|Destino → origen
Both ends|Ambos extremos
Arrowhead|Punta de flecha
Arrowhead size|Tamaño de la punta
Filled triangle|Triángulo relleno
Open tip|Punta abierta
Add midpoint arrow|Flecha en el punto medio
Weight|Peso
Show weight|Mostrar peso
Follow edge angle|Seguir el ángulo de la arista
Reset placement|Restablecer posición
Place text|Colocar texto
Position|Posición
Offset|Desplazamiento
Loop|Lazo
Style|Estilo
Width|Ancho
Height|Alto
Solid|Continua
Dotted|Punteada
Dashed|Discontinua
Size (pt)|Tamaño (pt)
Arrowhead at end|Flecha al final
Horizontal radius|Radio horizontal
Vertical radius|Radio vertical
Pie sector|Sector circular
Start angle|Ángulo inicial
Sweep angle|Ángulo de barrido
Insert vertex|Insertar vértice
Remove vertex|Eliminar vértice
Vertex|Vértice
Close outline|Cerrar contorno
Fill shape|Rellenar figura
Fill color|Color de relleno
Matrix editor|Editor de matrices
Adjacency matrix editor|Editor de matriz de adyacencia
Vertices|Vértices
Directed|Dirigido
Clear matrix|Limpiar matriz
Create graph|Crear grafo
Rows are sources. Empty cells count as zero.|Las filas indican el origen. Las celdas vacías valen cero.
Entries mirror automatically. Use 2 per loop. Empty cells count as zero.|La matriz se refleja automáticamente. Usa 2 por lazo. Las celdas vacías valen cero.
Use nonnegative integers.|Usa números enteros no negativos.
An undirected matrix must be symmetric.|La matriz de un grafo no dirigido debe ser simétrica.
Each undirected loop contributes 2 on the diagonal.|Cada lazo no dirigido aporta 2 en la diagonal.
The result exceeds 5,000 edges.|El resultado supera las 5000 aristas.
Renumber vertices|Renumerar vértices
First number|Número inicial
Replace custom labels|Reemplazar etiquetas personalizadas
Force-directed layout|Distribución por fuerzas
Reduce crossings|Reducir cruces
Straight-line crossings|Cruces de segmentos rectos
Layout|Distribución
Two columns|Dos columnas
Levels from a root|Niveles desde una raíz
Layout by Levels|Distribución por niveles
Root|Raíz
Recover graph|Recuperar grafo
Recovered|Recuperado
Open the recovery copy?|¿Abrir la copia de recuperación?
Autosave failed|Falló el guardado automático
Cannot lock recovery file.|No se pudo bloquear la copia de recuperación.
Discard|Descartar
Cancel|Cancelar
Close|Cerrar
Unsaved Changes|Cambios sin guardar
Previous|Anterior
Next|Siguiente
Play|Reproducir
Pause|Pausa
Replay|Repetir
Result|Resultado
Source|Origen
Target|Destino
Start|Inicio
Export animation to Beamer|Exportar animación a Beamer
Export final result to TikZ|Exportar resultado final a TikZ
LaTeX export|Exportar a LaTeX
Compile preview|Compilar vista previa
Compiled LaTeX preview|Vista previa compilada
Copy code|Copiar código
Save as .tex|Guardar como .tex
Save PDF|Guardar PDF
Caption|Pie de figura
TikZ fragment|Fragmento TikZ
Standalone document|Documento independiente
Figure with caption|Figura con pie
Graph properties table|Tabla de propiedades del grafo
Beamer animation|Animación Beamer
Import graph|Importar grafo
Open .tex|Abrir .tex
Family|Familia
Vertices (n)|Vértices (n)
Second set (m)|Segundo conjunto (m)
Connection probability (0 to 1)|Probabilidad de conexión (0 a 1)
Cycle|Ciclo
Complete|Completo
Complete Bipartite|Bipartito completo
Random|Aleatorio
Operation|Operación
Graph G|Grafo G
Graph H|Grafo H
Use simple undirected graphs|Usar grafos simples no dirigidos
Create result|Crear resultado
Complement|Complemento
Disjoint union|Unión disjunta
Cartesian product|Producto cartesiano
Tensor product|Producto tensorial
Strong product|Producto fuerte
Line graph|Grafo línea
Edge contraction|Contracción de arista
Adjacency|Adyacencia
Incidence|Incidencia
LaTeX Matrices|Matrices LaTeX
Copy LaTeX|Copiar LaTeX
Drag over an empty area to select items. Double-click to create a node. Hold Alt to drag freely.|Arrastra sobre un área vacía para seleccionar. Haz doble clic para crear un nodo. Mantén Alt para mover libremente.
Click on an empty area to create a node.|Haz clic en un área vacía para crear un nodo.
Click two nodes to connect them, or click one node twice to create a loop.|Haz clic en dos nodos para conectarlos o dos veces en el mismo para crear un lazo.
Click where you want to place the text.|Haz clic donde quieras colocar el texto.
Click to start a line. Select it afterward to add an arrowhead in Properties.|Haz clic para iniciar la línea. Luego selecciónala y activa «Flecha al final» en las propiedades.
Drag to draw. Finish near the start to close the shape.|Arrastra para dibujar. Termina cerca del inicio para cerrar la figura.
Drag to draw a circle.|Arrastra para dibujar un círculo.
Drag between opposite corners of the ellipse's bounding box.|Arrastra entre esquinas opuestas del marco de la elipse.
Drag between opposite corners to draw a rectangle.|Arrastra entre esquinas opuestas para dibujar un rectángulo.
Click to place the center of the arc.|Haz clic para colocar el centro del arco.
Click to place each vertex. Press Enter or double-click to finish.|Haz clic para colocar cada vértice. Pulsa Intro o haz doble clic para terminar.
Click New to create a graph.|Pulsa Nuevo para crear un grafo.""".splitlines())

IDIOMA = "en"


def tr(texto):
    if IDIOMA != "es":
        return texto
    if texto in ES:
        return ES[texto]
    if texto.endswith("…"):
        return ES.get(texto[:-1], texto[:-1]) + "…"
    if texto.startswith("<b>") and texto.endswith("</b>"):
        return "<b>" + tr(texto[3:-4]) + "</b>"
    return ES.get(texto, texto)


def traducir(objeto, leer, escribir):
    actual = leer()
    original = objeto.property("textoOriginal")
    if original is None or actual != objeto.property("textoTraducido"):
        original = actual
    nuevo = tr(original)
    if nuevo != actual:
        objeto.setProperty("textoOriginal", original)
        objeto.setProperty("textoTraducido", nuevo)
        escribir(nuevo)


class Preferencias(QObject):
    def __init__(self, editor, menu):
        super().__init__(editor)
        self.editor = editor
        self.ajustes = QSettings("TrazoGrafo", "TrazoGrafo")
        self.paleta = QApplication.palette()
        self.guias = menu.addAction("Smart guides")
        self.guias.setCheckable(True)
        self.guias.setChecked(self.ajustes.value("guias", True, type=bool))
        self.guias.toggled.connect(lambda activo: self.ajustes.setValue("guias", activo))
        self.tema = menu.addAction("Dark theme")
        self.tema.setCheckable(True)
        self.tema.setChecked(self.ajustes.value("oscuro", False, type=bool))
        self.tema.toggled.connect(self.aplicar_tema)
        idiomas = menu.addMenu("Language")
        self.idiomas = {}
        for clave, nombre in (("en", "English"), ("es", "Español")):
            accion = idiomas.addAction(nombre)
            accion.setCheckable(True)
            accion.triggered.connect(lambda _, idioma=clave: self.cambiar(idioma))
            self.idiomas[clave] = accion

        self.cambiar(self.ajustes.value("idioma", "en"), False)
        self.aplicar_tema(self.tema.isChecked(), False)

    def aplicar_tema(self, oscuro, guardar=True):
        if guardar:
            self.ajustes.setValue("oscuro", oscuro)
        paleta = QPalette(self.paleta)
        if oscuro:
            for nombre, color in {"Window":"#202631", "WindowText":"#edf2f7", "Base":"#151a23",
                                  "AlternateBase":"#283241", "Text":"#edf2f7", "Button":"#303948",
                                  "ButtonText":"#edf2f7", "Highlight":"#3464b4", "HighlightedText":"#ffffff",
                                  "ToolTipBase":"#202631", "ToolTipText":"#edf2f7", "PlaceholderText":"#98a5bb",
                                  "Light":"#475569", "Mid":"#374151", "Dark":"#111827"}.items():
                paleta.setColor(getattr(QPalette.ColorRole, nombre), QColor(color))
            for rol in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
                paleta.setColor(QPalette.ColorGroup.Disabled, rol, QColor("#8490a1"))
        QApplication.setPalette(paleta)
        self.editor.actualizar_iconos(paleta.windowText().color())

    def cambiar(self, idioma, guardar=True):
        global IDIOMA
        IDIOMA = idioma
        app = QApplication.instance()
        app.removeEventFilter(self)
        if idioma == "es":
            app.installEventFilter(self)
        if guardar:
            self.ajustes.setValue("idioma", idioma)
        for clave, accion in self.idiomas.items():
            accion.setChecked(clave == idioma)
        self.traducir_ventana(self.editor.ventana)
        if self.editor.escena is not None:
            self.editor.panel_grafo.clave = None
            self.editor.panel_grafo.actualizar()
            self.editor.actualizar_seleccion()
            self.editor.estado.showMessage(tr(self.editor.escena.instruccion_actual()))

    def traducir_ventana(self, ventana):
        for obj in [ventana, *ventana.findChildren(QObject)]:
            if isinstance(obj, QMenu):
                traducir(obj, obj.title, obj.setTitle)
            elif isinstance(obj, QAction) and not obj.menu() and obj not in self.editor.acciones_ventanas:
                traducir(obj, obj.text, obj.setText)
            elif isinstance(obj, (QDialog, QDockWidget, QToolBar)):
                traducir(obj, obj.windowTitle, obj.setWindowTitle)
            elif isinstance(obj, (QLabel, QAbstractButton)):
                traducir(obj, obj.text, obj.setText)
            elif isinstance(obj, QComboBox) and not isinstance(ventana, QInputDialog) and obj.count() < 100:
                with QSignalBlocker(obj):
                    for i in range(obj.count()):
                        anterior = obj.itemText(i)
                        clave = obj.itemData(i, 300) or anterior
                        if tr(clave) != anterior:
                            obj.setItemData(i, clave, 300)
                            obj.setItemText(i, tr(clave))

    def eventFilter(self, objeto, evento):
        if IDIOMA == "es" and evento.type() == QEvent.Type.Show and isinstance(objeto, (QDialog, QDockWidget)):
            if isinstance(objeto, QFileDialog) or not isValid(self.editor.ventana):
                return False
            padre = objeto.parentWidget()
            while padre is not None:
                if padre is self.editor.ventana:
                    self.traducir_ventana(objeto)
                    break
                padre = padre.parentWidget()
        return False
