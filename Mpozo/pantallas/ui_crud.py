"""Formulario y tabla reutilizables, más las pestañas de mantenimiento."""
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk
from clases import validaciones as val
from clases.excepciones import ErrorValidacion
from clases.modelo import (PERMISOS_DISPONIBLES, Administrador, Departamento,
                    Empleado, Proyecto, RegistroTiempo, Usuario)
from pantallas.ui_comun import ESTADOS, TEXTO_NINGUNO, mostrar_error


# [DIAGRAMA] Clase PestanaCRUD. Hereda de ttk.Frame. Sus subclases definen qué objetos consulta y
# qué columnas muestra.
class PestanaCRUD(ttk.Frame):
    """Formulario + tabla + botones CRUD. Las subclases completan los detalles."""

    entidad = "registro"
    titulo_formulario = "Datos"
    columnas = ()           # (clave, encabezado, ancho)
    campos = ()             # (nombre, tipo, extra). tipo: texto, clave, opciones, seleccion

    def __init__(self, cuaderno, app):
        super().__init__(cuaderno, padding=10)
        self.app = app
        self.entradas = {}
        self.selecciones = {}       # campo -> {texto mostrado: objeto}
        self.objetos = {}           # fila de la tabla -> objeto
        self.lista = []
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text=self.titulo_formulario, style="Seccion.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.crear_formulario()
        self.crear_tabla()
        self.cargar()
        self.limpiar()

    # ------------------------------------------- métodos que define cada subclase
    def obtener_objetos(self):
        raise NotImplementedError

    def valores_fila(self, objeto):
        raise NotImplementedError

    def datos_formulario(self, objeto):
        raise NotImplementedError

    def crear_objeto(self, datos):
        raise NotImplementedError

    def modificar_objeto(self, objeto, datos):
        raise NotImplementedError

    def antes_de_eliminar(self, objeto):
        """Gancho opcional para impedir eliminaciones (por defecto no hace nada)."""

    def crear_extras(self, marco, fila):
        """Gancho opcional para agregar controles bajo los campos. Devuelve la fila libre."""
        return fila

    def administrador(self):
        return self.app.usuario.obtener_empleado()

    # ----------------------------------------------------------- construcción
    def crear_formulario(self):
        marco = ttk.LabelFrame(self, text="Formulario", padding=10)
        marco.grid(row=1, column=0, sticky="nsw", padx=(0, 10))
        for fila, (nombre, tipo, extra) in enumerate(self.campos):
            ttk.Label(marco, text=nombre + ":").grid(row=fila, column=0, sticky="w", pady=3)
            if tipo in ("opciones", "seleccion"):
                entrada = ttk.Combobox(marco, state="readonly", width=29)
                if tipo == "opciones":
                    entrada.configure(values=extra)
            else:
                entrada = ttk.Entry(marco, width=32, show="*" if tipo == "clave" else "")
            entrada.grid(row=fila, column=1, sticky="ew", pady=3, padx=(6, 0))
            self.entradas[nombre] = entrada
        fila = self.crear_extras(marco, len(self.campos))
        botones = ttk.Frame(marco)
        botones.grid(row=fila, column=0, columnspan=2, pady=(12, 0))
        for texto, accion, estilo in (
            ("Guardar nuevo", self.guardar, "Principal.TButton"),
            ("Modificar", self.modificar, "TButton"),
            ("Eliminar", self.eliminar, "Peligro.TButton"),
            ("Limpiar", self.limpiar, "TButton"),
        ):
            ttk.Button(botones, text=texto, command=accion, style=estilo).pack(
                side="left", padx=3)
        self.marco_formulario = marco
        self.fila_libre = fila + 1

    def crear_tabla(self):
        marco = ttk.Frame(self)
        marco.grid(row=1, column=1, sticky="nsew")
        marco.rowconfigure(1, weight=1)
        marco.columnconfigure(0, weight=1)
        barra = ttk.Frame(marco)
        barra.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(barra, text="Buscar:").pack(side="left")
        self.filtro = ttk.Entry(barra, width=30)
        self.filtro.pack(side="left", padx=5)
        self.filtro.bind("<KeyRelease>", lambda evento: self.mostrar_filas())
        ttk.Button(barra, text="Recargar", command=self.cargar).pack(side="left")
        self.contador = ttk.Label(barra, text="")
        self.contador.pack(side="right")
        self.tabla = ttk.Treeview(marco, columns=[c[0] for c in self.columnas],
                                  show="headings", selectmode="browse")
        for clave, encabezado, ancho in self.columnas:
            self.tabla.heading(clave, text=encabezado)
            self.tabla.column(clave, width=ancho, minwidth=40, anchor="w")
        barra_vertical = ttk.Scrollbar(marco, orient="vertical", command=self.tabla.yview)
        barra_horizontal = ttk.Scrollbar(marco, orient="horizontal", command=self.tabla.xview)
        self.tabla.configure(yscrollcommand=barra_vertical.set,
                             xscrollcommand=barra_horizontal.set)
        self.tabla.grid(row=1, column=0, sticky="nsew")
        barra_vertical.grid(row=1, column=1, sticky="ns")
        barra_horizontal.grid(row=2, column=0, sticky="ew")
        self.tabla.bind("<<TreeviewSelect>>", self.seleccionar)

    # --------------------------------------------------------------- datos
    def cargar(self):
        """Vuelve a leer los objetos desde la base de datos."""
        try:
            # [DATOS] self.lista recibe objetos de la subclase. Por ejemplo, en Empleados procede de
            # Empleado.buscar_todos() en clases/modelo.py.
            self.lista = self.obtener_objetos()
            self.actualizar_selecciones()
        except Exception as error:
            self.lista = []
            mostrar_error(self, error)
        self.mostrar_filas()

    def mostrar_filas(self):
        texto = self.filtro.get().strip().lower()
        self.tabla.delete(*self.tabla.get_children())
        self.objetos.clear()
        for objeto in self.lista:
            # [DATOS] valores es la tupla que se muestra en self.tabla con insert(values=valores).
            # El filtro busca sobre esa tupla en memoria.
            valores = self.valores_fila(objeto)
            if texto and texto not in " ".join(str(v) for v in valores).lower():
                continue
            fila = self.tabla.insert("", "end", values=valores)
            self.objetos[fila] = objeto
        # [DATOS] El contador visible compara las filas insertadas en self.objetos con el total de
        # objetos de self.lista.
        self.contador.configure(text=f"{len(self.objetos)} de {len(self.lista)} registros")

    def actualizar_selecciones(self):
        """Carga las listas desplegables que muestran objetos (ID - Nombre)."""
        for nombre, tipo, extra in self.campos:
            if tipo != "seleccion":
                continue
            funcion, permite_vacio = extra
            self.llenar_seleccion(nombre, funcion(), permite_vacio)

    def llenar_seleccion(self, nombre, objetos, permite_vacio):
        opciones = {str(objeto): objeto for objeto in objetos}
        textos = list(opciones)
        if permite_vacio:
            textos.insert(0, TEXTO_NINGUNO)
        # [DATOS] Los desplegables muestran textos. self.selecciones conserva el objeto del modelo
        # que corresponde a cada texto para leer_formulario().
        self.selecciones[nombre] = opciones
        self.entradas[nombre].configure(values=textos)
        self.entradas[nombre].set(textos[0] if textos else "")

    def leer_formulario(self):
        datos = {}
        for nombre, tipo, _ in self.campos:
            texto = self.entradas[nombre].get()
            if tipo == "seleccion":
                datos[nombre] = self.selecciones.get(nombre, {}).get(texto)
            else:
                datos[nombre] = texto
        return datos

    def llenar_formulario(self, datos):
        for nombre, valor in datos.items():
            entrada = self.entradas[nombre]
            if isinstance(entrada, ttk.Combobox):
                if valor is None:
                    texto = TEXTO_NINGUNO
                elif isinstance(valor, str):
                    texto = valor
                else:
                    texto = str(valor)
                    # Si el objeto no está en la lista (p. ej. proyecto inactivo), se agrega.
                    self.selecciones.setdefault(nombre, {}).setdefault(texto, valor)
                valores = list(entrada.cget("values"))
                if texto not in valores:
                    entrada.configure(values=valores + [texto])
                entrada.set(texto)
            else:
                entrada.delete(0, tk.END)
                entrada.insert(0, "" if valor is None else str(valor))

    def seleccionar(self, evento=None):
        seleccion = self.tabla.selection()
        if seleccion and seleccion[0] in self.objetos:
            # [DATOS] self.objetos vincula la fila seleccionada con el objeto consultado.
            # datos_formulario() rellena sus datos en los controles.
            self.llenar_formulario(self.datos_formulario(self.objetos[seleccion[0]]))

    def seleccionar_por_id(self, id_objeto):
        for fila, objeto in self.objetos.items():
            if objeto.obtener_id() == id_objeto:
                self.tabla.selection_set(fila)
                self.tabla.see(fila)
                return

    def objeto_seleccionado(self):
        seleccion = self.tabla.selection()
        if not seleccion or seleccion[0] not in self.objetos:
            messagebox.showwarning("Sin selección", f"Seleccione primero un {self.entidad} "
                                   "de la tabla.", parent=self)
            return None
        return self.objetos[seleccion[0]]

    def limpiar(self):
        for nombre, tipo, extra in self.campos:
            entrada = self.entradas[nombre]
            if isinstance(entrada, ttk.Combobox):
                valores = entrada.cget("values")
                entrada.set(valores[0] if valores else "")
            else:
                entrada.delete(0, tk.END)
        if self.tabla.selection():
            self.tabla.selection_remove(self.tabla.selection())

    def informar_error(self, error):
        mostrar_error(self, error)
        # [DATOS] ErrorValidacion.campo se define en clases/excepciones.py. Permite enfocar el
        # control si coincide con una entrada.
        campo = getattr(error, "campo", None)
        for nombre in self.entradas:      # deja el cursor en el campo con problemas
            if campo and nombre.startswith(campo):
                self.entradas[nombre].focus()
                break

    # ------------------------------------------------------------- CRUD
    def guardar(self):
        try:
            objeto = self.crear_objeto(self.leer_formulario())
            # [DATOS] El objeto concreto de clases/modelo.py ejecuta el INSERT. Su ID vuelve a esta
            # pantalla para el mensaje «Guardado».
            objeto.guardar()
        except Exception as error:
            self.informar_error(error)
            return
        self.cargar()
        self.limpiar()
        messagebox.showinfo("Guardado", f"El {self.entidad} se guardó correctamente.\n"
                            f"ID asignado: {objeto.obtener_id()}", parent=self)

    def modificar(self):
        objeto = self.objeto_seleccionado()
        if objeto is None:
            return
        try:
            self.modificar_objeto(objeto, self.leer_formulario())
            objeto.actualizar()
        except Exception as error:
            self.informar_error(error)
            self.cargar()        # descarta los cambios que quedaron solo en memoria
            self.seleccionar_por_id(objeto.obtener_id())
            return
        self.cargar()
        self.limpiar()
        messagebox.showinfo("Modificado", f"El {self.entidad} se modificó correctamente.",
                            parent=self)

    def eliminar(self):
        objeto = self.objeto_seleccionado()
        if objeto is None:
            return
        if not messagebox.askyesno("Confirmar eliminación",
                                   f"¿Está seguro de eliminar el {self.entidad} «{objeto}»?\n"
                                   "Esta acción no se puede deshacer.", parent=self):
            return
        try:
            self.antes_de_eliminar(objeto)
            objeto.eliminar()
        except Exception as error:
            self.informar_error(error)
            return
        self.cargar()
        self.limpiar()
        messagebox.showinfo("Eliminado", f"El {self.entidad} se eliminó correctamente.",
                            parent=self)


