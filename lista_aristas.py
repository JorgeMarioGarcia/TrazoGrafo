import csv
from codecs import BOM_UTF16_BE, BOM_UTF16_LE
from contextlib import contextmanager
from io import StringIO
from itertools import islice
from math import isfinite
from unicodedata import normalize
from zipfile import ZipFile

MAX_ARISTAS = 20000
MAX_NODOS = 5000
MAX_FILAS = 25000
MAX_COLUMNAS = 256
MAX_BYTES = 16_000_000

NOMBRES_ORIGEN = {"origen", "inicio", "source", "sourceid", "origin", "from", "nodo1", "node1", "vertice1"}
NOMBRES_DESTINO = {"destino", "fin", "target", "targetid", "destination", "to", "nodo2", "node2", "vertice2"}
NOMBRES_PESO = {"peso", "weight", "costo", "coste", "cost"}


def texto_celda(valor):
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def normalizar_nombre(valor):
    return "".join(c for c in normalize("NFKD", valor.casefold()) if c.isascii() and c.isalnum())


def detectar_columnas(primera_fila):
    nombres = [normalizar_nombre(valor) for valor in primera_fila]
    origen = next((i for i, nombre in enumerate(nombres) if nombre in NOMBRES_ORIGEN), None)
    destino = next((i for i, nombre in enumerate(nombres) if nombre in NOMBRES_DESTINO), None)
    return (origen, destino) if origen is not None and destino is not None else None


def detectar_columna_peso(primera_fila):
    return next((i for i, valor in enumerate(primera_fila) if normalizar_nombre(valor) in NOMBRES_PESO), None)


def leer_csv(ruta):
    datos = ruta.read_bytes()
    if datos.startswith((BOM_UTF16_LE, BOM_UTF16_BE)):
        texto = datos.decode("utf-16")
    else:
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252")

    primera, _, resto = texto.partition("\n")
    directiva = primera.rstrip("\r").lower()
    encabezado_excel = directiva in ("sep=,", "sep=;", "sep=\t")
    if encabezado_excel:
        separador, texto = directiva[-1], resto
    else:
        muestra = texto.lstrip()[:8192]
        separador = detectar_separador(muestra)

    lector = csv.reader(StringIO(texto, newline=""), delimiter=separador, skipinitialspace=True, strict=True)
    while True:
        fila = lector.line_num + 1 + int(encabezado_excel)
        try:
            valores = next(lector)
        except StopIteration:
            return
        except csv.Error as error:
            raise ValueError(f"Invalid CSV format at row {fila}.") from error
        yield fila, valores


def detectar_separador(muestra):
    detector = csv.Sniffer()
    for fragmento in (muestra, muestra.split("\n", 1)[0]):
        try:
            separador = detector.sniff(fragmento, delimiters=",;\t").delimiter
        except csv.Error:
            continue
        if separador == ",":
            for alternativo in (";", "\t"):
                if alternativo in fragmento and hay_pesos_con_coma(fragmento, alternativo):
                    return alternativo
        return separador
    return ","


def hay_pesos_con_coma(muestra, separador):
    try:
        filas = [fila for fila in csv.reader(StringIO(muestra), delimiter=separador, strict=True) if fila]
    except csv.Error:
        return False
    return all(2 <= len(fila) <= 3 for fila in filas) and any(
        len(fila) == 3 and "," in fila[2] and valor_peso_finito(fila[2].strip()) is not None for fila in filas
    )


def leer_xls(hoja):
    from xlrd import XL_CELL_EMPTY, XL_CELL_ERROR

    for i in range(hoja.nrows):
        valores = (
            None if celda.ctype in (XL_CELL_EMPTY, XL_CELL_ERROR) else celda.value
            for celda in hoja.row_slice(i, end_colx=MAX_COLUMNAS)
        )
        yield i + 1, valores


def preparar_filas(filas):
    resultado = []
    for numero, valores in filas:
        if numero > MAX_FILAS:
            raise ValueError(f"The table exceeds the limit of {MAX_FILAS:,} rows.")
        celdas = list(map(texto_celda, islice(valores, MAX_COLUMNAS)))
        while celdas and not celdas[-1]:
            celdas.pop()
        if celdas:
            resultado.append((numero, celdas))
    if not resultado:
        raise ValueError("The table is empty.")
    return resultado


