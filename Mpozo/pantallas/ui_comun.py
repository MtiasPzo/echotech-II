"""Mensajes, estilos y constantes compartidos por las pantallas."""
import logging
from pathlib import Path
from tkinter import messagebox, ttk
from base_de_datos.conexion import Conexion
from clases.excepciones import (ErrorAutenticacion, ErrorConexion, ErrorConfiguracion,
                         ErrorEcoTech, ErrorIntegridad, ErrorPermiso, ErrorValidacion)
ARCHIVO_LOG = Path(__file__).parent.parent / "errores.log"
logging.basicConfig(filename=ARCHIVO_LOG, level=logging.ERROR, encoding='utf-8',
                    format='%(asctime)s %(levelname)s %(message)s')
MAX_INTENTOS = 3
SEGUNDOS_BLOQUEO = 30
TEXTO_NINGUNO = '(ninguno)'
ESTADOS = ('Activo', 'Inactivo')


def configurar_estilos(ventana):
    """Un solo lugar para los colores y espacios de toda la aplicación."""
    estilo = ttk.Style(ventana)
    if "clam" in estilo.theme_names():
        estilo.theme_use("clam")
    fondo, texto, acento = "#f5f7f6", "#172b28", "#176b5b"
    estilo.configure(".", font=("Segoe UI", 10), foreground=texto)
    estilo.configure("TFrame", background=fondo)
    estilo.configure("TLabel", background=fondo)
    estilo.configure("TLabelframe", background=fondo, bordercolor="#d9e3df")
    estilo.configure("TLabelframe.Label", background=fondo,
                     font=("Segoe UI", 10, "bold"))
    estilo.configure("TButton", padding=(10, 7))
    estilo.configure("Principal.TButton", background=acento, foreground="white")
    estilo.map("Principal.TButton", background=[("active", "#125346")])
    estilo.configure("Peligro.TButton", foreground="#a33333")
    estilo.configure("Titulo.TLabel", font=("Segoe UI", 18, "bold"))
    estilo.configure("Subtitulo.TLabel", font=("Segoe UI", 10))
    estilo.configure("Seccion.TLabel", font=("Segoe UI", 12, "bold"))
    estilo.configure("Treeview", rowheight=28, background="white",
                     fieldbackground="white")
    estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
    estilo.configure("TNotebook.Tab", padding=(12, 8))
    ventana.configure(background=fondo)


# [DATOS] Traduce las clases de clases/excepciones.py a mensajes Tkinter que usan CRUD, sesión e
# informes.
def mostrar_error(ventana, error):
    """Muestra cada tipo de error con un título distinto. Nunca cierra el programa."""
    if isinstance(error, ErrorValidacion):
        messagebox.showwarning("Revise los datos", str(error), parent=ventana)
    elif isinstance(error, (ErrorConexion, ErrorConfiguracion)):
        messagebox.showerror("Problema de conexión", str(error), parent=ventana)
    elif isinstance(error, ErrorIntegridad):
        messagebox.showerror("Operación no permitida", str(error), parent=ventana)
    elif isinstance(error, (ErrorPermiso, ErrorAutenticacion)):
        messagebox.showerror("Acceso denegado", str(error), parent=ventana)
    elif isinstance(error, ErrorEcoTech):
        messagebox.showerror("Error", str(error), parent=ventana)
    else:
        # Error no previsto: se guarda el detalle técnico en errores.log.
        logging.error("Error inesperado", exc_info=(type(error), error, error.__traceback__))
        messagebox.showerror("Error inesperado",
                             "Ocurrió un error inesperado y la operación no se realizó.\n"
                             "El detalle quedó guardado en errores.log.\n\n"
                             f"{type(error).__name__}: {error}", parent=ventana)


def probar_conexion(ventana):
    try:
        # [DATOS] La variable version procede de base_de_datos/conexion.py. Se muestra como
        # «Servidor» en el cuadro de conexión exitosa.
        version = Conexion().probar()
    except ErrorEcoTech as error:
        mostrar_error(ventana, error)
        return
    messagebox.showinfo("Conexión exitosa",
                        f"La conexión con la base de datos funciona.\nServidor: {version}",
                        parent=ventana)
