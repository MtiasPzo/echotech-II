"""Ventana principal, ingreso de usuarios y cambio de contraseña."""
import logging
import tkinter as tk
from tkinter import messagebox, ttk
from base_de_datos.conexion import Conexion
from clases.excepciones import ErrorAutenticacion, ErrorEcoTech, ErrorValidacion
from clases.modelo import Administrador, Usuario
from pantallas.ui_comun import (MAX_INTENTOS, SEGUNDOS_BLOQUEO, configurar_estilos,
                      mostrar_error, probar_conexion)
from pantallas.ui_crud import (PestanaAdministradores, PestanaDepartamentos,
                     PestanaEmpleados, PestanaProyectos, PestanaRegistros,
                     PestanaUsuarios)
from pantallas.ui_informes import PestanaInformes
from pantallas.ui_divisas import PestanaDivisas
from pantallas.ui_clima import PestanaClima


# [DIAGRAMA] Clase Aplicacion. Hereda de tk.Tk. interfaz.py la inicia y esta clase abre MarcoLogin o
# MarcoPrincipal.
class Aplicacion(tk.Tk):
    """Ventana raíz. Cambia entre el inicio de sesión y la ventana principal."""

    def __init__(self):
        super().__init__()
        self.title("EcoTech Solutions - Sistema de gestión de empleados")
        self.geometry("1320x720")
        self.minsize(1100, 640)
        self.usuario = None
        self.marco = None
        configurar_estilos(self)
        self.protocol("WM_DELETE_WINDOW", self.salir)
        self.mostrar_login()

    def report_callback_exception(self, tipo, valor, traza):
        """Red de seguridad de Tkinter: un error no controlado no cierra la ventana."""
        logging.error("Error no controlado en la interfaz", exc_info=(tipo, valor, traza))
        messagebox.showerror("Error inesperado",
                             "Ocurrió un error inesperado. El detalle quedó guardado en "
                             f"errores.log.\n\n{tipo.__name__}: {valor}", parent=self)

    def cambiar_marco(self, marco):
        if self.marco is not None:
            self.marco.destroy()
        self.marco = marco
        marco.pack(fill="both", expand=True)

    def mostrar_login(self):
        self.usuario = None
        self.cambiar_marco(MarcoLogin(self))

    def iniciar_sesion(self, usuario):
        # [DATOS] La cuenta devuelta por MarcoLogin se guarda en self.usuario. MarcoPrincipal usa
        # esta variable para su encabezado y permisos.
        self.usuario = usuario
        self.cambiar_marco(MarcoPrincipal(self))

    def cerrar_sesion(self):
        if messagebox.askyesno("Cerrar sesión", "¿Desea cerrar la sesión?", parent=self):
            self.mostrar_login()

    def salir(self):
        try:
            # [DATOS] Al salir se cierra la conexión compartida definida en
            # base_de_datos/conexion.py.
            Conexion().cerrar()
        except ErrorEcoTech:
            pass    # si nunca hubo conexión (p. ej. falta config.json) no hay nada que cerrar
        self.destroy()