@contextmanager
def abrir_tabla(ruta):
    if ruta.stat().st_size > MAX_BYTES:
        raise ValueError("The file exceeds 16 MB.")
    extension = ruta.suffix.lower()
    if extension == ".csv":
        yield (), lambda _: preparar_filas(leer_csv(ruta))
    elif extension in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
            from openpyxl.utils.exceptions import InvalidFileException
        except ModuleNotFoundError as error:
            raise ValueError(
                "To import .xlsx or .xlsm files, run python -m pip install openpyxl"
            ) from error

        with ZipFile(ruta) as archivo:
            if sum(entrada.file_size for entrada in archivo.infolist()) > 64_000_000:
                raise ValueError("The uncompressed Excel workbook is too large.")
        try:
            libro = load_workbook(ruta, read_only=True, data_only=True, keep_links=False)
        except InvalidFileException as error:
            raise ValueError(f"Could not open the Excel workbook. {error}") from error
        try:
            def leer_hoja(nombre):
                hoja = libro[nombre]
                hoja.reset_dimensions()
                return preparar_filas(enumerate(
                    hoja.iter_rows(max_col=MAX_COLUMNAS, values_only=True), 1,
                ))

            hojas = [hoja.title for hoja in libro.worksheets]
            if not hojas:
                raise ValueError("The workbook contains no worksheets.")
            yield hojas, leer_hoja
        finally:
            libro.close()
    elif extension == ".xls":
        try:
            from xlrd import XLRDError, open_workbook
            from xlrd.compdoc import CompDocError
        except ModuleNotFoundError as error:
            raise ValueError(
                "To import .xls files, run python -m pip install xlrd"
            ) from error

        try:
            libro = open_workbook(str(ruta), on_demand=True, ragged_rows=True)
            try:
                yield libro.sheet_names(), lambda nombre: preparar_filas(leer_xls(libro.sheet_by_name(nombre)))
            finally:
                libro.release_resources()
        except (XLRDError, CompDocError) as error:
            raise ValueError(f"Could not read the .xls workbook. {error}") from error
    else:
        raise ValueError("Choose a CSV or Excel file (.xlsx, .xlsm, or .xls).")


def valor_peso_finito(texto):
    try:
        valor = float(texto.replace(",", "."))
    except ValueError:
        return None
    return valor if isfinite(valor) and abs(valor) <= 1e100 else None


def extraer_aristas(filas, origen, destino, encabezado, columna_peso=None):
    if min(origen, destino) < 0 or origen == destino:
        raise ValueError("Select two different columns.")
    if columna_peso is not None and (columna_peso < 0 or columna_peso in (origen, destino)):
        raise ValueError("Select a weight column distinct from the source and target columns.")
    nodos = {}
    aristas = []
    pesos = [] if columna_peso is not None else None
    for numero, celdas in filas[int(encabezado):]:
        a = celdas[origen] if origen < len(celdas) else ""
        b = celdas[destino] if destino < len(celdas) else ""
        texto_peso = celdas[columna_peso] if columna_peso is not None and columna_peso < len(celdas) else ""
        if not (a or b or texto_peso):
            continue
        if not a or not b:
            raise ValueError(f"The source or target is missing at row {numero}.")
        if pesos is not None:
            peso = valor_peso_finito(texto_peso) if texto_peso else 1.0
            if peso is None:
                raise ValueError(f"Invalid weight at row {numero}. Enter a number between -1e100 and 1e100.")
            pesos.append(peso)
        i = nodos.setdefault(a, len(nodos))
        j = nodos.setdefault(b, len(nodos))
        aristas.append((i, j))
        if len(nodos) > MAX_NODOS or len(aristas) > MAX_ARISTAS:
            raise ValueError(f"The list exceeds {MAX_NODOS:,} nodes or {MAX_ARISTAS:,} edges.")
    if not aristas:
        raise ValueError("The selected columns contain no edges.")
    return list(nodos), aristas, pesos