def texto_estado(activo):
    return "Activo" if activo else "Inactivo"


# [DIAGRAMA] Clase PestanaEmpleados. Hereda de PestanaCRUD. Lee y guarda objetos Empleado de
# clases/modelo.py.
class PestanaEmpleados(PestanaCRUD):
    entidad = "empleado"
    titulo_formulario = "Datos del empleado"
    columnas = (("id", "ID", 35), ("nombre", "Nombre", 165), ("correo", "Correo", 190),
                ("telefono", "Teléfono", 100), ("departamento", "Departamento", 150),
                ("salario", "Salario", 80), ("estado", "Estado", 60))

    def __init__(self, cuaderno, app):
        self.campos = self.definir_campos()
        super().__init__(cuaderno, app)

    # [DATOS] El selector Departamento carga las opciones con Departamento.buscar_todos() de
    # clases/modelo.py.
    def definir_campos(self):
        return (("Nombre completo", "texto", None), ("Dirección", "texto", None),
                ("Teléfono", "texto", None), ("Correo electrónico", "texto", None),
                ("Fecha de inicio (DD-MM-AAAA)", "texto", None), ("Salario", "texto", None),
                ("Departamento", "seleccion", (Departamento.buscar_todos, True)),
                ("Estado", "opciones", ESTADOS))

    def obtener_objetos(self):
        # [DATOS] Origen de self.lista para Empleados. En clases/modelo.py, Empleado.SQL_SELECT trae
        # también el departamento.
        return Empleado.buscar_todos()

    # [DATOS] Entrega a self.tabla nombre, contacto, departamento, salario y estado, además del ID.
    def valores_fila(self, empleado):
        departamento = empleado.obtener_departamento()
        return (empleado.obtener_id(), empleado.obtener_nombre(), empleado.obtener_correo(),
                empleado.obtener_telefono(), departamento.obtener_nombre() if departamento else "-",
                val.formato_pesos(empleado.obtener_salario()), texto_estado(empleado.esta_activo()))

    def datos_formulario(self, empleado):
        return {"Nombre completo": empleado.obtener_nombre(),
                "Dirección": empleado.obtener_direccion(),
                "Teléfono": empleado.obtener_telefono(),
                "Correo electrónico": empleado.obtener_correo(),
                "Fecha de inicio (DD-MM-AAAA)": val.formato_fecha(empleado.obtener_fecha_inicio()),
                "Salario": int(empleado.obtener_salario()),
                "Departamento": empleado.obtener_departamento(),
                "Estado": texto_estado(empleado.esta_activo())}

    def crear_objeto(self, datos):
        # Se usa el método del UML: el administrador registra al empleado.
        # [DATOS] Administrador.registrar_empleado() valida permiso y crea el objeto.
        # PestanaCRUD.guardar() lo persiste.
        empleado = self.administrador().registrar_empleado(
            None, datos["Nombre completo"], datos["Dirección"], datos["Teléfono"],
            datos["Correo electrónico"], datos["Fecha de inicio (DD-MM-AAAA)"], datos["Salario"])
        self.aplicar_estado_y_departamento(empleado, datos)
        return empleado

    def modificar_objeto(self, empleado, datos):
        empleado.modificar_nombre(datos["Nombre completo"])
        empleado.actualizar_datos(datos["Dirección"], datos["Teléfono"],
                                  datos["Correo electrónico"])
        empleado.modificar_fecha_inicio(datos["Fecha de inicio (DD-MM-AAAA)"])
        empleado.modificar_salario(datos["Salario"])
        self.aplicar_estado_y_departamento(empleado, datos)

    def aplicar_estado_y_departamento(self, empleado, datos):
        if datos["Estado"] == "Activo":
            empleado.activar()
        else:
            empleado.desactivar()
        nuevo = datos["Departamento"]
        if nuevo is None:
            empleado.quitar_departamento()
        elif empleado.obtener_departamento() != nuevo:
            if not self.administrador().asignar_departamento(empleado, nuevo):
                raise ErrorValidacion(f"No se puede asignar al departamento "
                                      f"«{nuevo.obtener_nombre()}» porque está inactivo.",
                                      "Departamento")

    def antes_de_eliminar(self, empleado):
        if empleado == self.app.usuario.obtener_empleado():
            raise ErrorValidacion("No puede eliminar su propia ficha mientras tiene la sesión "
                                  "abierta.")