# [DIAGRAMA] Clase MarcoLogin. Hereda de ttk.Frame y consulta Usuario.iniciar_sesion() al ingresar.
class MarcoLogin(ttk.Frame):
    """Inicio de sesión con límite de intentos fallidos."""

    def __init__(self, app):
        super().__init__(app, padding=30)
        self.app = app
        self.intentos = 0
        caja = ttk.Frame(self, padding=30, relief="groove", borderwidth=2)
        caja.place(relx=0.5, rely=0.45, anchor="center")
        ttk.Label(caja, text="EcoTech Solutions", style="Titulo.TLabel").grid(
            row=0, column=0, columnspan=2, pady=(0, 2))
        ttk.Label(caja, text="Sistema de gestión de empleados", style="Subtitulo.TLabel").grid(
            row=1, column=0, columnspan=2, pady=(0, 20))
        ttk.Label(caja, text="Usuario:").grid(row=2, column=0, sticky="w", pady=5)
        self.entrada_usuario = ttk.Entry(caja, width=30)
        self.entrada_usuario.grid(row=2, column=1, pady=5)
        ttk.Label(caja, text="Contraseña:").grid(row=3, column=0, sticky="w", pady=5)
        self.entrada_clave = ttk.Entry(caja, width=30, show="*")
        self.entrada_clave.grid(row=3, column=1, pady=5)
        self.boton_ingresar = ttk.Button(caja, text="Ingresar",
                                        style="Principal.TButton", command=self.ingresar)
        self.boton_ingresar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(15, 5))
        ttk.Button(caja, text="Probar conexión", command=lambda: probar_conexion(self)).grid(
            row=5, column=0, columnspan=2, sticky="ew")
        # [DATOS] Etiqueta para avisos del formulario. ingresar() y bloquear() cambian su texto con
        # configure().
        self.mensaje = ttk.Label(caja, text="", wraplength=300, justify="center")
        self.mensaje.grid(row=6, column=0, columnspan=2, pady=(12, 0))
        self.entrada_usuario.bind("<Return>", lambda evento: self.entrada_clave.focus())
        self.entrada_clave.bind("<Return>", lambda evento: self.ingresar())
        self.entrada_usuario.focus()

    def ingresar(self):
        if str(self.boton_ingresar["state"]) == "disabled":
            return
        nombre = self.entrada_usuario.get()
        clave = self.entrada_clave.get()
        if not nombre.strip() or not clave:
            self.mensaje.configure(text="Ingrese su usuario y su contraseña.")
            return
        try:
            # [DATOS] La cuenta viene de clases/modelo.py. Usuario.buscar_por_nombre_usuario()
            # ejecuta el SELECT en Oracle.
            usuario = Usuario.iniciar_sesion(nombre, clave)
        except ErrorAutenticacion as error:
            self.intentos += 1
            self.entrada_clave.delete(0, tk.END)
            restantes = MAX_INTENTOS - self.intentos
            if restantes <= 0:
                self.bloquear(SEGUNDOS_BLOQUEO)
            else:
                self.mensaje.configure(text=f"{error} Intentos restantes: {restantes}.")
            return
        except ErrorEcoTech as error:
            mostrar_error(self, error)
            return
        self.app.iniciar_sesion(usuario)

    def bloquear(self, segundos):
        """Después de 3 intentos fallidos se bloquea el formulario por 30 segundos."""
        if not self.winfo_exists():
            return
        if segundos > 0:
            self.boton_ingresar.configure(state="disabled")
            self.mensaje.configure(text=f"Demasiados intentos fallidos. Espere {segundos} "
                                        "segundos para volver a intentarlo.")
            self.after(1000, self.bloquear, segundos - 1)
        else:
            self.intentos = 0
            self.boton_ingresar.configure(state="normal")
            self.mensaje.configure(text="Puede intentarlo nuevamente.")


