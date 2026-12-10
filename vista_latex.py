from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory

from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QLabel, QPlainTextEdit, QVBoxLayout

from archivos_grafo import guardar_bytes


class VistaLatex(QDialog):
    def __init__(self, padre, codigo):
        super().__init__(padre)
        self.setWindowTitle("Compiled LaTeX preview")
        self.resize(820, 640)
        layout = QVBoxLayout(self)
        self.estado = QLabel("Compiling with pdfLaTeX…")
        self.pdf = QPdfDocument(self)
        self.vista = QPdfView()
        self.vista.setDocument(self.pdf)
        self.vista.setPageMode(QPdfView.PageMode.MultiPage)
        self.vista.setZoomMode(QPdfView.ZoomMode.FitInView)
        self.errores = QPlainTextEdit()
        self.errores.setReadOnly(True)
        self.errores.hide()
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.guardar = botones.addButton("Save PDF…", QDialogButtonBox.ButtonRole.ActionRole)
        self.guardar.setEnabled(False)
        self.guardar.clicked.connect(self.guardar_pdf)
        botones.rejected.connect(self.reject)
        for widget in (self.estado, self.vista, self.errores, botones):
            layout.addWidget(widget)
        self.temporal = TemporaryDirectory(prefix="trazografo-")
        self.ruta = Path(self.temporal.name)
        self.proceso = QProcess(self)
        self.proceso.setWorkingDirectory(str(self.ruta))
        self.proceso.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.proceso.kill)
        self.finished.connect(self.limpiar)
        if not which("pdflatex"):
            self.estado.setText("Install pdfLaTeX and TikZ to preview this document.")
            return
        (self.ruta / "preview.tex").write_text(codigo, encoding="utf-8")
        entorno = QProcessEnvironment.systemEnvironment()
        for clave in ("openin_any", "openout_any"):
            entorno.insert(clave, "p")
        entorno.insert("TEXMFOUTPUT", str(self.ruta))
        self.proceso.setProcessEnvironment(entorno)
        self.proceso.finished.connect(self.terminar)
        self.proceso.errorOccurred.connect(self.error)
        self.timer.start(60000)
        self.proceso.start("pdflatex", ["-no-shell-escape", "-halt-on-error",
                                      "-interaction=nonstopmode", "preview.tex"])

    def error(self, tipo):
        if tipo == QProcess.ProcessError.FailedToStart:
            self.estado.setText(self.proceso.errorString())

    def terminar(self, codigo):
        agotado = not self.timer.isActive()
        self.timer.stop()
        if codigo == 0 and self.pdf.load(str(self.ruta / "preview.pdf")) == QPdfDocument.Error.None_:
            self.guardar.setEnabled(True)
            self.estado.setText(f"PDF · {self.pdf.pageCount()} page(s)")
            return
        self.estado.setText("Preview timed out." if agotado else "Compilation failed. Check the log below.")
        self.vista.hide()
        self.errores.show()
        self.errores.setPlainText(bytes(self.proceso.readAllStandardOutput()).decode(errors="replace")[-2800:])

    def guardar_pdf(self):
        dialogo = QFileDialog(self, "Save compiled PDF")
        dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialogo.setDefaultSuffix("pdf")
        dialogo.setNameFilter("PDF (*.pdf)")
        dialogo.selectFile("grafo.pdf")
        if dialogo.exec():
            try:
                ruta = dialogo.selectedFiles()[0]
                guardar_bytes(ruta, (self.ruta / "preview.pdf").read_bytes())
                self.estado.setText(f"Saved to {ruta}")
            except OSError as error:
                self.estado.setText(str(error))
        dialogo.deleteLater()

    def limpiar(self):
        self.timer.stop()
        if self.proceso.state() != QProcess.ProcessState.NotRunning:
            self.proceso.kill()
            self.proceso.waitForFinished(1000)
        self.pdf.close()
        self.temporal.cleanup()
