"""Generación, historial y exportación de informes."""
from datetime import date
from tkinter import filedialog, messagebox, ttk
from clases import validaciones as val
from clases.modelo import FORMATOS_INFORME, TIPOS_INFORME, Informe, RegistroTiempo
from pantallas.ui_comun import mostrar_error


# [DIAGRAMA] Clase PestanaInformes. Hereda de ttk.Frame. Usa Informe, RegistroTiempo y Administrador
# de clases/modelo.py.
class PestanaInformes(ttk.Frame):
    """Genera informes de horas, los guarda en la BD y los exporta a CSV o TXT."""

    def __init__(self, cuaderno, app):
        super().__init__(cuaderno, padding=10)
        self.app = app
        self.informe_actual = None
        self.informes = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=3)
        self.rowconfigure(2, weight=2)

        filtros = ttk.LabelFrame(self, text="Nuevo informe", padding=8)
        filtros.grid(row=0, column=0, sticky="ew")
        hoy = date.today()
        self.desde = self.campo(filtros, "Desde (DD-MM-AAAA):", 0,
                                val.formato_fecha(hoy.replace(day=1)))
        self.hasta = self.campo(filtros, "Hasta:", 2, val.formato_fecha(hoy))
        ttk.Label(filtros, text="Tipo:").grid(row=0, column=4, padx=(12, 4))
        self.tipo = ttk.Combobox(filtros, state="readonly", values=TIPOS_INFORME, width=20)
        self.tipo.current(0)
        self.tipo.grid(row=0, column=5)
        ttk.Label(filtros, text="Formato:").grid(row=0, column=6, padx=(12, 4))
        self.formato = ttk.Combobox(filtros, state="readonly", values=FORMATOS_INFORME, width=6)
        self.formato.current(0)
        self.formato.grid(row=0, column=7)
        ttk.Button(filtros, text="Generar", style="Principal.TButton",
                   command=self.generar).grid(row=0, column=8, padx=(14, 4))
        ttk.Button(filtros, text="Exportar archivo", command=self.exportar).grid(row=0, column=9)

        resultado = ttk.LabelFrame(self, text="Resultado", padding=8)
        resultado.grid(row=1, column=0, sticky="nsew", pady=8)
        resultado.columnconfigure(0, weight=1)
        resultado.rowconfigure(1, weight=1)
        # [DATOS] Etiqueta del informe seleccionado. mostrar() escribe el ID, tipo y período.
        # self.detalle muestra las filas y el total.
        self.titulo_resultado = ttk.Label(resultado, text="Genere un informe o elija uno del "
                                                          "historial.")
        self.titulo_resultado.grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.detalle = ttk.Treeview(resultado, columns=("nombre", "horas", "registros"),
                                    show="headings", height=9)
        for clave, texto, ancho in (("nombre", "Nombre", 420), ("horas", "Horas", 120),
                                    ("registros", "Registros", 120)):
            self.detalle.heading(clave, text=texto)
            self.detalle.column(clave, width=ancho, anchor="w")
        self.detalle.grid(row=1, column=0, sticky="nsew")

        historial = ttk.LabelFrame(self, text="Historial de informes", padding=8)
        historial.grid(row=2, column=0, sticky="nsew")
        historial.columnconfigure(0, weight=1)
        historial.rowconfigure(0, weight=1)
        columnas = (("id", "ID", 50), ("tipo", "Tipo", 180), ("periodo", "Período", 200),
                    ("formato", "Formato", 70), ("generado", "Generado", 140),
                    ("admin", "Administrador", 220))
        self.tabla = ttk.Treeview(historial, columns=[c[0] for c in columnas],
                                  show="headings", height=5, selectmode="browse")
        for clave, texto, ancho in columnas:
            self.tabla.heading(clave, text=texto)
            self.tabla.column(clave, width=ancho, anchor="w")
        self.tabla.grid(row=0, column=0, sticky="nsew")
        botones = ttk.Frame(historial)
        botones.grid(row=1, column=0, sticky="e", pady=(6, 0))
        ttk.Button(botones, text="Ver detalle", command=self.ver).pack(side="left", padx=3)
        ttk.Button(botones, text="Recalcular", command=self.recalcular).pack(side="left", padx=3)
        ttk.Button(botones, text="Eliminar", style="Peligro.TButton",
                   command=self.eliminar).pack(side="left", padx=3)
        self.cargar()

    @staticmethod
    def campo(padre, texto, columna, valor):
        ttk.Label(padre, text=texto).grid(row=0, column=columna, padx=(0, 4))
        entrada = ttk.Entry(padre, width=12)
        entrada.insert(0, valor)
        entrada.grid(row=0, column=columna + 1, padx=(0, 8))
        return entrada

    def cargar(self):
        try:
            # [DATOS] Origen del historial de self.tabla. El SELECT está en Informe.SQL_SELECT de
            # clases/modelo.py.
            informes = Informe.buscar_todos()
        except Exception as error:
            mostrar_error(self, error)
            informes = []
        self.tabla.delete(*self.tabla.get_children())
        self.informes.clear()
        for informe in informes:
            fila = self.tabla.insert("", "end", values=(
                informe.obtener_id(), informe.obtener_tipo(),
                f"{val.formato_fecha(informe.obtener_periodo_inicio())} al "
                f"{val.formato_fecha(informe.obtener_periodo_fin())}",
                informe.obtener_formato(), val.formato_fecha(informe.obtener_fecha_generacion()),
                informe.obtener_administrador().obtener_nombre()))
            self.informes[fila] = informe

    def mostrar(self, informe):
        # [DATOS] Guarda el informe visible para su exportación. self.detalle se alimenta con sus
        # grupos de horas y registros.
        self.informe_actual = informe
        self.detalle.delete(*self.detalle.get_children())
        # [DATOS] La fila TOTAL usa total_horas y cantidad_registros producidos por
        # Informe.recopilar_datos() en clases/modelo.py.
        datos = informe.obtener_datos()
        for nombre, horas, veces in informe.obtener_detalle():
            self.detalle.insert("", "end", values=(nombre, str(horas).replace(".", ","), veces))
        if datos:
            self.detalle.insert("", "end", values=("TOTAL",
                                                   str(datos["total_horas"]).replace(".", ","),
                                                   datos["cantidad_registros"]))
        self.titulo_resultado.configure(
            text=f"Informe N° {informe.obtener_id()} - {informe.obtener_tipo()} - del "
                 f"{val.formato_fecha(informe.obtener_periodo_inicio())} al "
                 f"{val.formato_fecha(informe.obtener_periodo_fin())}")

    def generar(self):
        try:
            # [DATOS] El modelo consulta RegistroTiempo por fechas y agrupa los datos. mostrar()
            # coloca el informe generado en pantalla.
            informe = self.app.usuario.obtener_empleado().generar_informe(
                None, self.tipo.get(), self.formato.get(), self.desde.get(), self.hasta.get())
            if informe is None:
                messagebox.showinfo("Sin datos", "No hay horas registradas en ese período.",
                                    parent=self)
                return
            informe.guardar()
        except Exception as error:
            mostrar_error(self, error)
            return
        self.mostrar(informe)
        self.cargar()

    def seleccionado(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            messagebox.showwarning("Sin selección", "Seleccione un informe del historial.",
                                   parent=self)
            return None
        return self.informes[seleccion[0]]

    def ver(self):
        informe = self.seleccionado()
        if informe is None:
            return
        try:
            # [DATOS] Informe.cargar_registros() recupera las horas por el puente INFORME_REGISTRO
            # para mostrar un informe del historial.
            informe.cargar_registros()
        except Exception as error:
            mostrar_error(self, error)
            return
        self.mostrar(informe)

    def recalcular(self):
        """Vuelve a calcular el informe con las horas actuales del mismo período."""
        informe = self.seleccionado()
        if informe is None:
            return
        try:
            # [DATOS] En Recalcular, el SELECT por fecha vive en clases/modelo.py. Reemplaza el
            # resumen que se pinta con mostrar().
            registros = RegistroTiempo.buscar_por_periodo(informe.obtener_periodo_inicio(),
                                                          informe.obtener_periodo_fin())
            if not informe.generar(registros):
                messagebox.showinfo("Sin datos", "Ya no hay horas registradas en ese período.",
                                    parent=self)
                return
            informe.actualizar()
        except Exception as error:
            mostrar_error(self, error)
            return
        self.mostrar(informe)
        self.cargar()

    def eliminar(self):
        informe = self.seleccionado()
        if informe is None:
            return
        if not messagebox.askyesno("Confirmar", f"¿Eliminar el informe N° {informe.obtener_id()}?",
                                   parent=self):
            return
        try:
            informe.eliminar()
        except Exception as error:
            mostrar_error(self, error)
            return
        if self.informe_actual is informe:
            self.detalle.delete(*self.detalle.get_children())
            self.informe_actual = None
        self.cargar()

    def exportar(self):
        if self.informe_actual is None:
            messagebox.showwarning("Sin informe", "Primero genere un informe o elija uno del "
                                   "historial con 'Ver detalle'.", parent=self)
            return
        formato = self.informe_actual.obtener_formato()
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Guardar informe", defaultextension=f".{formato}",
            initialfile=f"informe_{self.informe_actual.obtener_id()}.{formato}",
            filetypes=[("Archivo " + formato.upper(), f"*.{formato}")])
        if not ruta:
            return      # el usuario canceló
        try:
            archivo = self.informe_actual.exportar(ruta)
        except Exception as error:
            mostrar_error(self, error)
            return
        messagebox.showinfo("Informe exportado", f"Se guardó el archivo:\n{archivo}", parent=self)