# [DIAGRAMA] Clase MarcoPrincipal. Hereda de ttk.Frame. Reúne las pestañas en un ttk.Notebook y abre
# VentanaCambiarContrasena.
class MarcoPrincipal(ttk.Frame):
    """Barra superior con el usuario y pestañas según el rol y los permisos."""

    def __init__(self, app):
        super().__init__(app, padding=8)
        # [DATOS] usuario y empleado salen de la sesión autenticada. El ttk.Label de la barra
        # presenta cuenta, nombre del empleado y rol.
        usuario = app.usuario
        empleado = usuario.obtener_empleado()
        ttk.Label(self, text="Panel de gestión", style="Titulo.TLabel").pack(
            anchor="w", padx=4, pady=(2, 8))
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text=f"Usuario: {usuario.obtener_nombre_usuario()}   |   "
                              f"{empleado.obtener_nombre()}   |   Rol: {usuario.obtener_rol()}"
                  ).pack(side="left")
        ttk.Button(barra, text="Cerrar sesión", command=app.cerrar_sesion).pack(side="right")
        ttk.Button(barra, text="Cambiar contraseña",
                   command=lambda: VentanaCambiarContrasena(app, usuario)).pack(side="right",
                                                                                padx=5)
        ttk.Button(barra, text="Probar conexión",
                   command=lambda: probar_conexion(self)).pack(side="right")

        # [DATOS] Contenedor del diagrama de interfaz. Las pestañas se agregan según los permisos de
        # Administrador, además de Clima y Divisas.
        self.cuaderno = ttk.Notebook(self)
        self.cuaderno.pack(fill="both", expand=True)
        if isinstance(empleado, Administrador):
            if empleado.tiene_permiso("gestionar_empleados"):
                self.agregar(PestanaEmpleados(self.cuaderno, app), "Empleados")
            if empleado.tiene_permiso("gestionar_departamentos"):
                self.agregar(PestanaDepartamentos(self.cuaderno, app), "Departamentos")
            if empleado.tiene_permiso("gestionar_proyectos"):
                self.agregar(PestanaProyectos(self.cuaderno, app), "Proyectos")
                self.agregar(PestanaRegistros(self.cuaderno, app), "Registro de horas")
            else:
                self.agregar(PestanaRegistros(self.cuaderno, app, empleado), "Mis horas")
            if empleado.tiene_permiso("gestionar_usuarios"):
                self.agregar(PestanaAdministradores(self.cuaderno, app), "Administradores")
                self.agregar(PestanaUsuarios(self.cuaderno, app), "Usuarios")
            if empleado.tiene_permiso("generar_informes"):
                self.agregar(PestanaInformes(self.cuaderno, app), "Informes")
        else:
            # Un empleado sin perfil de administrador solo registra sus propias horas.
            self.agregar(PestanaRegistros(self.cuaderno, app, empleado), "Mis horas")

        self.agregar(PestanaDivisas(self.cuaderno), "Divisas")
        self.agregar(PestanaClima(self.cuaderno), "Clima")

        # Al cambiar de pestaña se recargan sus datos, así una pestaña ve lo que se
        # guardó en otra (por ejemplo, un empleado nuevo aparece en Proyectos).
        self.cuaderno.bind("<<NotebookTabChanged>>", self.al_cambiar_pestana)

    def agregar(self, pestana, titulo):
        self.cuaderno.add(pestana, text=titulo)

    def al_cambiar_pestana(self, evento=None):
        pestana = self.nametowidget(self.cuaderno.select())
        # [DATOS] La pestaña seleccionada actualiza su contenido. Las tablas CRUD vuelven a pedir
        # objetos a clases/modelo.py.
        pestana.cargar()


# [DIAGRAMA] Clase VentanaCambiarContrasena. Hereda de tk.Toplevel y delega el cambio en
# Usuario.cambiar_contrasena().
class VentanaCambiarContrasena(tk.Toplevel):
    def __init__(self, app, usuario):
        super().__init__(app)
        self.title("Cambiar contraseña")
        self.resizable(False, False)
        self.transient(app)
        self.usuario = usuario
        marco = ttk.Frame(self, padding=20)
        marco.pack()
        self.entradas = {}
        for fila, texto in enumerate(("Contraseña actual", "Contraseña nueva", "Repetir nueva")):
            ttk.Label(marco, text=texto + ":").grid(row=fila, column=0, sticky="w", pady=4)
            entrada = ttk.Entry(marco, show="*", width=28)
            entrada.grid(row=fila, column=1, pady=4)
            self.entradas[texto] = entrada
        ttk.Label(marco, text="Mínimo 8 caracteres, con letras y números.").grid(
            row=3, column=0, columnspan=2, pady=(4, 10))
        ttk.Button(marco, text="Guardar", command=self.guardar).grid(row=4, column=1, sticky="e")
        self.entradas["Contraseña actual"].focus()
        self.grab_set()     # ventana modal

    def guardar(self):
        actual = self.entradas["Contraseña actual"].get()
        nueva = self.entradas["Contraseña nueva"].get()
        try:
            if nueva != self.entradas["Repetir nueva"].get():
                raise ErrorValidacion("Las contraseñas nuevas no coinciden.")
            # [DATOS] Usuario.cambiar_contrasena() valida y llama a actualizar() en
            # clases/modelo.py. El resultado se comunica con un cuadro de diálogo.
            self.usuario.cambiar_contrasena(actual, nueva)
        except Exception as error:
            mostrar_error(self, error)
            return
        messagebox.showinfo("Contraseña", "La contraseña se cambió correctamente.", parent=self)
        self.destroy()