# [DIAGRAMA] Clase PestanaAdministradores. Hereda de PestanaEmpleados. Reutiliza su formulario y
# añade área y permisos.
class PestanaAdministradores(PestanaEmpleados):
    """Reutiliza todo PestanaEmpleados (herencia) y agrega área y permisos."""

    entidad = "administrador"
    titulo_formulario = "Datos del administrador"
    columnas = (("id", "ID", 40), ("nombre", "Nombre", 180), ("correo", "Correo", 200),
                ("area", "Área", 150), ("permisos", "Permisos", 330), ("estado", "Estado", 65))

    def definir_campos(self):
        # [DATOS] Herencia en uso. Reutiliza los campos de PestanaEmpleados y añade Área de
        # administración.
        return super().definir_campos() + (("Área de administración", "texto", None),)

    def crear_extras(self, marco, fila):
        caja = ttk.LabelFrame(marco, text="Permisos", padding=6)
        caja.grid(row=fila, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        # [DATOS] Cada BooleanVar controla una casilla. Al seleccionar una fila se cargan los
        # permisos leídos por Administrador.__leer_permisos().
        self.permisos = {}
        for indice, permiso in enumerate(PERMISOS_DISPONIBLES):
            variable = tk.BooleanVar(value=False)
            ttk.Checkbutton(caja, text=permiso, variable=variable).grid(
                row=indice // 2, column=indice % 2, sticky="w", padx=4, pady=1)
            self.permisos[permiso] = variable
        return fila + 1

    def permisos_marcados(self):
        return [permiso for permiso, variable in self.permisos.items() if variable.get()]

    def obtener_objetos(self):
        # [DATOS] Origen de self.lista. SQL_SELECT_ADMIN y __leer_permisos() viven en
        # clases/modelo.py.
        return Administrador.buscar_todos()

    # [DATOS] El área y los permisos del objeto Administrador se convierten en columnas de
    # self.tabla.
    def valores_fila(self, administrador):
        return (administrador.obtener_id(), administrador.obtener_nombre(),
                administrador.obtener_correo(), administrador.obtener_area(),
                ", ".join(administrador.obtener_permisos()),
                texto_estado(administrador.esta_activo()))

    def datos_formulario(self, administrador):
        datos = super().datos_formulario(administrador)
        datos["Área de administración"] = administrador.obtener_area()
        for permiso, variable in self.permisos.items():
            variable.set(administrador.tiene_permiso(permiso))
        return datos

    def crear_objeto(self, datos):
        administrador = Administrador(
            None, datos["Nombre completo"], datos["Dirección"], datos["Teléfono"],
            datos["Correo electrónico"], datos["Fecha de inicio (DD-MM-AAAA)"], datos["Salario"],
            datos["Área de administración"], self.permisos_marcados())
        self.aplicar_estado_y_departamento(administrador, datos)
        return administrador

    def modificar_objeto(self, administrador, datos):
        super().modificar_objeto(administrador, datos)
        administrador.modificar_area(datos["Área de administración"])
        administrador.modificar_permisos(self.permisos_marcados())

    def limpiar(self):
        super().limpiar()
        for variable in getattr(self, "permisos", {}).values():
            variable.set(False)


# [DIAGRAMA] Clase PestanaDepartamentos. Hereda de PestanaCRUD. Usa Departamento y sus Empleado
# relacionados.
class PestanaDepartamentos(PestanaCRUD):
    entidad = "departamento"
    titulo_formulario = "Datos del departamento"
    columnas = (("id", "ID", 40), ("nombre", "Nombre", 230), ("gerente", "Gerente", 220),
                ("cantidad", "N° de empleados", 110), ("estado", "Estado", 80))
    campos = (("Nombre", "texto", None), ("Estado", "opciones", ESTADOS),
              ("Gerente", "seleccion", (lambda: [], True)))

    def crear_extras(self, marco, fila):
        ttk.Label(marco, text="El gerente se elige entre los empleados activos\n"
                              "del departamento seleccionado.",
                  justify="left").grid(row=fila, column=0, columnspan=2, sticky="w", pady=(6, 0))
        return fila + 1

    def obtener_objetos(self):
        # [DATOS] Origen de self.lista. Departamento.buscar_todos() consulta DEPARTAMENTO y enlaza
        # los empleados del modelo.
        return Departamento.buscar_todos()

    def valores_fila(self, departamento):
        # [DATOS] El gerente y el número de empleados se muestran en self.tabla mediante los objetos
        # cargados por el modelo.
        gerente = departamento.obtener_gerente()
        return (departamento.obtener_id(), departamento.obtener_nombre(),
                gerente.obtener_nombre() if gerente else "Sin gerente",
                len(departamento.listar_empleados()), texto_estado(departamento.esta_activo()))

    def datos_formulario(self, departamento):
        # [DATOS] Al seleccionar una fila, sus integrantes activos alimentan el selector Gerente.
        activos = [e for e in departamento.listar_empleados() if e.esta_activo()]
        self.llenar_seleccion("Gerente", activos, True)
        return {"Nombre": departamento.obtener_nombre(),
                "Estado": texto_estado(departamento.esta_activo()),
                "Gerente": departamento.obtener_gerente()}

    def limpiar(self):
        self.llenar_seleccion("Gerente", [], True)
        super().limpiar()

    def aplicar_gerente(self, departamento, gerente):
        if gerente is None:
            departamento.quitar_gerente()
        elif not self.administrador().asignar_gerente(gerente, departamento):
            raise ErrorValidacion("El gerente debe ser un empleado activo de este mismo "
                                  "departamento, y el departamento debe estar activo.", "Gerente")

    def crear_objeto(self, datos):
        departamento = self.administrador().crear_departamento(None, datos["Nombre"])
        if datos["Gerente"] is not None:
            raise ErrorValidacion("Guarde primero el departamento y asígnele empleados; "
                                  "después podrá elegir su gerente.", "Gerente")
        if datos["Estado"] == "Inactivo":
            self.administrador().desactivar_departamento(departamento)
        return departamento

    def modificar_objeto(self, departamento, datos):
        departamento.actualizar_nombre(datos["Nombre"])
        departamento.activar()
        self.aplicar_gerente(departamento, datos["Gerente"])
        if datos["Estado"] == "Inactivo":
            self.administrador().desactivar_departamento(departamento)


# [DIAGRAMA] Clase PestanaProyectos. Hereda de PestanaCRUD. Usa Proyecto y Empleado para las
# asignaciones.
class PestanaProyectos(PestanaCRUD):
    entidad = "proyecto"
    titulo_formulario = "Datos del proyecto"
    columnas = (("id", "ID", 40), ("nombre", "Nombre", 235), ("inicio", "Inicio", 85),
                ("estado", "Estado", 85), ("asignados", "Asignados", 75),
                ("descripcion", "Descripción", 330))
    campos = (("Nombre", "texto", None), ("Descripción", "texto", None),
              ("Fecha de inicio (DD-MM-AAAA)", "texto", None),
              ("Estado", "opciones", ("Activo", "Inactivo", "Suspendido")))

    def crear_extras(self, marco, fila):
        # Panel para asignar empleados al proyecto seleccionado en la tabla.
        caja = ttk.LabelFrame(marco, text="Empleados asignados al proyecto seleccionado",
                              padding=6)
        caja.grid(row=fila + 1, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        caja.columnconfigure(0, weight=1)
        self.lista_asignados = tk.Listbox(caja, height=7, activestyle="none")
        self.lista_asignados.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.combo_empleado = ttk.Combobox(caja, state="readonly", width=29)
        self.combo_empleado.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        botones = ttk.Frame(caja)
        botones.grid(row=2, column=0, columnspan=2, sticky="e", pady=(6, 0))
        ttk.Button(botones, text="Asignar", command=self.asignar).pack(side="left", padx=3)
        ttk.Button(botones, text="Quitar seleccionado", command=self.quitar).pack(side="left")
        self.asignados = []
        self.empleados_activos = {}
        return fila

    def obtener_objetos(self):
        activos = Empleado.buscar_activos()
        # [DATOS] Empleado.buscar_activos() de clases/modelo.py aporta los nombres del desplegable
        # self.combo_empleado.
        self.empleados_activos = {str(e): e for e in activos}
        self.combo_empleado.configure(values=list(self.empleados_activos))
        # [DATOS] Origen de self.lista. Proyecto.buscar_todos() consulta PROYECTO y trae
        # asignaciones mediante __cargar_asignaciones().
        return Proyecto.buscar_todos()

    # [DATOS] Construye la fila de proyectos, incluido el número de empleados asignados al proyecto.
    def valores_fila(self, proyecto):
        return (proyecto.obtener_id(), proyecto.obtener_nombre(),
                val.formato_fecha(proyecto.obtener_fecha_inicio()),
                proyecto.obtener_estado().capitalize(), len(proyecto.listar_empleados()),
                proyecto.obtener_descripcion())

    def datos_formulario(self, proyecto):
        self.mostrar_asignados(proyecto)
        return {"Nombre": proyecto.obtener_nombre(),
                "Descripción": proyecto.obtener_descripcion(),
                "Fecha de inicio (DD-MM-AAAA)": val.formato_fecha(proyecto.obtener_fecha_inicio()),
                "Estado": proyecto.obtener_estado().capitalize()}

    def mostrar_asignados(self, proyecto):
        # [DATOS] self.lista_asignados muestra los empleados de self.asignados. Se cargan mediante
        # el JOIN de Proyecto.__cargar_asignaciones().
        self.asignados = proyecto.listar_empleados() if proyecto else []
        self.lista_asignados.delete(0, tk.END)
        for empleado in self.asignados:
            self.lista_asignados.insert(tk.END, str(empleado))

    def limpiar(self):
        super().limpiar()
        self.entradas["Estado"].set("Activo")
        self.mostrar_asignados(None)

    def crear_objeto(self, datos):
        proyecto = self.administrador().crear_proyecto(None, datos["Nombre"],
                                                       datos["Descripción"],
                                                       datos["Fecha de inicio (DD-MM-AAAA)"])
        proyecto.actualizar_datos(datos["Nombre"], datos["Descripción"], datos["Estado"])
        return proyecto

    def modificar_objeto(self, proyecto, datos):
        proyecto.actualizar_datos(datos["Nombre"], datos["Descripción"], datos["Estado"])
        proyecto.modificar_fecha_inicio(datos["Fecha de inicio (DD-MM-AAAA)"])

    def asignar(self):
        proyecto = self.objeto_seleccionado()
        if proyecto is None:
            return
        empleado = self.empleados_activos.get(self.combo_empleado.get())
        try:
            if empleado is None:
                raise ErrorValidacion("Seleccione el empleado que desea asignar.")
            if not self.administrador().asignar_empleado_proyecto(empleado, proyecto):
                if not proyecto.esta_activo():
                    raise ErrorValidacion("Solo se pueden asignar empleados a proyectos activos.")
                raise ErrorValidacion("El empleado ya está asignado a este proyecto.")
            # [DATOS] Proyecto.guardar_asignacion() guarda el vínculo en EMPLEADO_PROYECTO.
            proyecto.guardar_asignacion(empleado)
        except Exception as error:
            mostrar_error(self, error)
            return
        self.cargar()
        self.seleccionar_por_id(proyecto.obtener_id())

    def quitar(self):
        proyecto = self.objeto_seleccionado()
        if proyecto is None:
            return
        indices = self.lista_asignados.curselection()
        if not indices:
            messagebox.showwarning("Sin selección", "Seleccione en la lista el empleado que "
                                   "desea quitar.", parent=self)
            return
        empleado = self.asignados[indices[0]]
        try:
            self.administrador().desasignar_empleado_proyecto(empleado, proyecto)
            proyecto.eliminar_asignacion(empleado)
        except Exception as error:
            mostrar_error(self, error)
        self.cargar()
        self.seleccionar_por_id(proyecto.obtener_id())


# [DIAGRAMA] Clase PestanaRegistros. Hereda de PestanaCRUD. Usa RegistroTiempo, Empleado y Proyecto.
class PestanaRegistros(PestanaCRUD):
    """Registro de horas. Con empleado_fijo, el usuario solo ve y registra sus horas."""

    entidad = "registro de horas"
    titulo_formulario = "Registro de horas trabajadas"
    columnas = (("id", "ID", 40), ("fecha", "Fecha", 80), ("empleado", "Empleado", 175),
                ("proyecto", "Proyecto", 220), ("horas", "Horas", 55),
                ("tarea", "Tarea realizada", 300))

    def __init__(self, cuaderno, app, empleado_fijo=None):
        self.empleado_fijo = empleado_fijo
        if empleado_fijo is not None:
            empleados = lambda: [empleado_fijo]
            # [DATOS] En «Mis horas», el empleado se fija desde MarcoPrincipal y el selector usa
            # Proyecto.buscar_por_empleado() para sus proyectos activos.
            proyectos = lambda: [p for p in Proyecto.buscar_por_empleado(empleado_fijo.obtener_id())
                                 if p.esta_activo()]
        else:
            empleados = Empleado.buscar_activos
            proyectos = lambda: [p for p in Proyecto.buscar_todos() if p.esta_activo()]
        self.campos = (("Fecha (DD-MM-AAAA)", "texto", None), ("Cantidad de horas", "texto", None),
                       ("Descripción de la tarea", "texto", None),
                       ("Empleado", "seleccion", (empleados, False)),
                       ("Proyecto", "seleccion", (proyectos, False)))
        super().__init__(cuaderno, app)
        if empleado_fijo is not None:
            self.entradas["Empleado"].configure(state="disabled")

    # [DATOS] Origen de self.lista de horas. RegistroTiempo filtra por empleado fijo o devuelve
    # todos los registros en clases/modelo.py.
    def obtener_objetos(self):
        if self.empleado_fijo is not None:
            return RegistroTiempo.buscar_por_empleado(self.empleado_fijo.obtener_id())
        return RegistroTiempo.buscar_todos()

    # [DATOS] Formatea la fecha, los nombres del empleado y proyecto, las horas y la tarea. Los JOIN
    # de RegistroTiempo aportan los nombres.
    def valores_fila(self, registro):
        return (registro.obtener_id(), val.formato_fecha(registro.obtener_fecha()),
                registro.obtener_empleado().obtener_nombre(),
                registro.obtener_proyecto().obtener_nombre(),
                str(registro.obtener_horas()).replace(".", ","), registro.obtener_descripcion())

    def datos_formulario(self, registro):
        return {"Fecha (DD-MM-AAAA)": val.formato_fecha(registro.obtener_fecha()),
                "Cantidad de horas": str(registro.obtener_horas()).replace(".", ","),
                "Descripción de la tarea": registro.obtener_descripcion(),
                "Empleado": registro.obtener_empleado(),
                "Proyecto": registro.obtener_proyecto()}

    def limpiar(self):
        super().limpiar()
        self.entradas["Fecha (DD-MM-AAAA)"].insert(0, val.formato_fecha(date.today()))

    def crear_objeto(self, datos):
        empleado = datos["Empleado"]
        if empleado is None:
            raise ErrorValidacion("Seleccione el empleado.", "Empleado")
        if datos["Proyecto"] is None:
            raise ErrorValidacion("Seleccione el proyecto.", "Proyecto")
        empleado.cargar_proyectos()
        # Método del UML: el empleado registra su tiempo en uno de sus proyectos.
        # [DATOS] Empleado.registrar_tiempo() crea el RegistroTiempo después de comprobar el vínculo
        # con Proyecto.
        return empleado.registrar_tiempo(None, datos["Proyecto"], datos["Fecha (DD-MM-AAAA)"],
                                         datos["Cantidad de horas"],
                                         datos["Descripción de la tarea"])

    def modificar_objeto(self, registro, datos):
        registro.actualizar_registro(datos["Fecha (DD-MM-AAAA)"], datos["Cantidad de horas"],
                                     datos["Descripción de la tarea"])
        if self.empleado_fijo is None:
            registro.modificar_empleado(datos["Empleado"])
        registro.modificar_proyecto(datos["Proyecto"])


# [DIAGRAMA] Clase PestanaUsuarios. Hereda de PestanaCRUD. Usa Usuario y el Empleado asociado.
class PestanaUsuarios(PestanaCRUD):
    entidad = "usuario"
    titulo_formulario = "Cuenta de usuario"
    columnas = (("id", "ID", 40), ("usuario", "Usuario", 140), ("empleado", "Empleado", 230),
                ("rol", "Rol", 120), ("estado", "Estado del empleado", 130))
    # [DATOS] El desplegable Empleado usa Empleado.buscar_sin_usuario() de clases/modelo.py. Oracle
    # filtra las cuentas existentes.
    campos = (("Empleado", "seleccion", (Empleado.buscar_sin_usuario, False)),
              ("Nombre de usuario", "texto", None), ("Contraseña", "clave", None),
              ("Repetir contraseña", "clave", None))

    def actualizar_selecciones(self):
        super().actualizar_selecciones()
        self.entradas["Empleado"].set("")

    def limpiar(self):
        super().limpiar()
        self.entradas["Empleado"].set("")

    def crear_extras(self, marco, fila):
        ttk.Label(marco, text="Contraseña: mínimo 8 caracteres, con letras y números.\n"
                              "Al modificar, deje la contraseña en blanco para mantenerla.",
                  justify="left").grid(row=fila, column=0, columnspan=2, sticky="w", pady=(6, 0))
        return fila + 1

    def obtener_objetos(self):
        # [DATOS] Origen de self.lista. Usuario.buscar_todos() consulta USUARIO y reconstruye la
        # relación con Empleado o Administrador.
        return Usuario.buscar_todos()

    # [DATOS] self.tabla muestra el nombre de cuenta, el empleado, su rol y estado. El modelo
    # obtiene el rol a partir del tipo de empleado.
    def valores_fila(self, usuario):
        return (usuario.obtener_id(), usuario.obtener_nombre_usuario(),
                usuario.obtener_empleado().obtener_nombre(), usuario.obtener_rol(),
                texto_estado(usuario.obtener_empleado().esta_activo()))

    def datos_formulario(self, usuario):
        return {"Empleado": usuario.obtener_empleado(),
                "Nombre de usuario": usuario.obtener_nombre_usuario(),
                "Contraseña": "", "Repetir contraseña": ""}

    @staticmethod
    def comprobar_repeticion(datos):
        if datos["Contraseña"] != datos["Repetir contraseña"]:
            raise ErrorValidacion("Las contraseñas no coinciden.", "Repetir contraseña")

    def crear_objeto(self, datos):
        self.comprobar_repeticion(datos)
        return Usuario(None, datos["Nombre de usuario"],
                       Usuario.generar_hash(datos["Contraseña"]), datos["Empleado"])

    def modificar_objeto(self, usuario, datos):
        if datos["Empleado"] != usuario.obtener_empleado():
            raise ErrorValidacion("No se puede cambiar el empleado de una cuenta. Elimínela y "
                                  "cree una nueva.", "Empleado")
        usuario.modificar_nombre_usuario(datos["Nombre de usuario"])
        if datos["Contraseña"]:
            self.comprobar_repeticion(datos)
            usuario.restablecer_contrasena(datos["Contraseña"])

    def antes_de_eliminar(self, usuario):
        if usuario.obtener_id() == self.app.usuario.obtener_id():
            raise ErrorValidacion("No puede eliminar la cuenta con la que inició sesión.")
