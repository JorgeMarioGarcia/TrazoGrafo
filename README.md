# TrazoGrafo

Editor visual de grafos y dígrafos para Linux, escrito en Python con PySide6.

- Crea nodos y personaliza su forma, estilo y etiqueta.
- Dibuja aristas rectas o curvas, aristas paralelas y lazos. Añade flechas y edita su trazo y etiqueta.
- Agrega texto, líneas y flechas libres al lienzo.
- Abre varios documentos en la misma ventana y guarda los proyectos en archivos `.grafo`.
- Exporta figuras a LaTeX con TikZ.

## Instalación en Linux

Ejecuta los siguientes comandos desde la carpeta del proyecto. Necesitas tener Python 3 instalado.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

El editor exporta un fragmento `.tex` que puedes insertar en un documento LaTeX con `\usepackage{tikz}` en el preámbulo. Necesitas una distribución como TeX Live para compilar el documento a PDF.

## Créditos

**Autor** — Jorge Mario García Usuga  
**Contacto** — [jmgarcia@uniquindio.edu.co](mailto:jmgarcia@uniquindio.edu.co)  
**Asistencia en el desarrollo** — ChatGPT (OpenAI)

La información también está disponible en **Ayuda → Acerca de TrazoGrafo**.

## Licencia

El código de TrazoGrafo se distribuye bajo la licencia [MIT](LICENSE).

Las dependencias se instalan por separado y conservan sus propias licencias. Consulta la información de [PySide6](https://doc.qt.io/qtforpython-6/), [Matplotlib](https://matplotlib.org/stable/project/license.html) y [NumPy](https://numpy.org/doc/stable/license.html).
