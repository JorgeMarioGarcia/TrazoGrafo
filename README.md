# TrazoGrafo

TrazoGrafo is a visual editor for undirected and directed graphs. It runs on Linux and is written in Python with PySide6.

- Create nodes and customize their shape, style, and labels.
- Snap node centers to the canvas grid when creating or dragging them. Align nodes, text and shapes in rows or columns and space them evenly.
- Draw straight or curved edges, parallel edges, and loops. Edit arrowheads, line styles, weights, and labels.
- Add text, lines, arrows, freehand shapes, circles, ellipses, rectangles, polygons, circular arcs, and pie sectors.
- Copy and paste nodes and drawing items with their properties.
- Undo and redo changes separately in each document.
- Work with several documents in one window and save projects as `.grafo` files.
- Export figures to `.tex` or copy the TikZ code to the clipboard.

Pdf text on \LaTeX  [prueba.pdf](https://github.com/user-attachments/files/36354943/prueba.pdf)


<img width="1938" height="1053" alt="trazografo" src="https://github.com/user-attachments/assets/950d8560-47d5-4126-aa3f-641247e0bde8" />

## Installation on Linux

Run these commands from the project folder with Python 3.10 or later. If you are upgrading from a previous version, run the dependency installation command again.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
~~~

## Interface and crash recovery

Use **View → Language** for English or Spanish and **View → Dark theme** for the dark interface. Both preferences persist. The drawing surface stays white so graph colors remain legible and exports stay unchanged.

Every 30 seconds, TrazoGrafo writes changed documents to separate recovery files under the application data directory. Normal saves and confirmed closes clear the corresponding recovery copy. After an unexpected exit, choose **Open** to recover a copy in a new unsaved document, **Cancel** to keep it for later or **Discard** to remove it. Active copies from other running instances are skipped.

## Editing and layout tools

- **Graph → Force-directed layout** distributes up to 500 vertices using their connections. Locked vertices keep their coordinates.
- **Graph → Reduce crossings** tries a planar embedding or improving position swaps for up to 500 edges. It reports crossings between straight segments joining vertex centers. Curves, loops and parallel copies are excluded from the count as separate paths. The heuristic can leave crossings in place.
- **Graph → Renumber vertices** assigns consecutive positive IDs in previous ID order. Choose a starting number. Custom labels stay intact unless you select **Replace custom labels**. Renumbering and layout changes each take one undo step.
- **Graph → Matrix editor** loads the active adjacency matrix for graphs of up to 250 vertices, or starts a blank matrix. Rows indicate sources, columns indicate targets and entries count edges. Empty cells are zero. Undirected entries mirror automatically and loops count twice on the diagonal. Directed loops count once. The result opens in a separate document with consecutive IDs and unit weights. Mixed graphs are represented as directed adjacency counts. The limit is 5,000 edges.

## Commutative diagrams

Choose **Diagrams → New from template** for a commutative square, triangle or short exact sequence. In **Select** mode, double-click an object or arrow to edit its formula with a live preview, symbol buttons, subscripts, superscripts and fractions. Existing graph labels also have a **Formula editor** button in the properties panel.

Use **Diagrams → Formula** to place a borderless object. With **Math arrow**, drag from the source to the target, including diagonally. In edge properties, choose a simple, double, inclusion or surjection arrow. Drag an arrow label or choose **Switch label side**. **Add diagram row** and **Add diagram column** extend the template, including after individual objects have been repositioned. Use the existing Save and TikZ export commands for editable projects and LaTeX figures.

## Drawing and editing

The editor exports a `.tex` fragment. Add `\usepackage{tikz}` to the preamble of your LaTeX document and use a distribution such as TeX Live to compile it to PDF. Choose **File → LaTeX Export and Preview…** to preview the active graph's code, copy it, or save it as a `.tex` file. Choose **Copy TikZ** in the toolbar or **File** menu to copy the code directly.

To duplicate items, select them on the canvas and use **Edit → Copy** and **Edit → Paste** (Ctrl+C and Ctrl+V). You can paste into the same document or another open document. Pasted nodes are independent and start with no incident edges or loops.

Choose **Draw → Freehand Shape** and drag on the canvas to draw a freehand outline. Release near the start to close the outline automatically. Select the shape and drag the orange handles to edit it. Use **Shape Properties** to close the outline, enable fill, and change the colors and stroke. Shapes appear behind nodes and edges by default and are included when you save or export the drawing.

Choose **Draw → Circle** or **Draw → Ellipse**, then drag. Adjust the radii in the properties panel or with the orange handles. To draw a polygon, choose **Open Polygon** or **Closed Polygon**, click each vertex, and press Enter or double-click to finish. Press Esc to cancel a drawing in progress.

For a rectangle, choose **Draw → Rectangle** and drag between opposite corners. Resize it with any of the orange corner handles or set **Width** and **Height** in the properties panel. You can also configure its outline and fill there.

Choose **Draw → Arc** and click the center, start, and end of a circular arc. Use **Pie sector** to connect the ends to the center, then **Fill shape** to color the sector. Drag the start handle to change the radius and start angle, or drag the end handle to change the sweep. You can also enter these values in **Shape Properties**. A negative sweep goes clockwise.

Select a curved edge or a loop to see its two Bézier controls. Drag either orange handle to reshape that end of the curve, or drag the edge itself to move both controls. For an edge label or a visible weight, drag its text or choose it under **Place text** in **Edge Properties** to set the position, signed offset, and orientation. **Reset placement** restores the automatic position.

For a directed edge, **Arrowhead** offers a filled triangle, an open tip, or a diamond. Use **Arrowhead size** to scale the tips and **Add midpoint arrow** to repeat the direction at the center of the path.

In a selected polygon, drag the vertices directly or select a vertex in the properties panel to edit its coordinates, insert a vertex, or remove one. Filling an open polygon with at least three vertices covers the area between its endpoints and keeps the outline open. The grid appears on the canvas and stays out of exported figures.

Use **Edit → Undo** (Ctrl+Z) and **Edit → Redo** (Ctrl+Shift+Z or Ctrl+Y). Each drag counts as one action, even when moving several items. Undoing node deletion restores its incident edges and loops. Each open document keeps up to 100 undoable actions.

In **Select** mode, drag from an empty part of the canvas to select items that fit entirely inside the selection box. Hold Shift to start the box over an item. Drag any selected item to move the selection, or press Delete to remove it.

**Transform (0.17)** — Select objects and press **Ctrl+T** or choose **Edit → Transform**. Drag a blue corner to resize around the opposite corner. Drag the round handle to rotate around the center. Hold **Shift** to preserve proportions or rotate in 15° steps. Press **Esc** during a drag to cancel it. Press **Ctrl+T** again for the usual property panels and vertex handles.

Enter center coordinates, width, height and angle in the side panel and click **Apply**. Positive angles rotate clockwise. A single line uses width for its length. A multiple selection uses a shared frame and a relative rotation. The flip buttons reflect across the center of the selection. Connected edges follow their nodes. Shape properties describe the original geometry, while Transform shows the resulting dimensions.

**Smart guides (0.16)** are enabled by default under **View**. Drag an object or a selection near another object's center or boundary to snap along either axis. Magenta lines show alignment. Blue labels show gaps between neighboring boundaries in canvas units (one base grid step is 20). Green labels mark equal gaps when you move between two objects or extend a row or column. Hold **Alt** while dragging to bypass both guides and grid snapping. The guides disappear on release and stay out of saved files and exports.

Use **Line or arrow** to draw a segment with two clicks. Select it and toggle **Arrowhead at end** in its properties to switch between a line and an arrow.

Select two or more nodes, formulas, text items, lines or shapes in any combination. **Edit → Align and Distribute** aligns their centers in a row or column halfway between the two extremes. With three or more items, distribution keeps the extremes fixed and spaces the centers evenly. Each group moves as one item. Undo reverses the entire operation in one step.

Set **Node Properties → Size** to a value between 8 and 400. To resize several nodes at once, select them and choose **Edit → Enlarge Nodes** or **Edit → Shrink Nodes**. You can also use the + and - keys on the canvas.

## LaTeX export and import

Choose **File → LaTeX Export and Preview**. Select a TikZ fragment, a complete standalone document, a figure with a caption and label, or a table of graph properties. Captions are plain text. Labels accept letters, digits, dots, underscores, hyphens and colons. Tables follow the graph properties panel conventions. Copy the source, save a .tex file or choose **Compile preview** and **Save PDF**.

Preview requires local pdfLaTeX with TikZ, amsmath, amssymb and standalone. Figures are previewed inside an article. The algorithm player also offers **Export animation to Beamer**. It creates one slide per step and a final result slide using Beamer and adjustbox. The export limits TikZ drawings to 24 MB and shortens step descriptions beyond 160 characters. Preview runs in a temporary folder with shell escape disabled and a 60-second timeout. Compile only graphs whose mathematical labels you trust.

**File → Import TrazoGrafo TikZ** accepts pasted code and .tex or .tikz files. New drawing exports include the editable graph in comments beginning with `% TrazoGrafo-v1`. Keep these lines to restore the original project, including styles and weights. Import reads the embedded project without running TeX. Manual changes to drawing commands and temporary algorithm overlays are not restored. Older TrazoGrafo exports without these comments support partial recovery of vertices and edges. Check labels, weights, directions and styles after importing older files.

## Graph tools

The **View → Graph Properties** dock follows the active document. It shows order, size, degree sequence and extremes, connectivity, bipartiteness, regularity, planarity, diameter, radius and chromatic number. It ignores directions and weights. Parallel edges count separately, a two-headed edge between distinct vertices counts as two edges, and each loop contributes two to the degree. A loop prevents proper coloring. A dash indicates an unavailable value, including distances for disconnected graphs.

For graphs with more than 100 vertices or 500 edges, click **Calculate remaining properties** to run the additional analysis in a separate process. Smaller graphs start it automatically. If the exact coloring search reaches its three-second budget or recursion limit, the panel displays bounds instead of an exact number.

- **Graph → Generate Graph** opens a new document containing a path, cycle, complete graph, complete bipartite graph, or random graph. For **Random**, enter the number of vertices and a probability between 0 and 1. Each pair of distinct nodes is connected independently with that probability. Node positions are random. A probability of 0 produces isolated nodes, and a probability of 1 produces a complete graph.
- **Graph → View and Copy LaTeX Matrices** displays an adjacency or incidence matrix and includes the vertex and edge order as comments. Adjacency entries count parallel edges, and an undirected loop contributes twice. In the incidence matrix, directed edges contribute −1 at the source and +1 at the target. A directed loop produces a zero column. An edge with arrows at both ends produces two columns.
- **Graph → Graph Layout** places nodes on a circle, in two columns, or in levels from a selected root. The levels layout follows connections in either direction. Locked nodes stay in place.
- Select an edge to edit its **Weight** and control whether it appears next to the edge. The initial weight is 1. **Graph → Shortest Path (Dijkstra)** lets you select endpoints, step through the algorithm, and highlight the result. Dijkstra's algorithm requires nonnegative weights.
- Select a node and choose **Graph → Highlight Neighbors and Show Degrees** to highlight incident edges and their endpoints. The status bar reports the undirected degree and, when the graph has directed edges, the in-degree and out-degree.

## Special graph library

Open **Graph → Special Graph Library** to browse 13 illustrated entries. Select a thumbnail to preview its drawing and vertex and edge counts. Double-click the thumbnail or choose **Create graph** to open a new editable document. The original document stays open.

- Named graphs include Petersen, Heawood and Grötzsch.
- The five Platonic solids are drawn without edge crossings.
- Hypercubes support dimensions 1–7. Wheels use 4–250 total vertices, including the hub. Stars use 1–249 leaves. Perfect binary trees use heights 0–6, measured in edges.
- Kneser graphs connect disjoint k-element subsets of an n-element set. Choose n ≥ 2k with n ≤ 100. The preview checks the limits of 250 vertices and 5,000 edges before constructing the graph. Try (5, 2) to see another drawing of the Petersen graph.

## Graph operations

Choose **Graph → Graph Operations** and select an open document as G. For a binary operation, choose another document as H or reuse G. The preview shows the topology and result size. **Create result** opens an independent, editable document and leaves both inputs unchanged.

- **Complement** connects missing pairs of distinct vertices. **Line graph** turns edges into vertices, connecting incident edges or consecutive directed arcs.
- **Edge contraction** starts with the selected edge if available. It merges its endpoints, removes loops and combines duplicate edges.
- **Disjoint union** keeps separate copies. **Join** also links every vertex of G to every vertex of H, in both directions for directed graphs.
- **Cartesian product** changes one coordinate along an edge. **Tensor product** changes both. **Strong product** includes both kinds of adjacency. Try two paths with four and three vertices to build a 4 × 3 grid using the Cartesian product.

Operations use vertex IDs and unweighted topology. Original labels, styles, drawing objects and weights stay in the source documents. Use two simple graphs of the same direction type. For mixed graphs, loops or parallel edges, **Use simple undirected graphs** explicitly ignores directions, discards loops and merges duplicates on copies. Results are limited to 1,000 vertices and 5,000 edges.

## Animated algorithms

Choose **Graph → Animated Algorithms**. Dijkstra is also available under **Graph → Shortest Path (Dijkstra)**. Choose the source and target when prompted. Use **Play**, **Pause**, **Previous**, **Next**, **Result** or **Replay** and select a speed from 0.5× to 4×. The highlighted pseudocode line indicates the current phase. Closing the player leaves the result on the canvas. Choose **View → Clear Highlights** to remove it. The player opens as a tab beside **Properties** on the right. Drag its title bar to move it, or double-click the title to detach or dock the player. The canvas remains available for zooming and panning. Editing the graph clears the previous calculation.

Use **Export final result to TikZ** in the player or **File → Export Algorithm Result to TikZ** after closing it. The preview lets you copy the code or save a .tex file with the final route, sequence badges and coloring, even when playback is paused on an earlier step. The ordinary TikZ export and saved .grafo files remain free of these annotations.

Red lines run beside the selected edges. For Dijkstra, numbered red badges show settlement order during playback and path order in the final result, starting at 1. Original vertex labels remain unchanged.

- BFS and DFS visit vertices reachable from the chosen start, respecting edge directions.
- Prim and Kruskal compute a minimum spanning forest for undirected graphs.
- Bellman–Ford shows relaxation passes and detects reachable negative cycles. Floyd–Warshall shows each intermediate vertex and reconstructs the selected route. Playback is limited to 150 vertices for Floyd–Warshall.
- Greedy coloring marks each vertex with a colored outline. It ignores directions and does not guarantee a minimum coloring.
- Euler traversal supports directed or undirected graphs, excluding isolated vertices. Repeated visits share one badge.
- Maximum flow uses weights as nonnegative capacities. Each step shows an augmenting path and the resulting total flow. Undirected edges allow flow in either direction.

## Canvas organization

- **Edit → Groups and Layers** groups nodes and drawing items so they can be selected and moved together. It also brings items to the front, sends them to the back, and locks them. Choose **Unlock Items** to unlock an item. The `.grafo` file preserves groups, layer order, and locks.
- **Edit → Styles** saves the visual properties of an item as a named style and applies it to items of the same type. Styles persist across sessions and preserve the item's text and position when applied.
- **View** contains the zoom and fit controls. Hold Ctrl and scroll the mouse wheel to zoom toward the pointer. Drag with the middle button to pan. Press Ctrl+0 to fit the drawing.

## Import and export

Choose **File → Import Edge List (CSV or Excel)** to load an edge list into a new graph document. Each row specifies a source and a target. A CSV file can start directly with edge data.

~~~csv
1,3
3,4
3,2
~~~

If the first row is an edge, leave **Skip the header row** unchecked. The dialog previews the first row for the selected columns and shows how many nodes and edges it will import.

Excel workbooks can use the same columns. Supported formats are `.xlsx`, `.xlsm`, and `.xls`. Choose the sheet with the edge list when the workbook has several sheets. You can select the source and target columns, specify whether the first row is a header, and enable directed edges from source to target. Node identifiers can be numbers or text. Repeated pairs create parallel edges, and equal endpoints create loops. You can add isolated nodes in the editor after importing.

For weighted graphs, add a **Weight** column or select one under **Weight (optional)**. For three-column files without a header, the dialog initially selects the third column as the weight. A missing weight column or empty cell gives the edge a weight of 1. The dialog reports the row number of any invalid weight.

~~~csv
Source,Target,Weight
1,2,4.5
2,3,
~~~

When you select a weight column, weights appear next to the edges and can be edited in **Edge Properties**. For decimal commas in CSV, separate columns with semicolons or enclose the weight in double quotes.

Excel import uses `openpyxl` for `.xlsx` and `.xlsm` or `xlrd` for `.xls`. If the relevant library is missing, the import dialog shows the installation command. Both the editor and CSV import work without the Excel libraries.

- **File → Export to Other Formats** saves SVG or PDF without the grid, selection boxes, or analysis highlights. Mathematical labels from the canvas preview are exported as images. TikZ export preserves those labels as LaTeX code.
- **File → Import GraphML** opens a graph in a new document. GraphML exchanges topology, edge directions, weights, labels, and coordinates. The native `.grafo` format also preserves drawing items, visual styles, and layers. For interoperability with other programs, TrazoGrafo exports each undirected edge between distinct nodes of a mixed graph as two opposing arcs. When reimported into TrazoGrafo, the two arcs are restored to one undirected edge.

## Credits

**Author** — Jorge Mario García Usuga  
**Contact** — [jmgarcia@uniquindio.edu.co](mailto:jmgarcia@uniquindio.edu.co)  
**Development assistance** — ChatGPT (OpenAI)

See also **Help → About TrazoGrafo**.

## License

TrazoGrafo is distributed under the [MIT license](LICENSE).

Dependencies are installed separately and retain their own licenses. See [PySide6](https://doc.qt.io/qtforpython-6/), [Matplotlib](https://matplotlib.org/stable/project/license.html), [NumPy](https://numpy.org/doc/stable/license.html), [defusedxml](https://pypi.org/project/defusedxml/), [openpyxl](https://pypi.org/project/openpyxl/), and [xlrd](https://pypi.org/project/xlrd/).
