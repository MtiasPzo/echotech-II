"""Modelo de clases del sistema de gestión de empleados de EcoTech Solutions.

Contiene las siete clases del diagrama UML: Empleado, Administrador,
Departamento, Proyecto, RegistroTiempo, Informe y Usuario.

Decisiones principales:
- Encapsulamiento: los atributos son privados (__atributo) y solo se leen con
  métodos obtener_* y se cambian con métodos modificar_*, que validan el dato.
- Las relaciones entre objetos se enlazan con métodos de uso interno del módulo
  (prefijo _ ), en vez de entrar a los atributos privados de otra clase.
- Persistencia: cada clase tiene sus consultas SQL y sus métodos para
  guardar, actualizar, eliminar y buscar. ActiveRecord aporta una ayuda común.
- Administrador hereda de Empleado y reutiliza su código con super().
"""

from __future__ import annotations   # permite anotar con clases definidas más abajo

import csv
import hashlib
import hmac
import secrets
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from clases import validaciones as val
from base_de_datos.conexion import ActiveRecord, Conexion
from clases.excepciones import (ErrorAutenticacion, ErrorEcoTech, ErrorIntegridad,
                         ErrorPermiso, ErrorValidacion)

PERMISOS_DISPONIBLES = (
    "gestionar_empleados",
    "gestionar_departamentos",
    "gestionar_proyectos",
    "gestionar_usuarios",
    "generar_informes",
)
ESTADOS_PROYECTO = ("activo", "inactivo", "suspendido")
TIPOS_INFORME = ("Horas por empleado", "Horas por proyecto")
FORMATOS_INFORME = ("csv", "txt")
ITERACIONES_HASH = 600_000   # recomendación actual de OWASP para PBKDF2-SHA256

# Columnas de EMPLEADO en el orden que espera Empleado._desde_fila().
COLUMNAS_EMPLEADO = ("E.ID_EMPLEADO, E.NOMBRE, E.DIRECCION, E.TELEFONO, "
                     "E.CORREO_ELECTRONICO, E.FECHA_INICIO, E.SALARIO, E.ACTIVO")
COLUMNAS_PROYECTO = "P.ID_PROYECTO, P.NOMBRE, P.DESCRIPCION, P.FECHA_INICIO, P.ESTADO"


# =============================================================================
# 1. Empleado
# =============================================================================
# [DIAGRAMA] Clase Empleado. Hereda de ActiveRecord, definido en base_de_datos/conexion.py.
class Empleado(ActiveRecord):
    """Persona que trabaja en la empresa y puede participar en proyectos."""

    # [DATOS] SELECT y LEFT JOIN con DEPARTAMENTO. buscar_todos() entrega empleados a
    # PestanaEmpleados en pantallas/ui_crud.py.
    SQL_SELECT = (f"SELECT {COLUMNAS_EMPLEADO}, D.ID_DEPARTAMENTO, D.NOMBRE, D.ACTIVO "
                  "FROM EMPLEADO E "
                  "LEFT JOIN DEPARTAMENTO D ON D.ID_DEPARTAMENTO = E.ID_DEPARTAMENTO")
    # [DATOS] INSERT usado por guardar() cuando PestanaCRUD activa «Guardar nuevo» en
    # pantallas/ui_crud.py.
    SQL_INSERTAR = ("INSERT INTO EMPLEADO (NOMBRE, DIRECCION, TELEFONO, CORREO_ELECTRONICO, "
                    "FECHA_INICIO, SALARIO, ACTIVO, ID_DEPARTAMENTO) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
    # [DATOS] UPDATE de Empleado.actualizar(). Incluye la FK ID_DEPARTAMENTO, que puede ser nula.
    SQL_ACTUALIZAR = ("UPDATE EMPLEADO SET NOMBRE = ?, DIRECCION = ?, TELEFONO = ?, "
                      "CORREO_ELECTRONICO = ?, FECHA_INICIO = ?, SALARIO = ?, ACTIVO = ?, "
                      "ID_DEPARTAMENTO = ? WHERE ID_EMPLEADO = ?")

    def __init__(self, id_empleado, nombre, direccion, telefono,
                 correo_electronico, fecha_inicio, salario, activo=True,
                 validar_nombre=True):
        """Crea al empleado validando cada dato con sus métodos modificar_*."""
        self.__id_empleado = id_empleado
        # Los datos históricos pueden no cumplir una regla añadida después.
        # Las altas y ediciones siguen usando modificar_nombre().
        if validar_nombre:
            self.modificar_nombre(nombre)
        else:
            self.__nombre = nombre
        self.modificar_direccion(direccion)
        self.modificar_telefono(telefono)
        self.modificar_correo(correo_electronico)
        self.modificar_fecha_inicio(fecha_inicio)
        self.modificar_salario( salario)
        self.__activo = bool(activo)
        # [DATOS] Asociaciones en memoria con Departamento, Proyecto, RegistroTiempo y Usuario. Los
        # métodos de enlace asignan estas referencias.
        self.__departamento = None
        self.__proyectos = []
        self.__registros = []
        self.__usuario = None

    # ----------------------------------------------------------- getters
    def obtener_id(self):
        return self.__id_empleado

    def obtener_nombre(self):
        return self.__nombre

    def obtener_direccion(self):
        return self.__direccion

    def obtener_telefono(self):
        return self.__telefono

    def obtener_correo(self):
        return self.__correo_electronico

    def obtener_fecha_inicio(self):
        return self.__fecha_inicio

    def obtener_salario(self):
        return self.__salario

    def esta_activo(self):
        return self.__activo

    def obtener_departamento(self):
        return self.__departamento

    def obtener_usuario(self):
        return self.__usuario

    def obtener_registros(self):
        """Copia de la lista, para que no se modifique desde afuera."""
        return self.__registros.copy()

    # ----------------------------------------------------------- setters
    def modificar_nombre(self, nombre):
        self.__nombre = val.validar_nombre_persona(nombre)

    def modificar_direccion(self, direccion):
        self.__direccion = val.texto_obligatorio(direccion, "Dirección", minimo=5, maximo=250)

    def modificar_telefono(self, telefono):
        self.__telefono = val.validar_telefono(telefono)

    def modificar_correo(self, correo):
        self.__correo_electronico = val.validar_correo(correo)

    def modificar_fecha_inicio(self, fecha):
        self.__fecha_inicio = val.validar_fecha(fecha, "Fecha de inicio", permitir_futura=False)

    def modificar_salario(self, salario):
        self.__salario = val.validar_salario(salario)

    def activar(self):
        self.__activo = True

    def desactivar(self):
        self.__activo = False

    def quitar_departamento(self):
        """Deja al empleado sin departamento (y sin ser gerente de él)."""
        if self.__departamento is not None:
            self.__departamento.remover_empleado(self)

    # ------------------------------------------------- métodos del diagrama UML
    def actualizar_datos(self, direccion, telefono, correo):
        """Reemplaza los datos de contacto. Valida todo antes de cambiar nada."""
        direccion = val.texto_obligatorio(direccion, "Dirección", minimo=5, maximo=250)
        telefono = val.validar_telefono(telefono)
        correo = val.validar_correo(correo)
        self.__direccion = direccion
        self.__telefono = telefono
        self.__correo_electronico = correo
        return True

    def consultar_proyectos(self):
        """Devuelve una copia de los proyectos para evitar cambios externos."""
        return self.__proyectos.copy()

    # [DATOS] PestanaRegistros.crear_objeto() llama este método. Comprueba la asignación y crea
    # RegistroTiempo para este empleado y proyecto.
    def registrar_tiempo(self, id_registro, proyecto, fecha, horas, descripcion):
        """Crea un registro de horas si el empleado pertenece al proyecto."""
        if proyecto not in self.__proyectos:
            raise ErrorValidacion("El empleado no está asignado a ese proyecto.", "Proyecto")
        registro = RegistroTiempo(id_registro, fecha, horas, descripcion, self, proyecto)
        self.__registros.append(registro)
        return registro

    # ------------------------------------- enlaces internos entre clases
    # Los usan Departamento, Proyecto y Usuario para mantener la relación en
    # ambos sentidos sin tocar los atributos privados de Empleado.
    # [DATOS] Departamento._incorporar_empleado() enlaza el objeto Departamento con este Empleado.
    def _vincular_departamento(self, departamento):
        self.__departamento = departamento

    def _vincular_proyecto(self, proyecto):
        if proyecto not in self.__proyectos:
            self.__proyectos.append(proyecto)

    def _desvincular_proyecto(self, proyecto):
        if proyecto in self.__proyectos:
            self.__proyectos.remove(proyecto)

    def _vincular_usuario(self, usuario):
        self.__usuario = usuario

    def _asignar_id(self, id_empleado):
        """Lo usa Administrador: desde la subclase no se puede escribir __id_empleado."""
        self.__id_empleado = id_empleado

    def _valores_empleado(self):
        """Datos en el orden de las columnas de SQL_INSERTAR (se reutiliza en Administrador)."""
        departamento = self.__departamento.obtener_id() if self.__departamento else None
        return (self.__nombre, self.__direccion, self.__telefono, self.__correo_electronico,
                self.__fecha_inicio, self.__salario, 1 if self.__activo else 0, departamento)

    # ------------------------------------------------------- persistencia
    # [DATOS] Envía SQL_INSERTAR a Transaccion.insertar(), lee el ID de SEQ_EMPLEADO y lo deja
    # disponible para el mensaje «Guardado».
    def _insertar_empleado(self, transaccion):
        nuevo_id = transaccion.insertar(self.SQL_INSERTAR, self._valores_empleado(), "SEQ_EMPLEADO")
        self._asignar_id(nuevo_id)

    def _actualizar_empleado(self, transaccion):
        filas = transaccion.ejecutar(self.SQL_ACTUALIZAR,
                                     self._valores_empleado() + (self.__id_empleado,))
        if filas == 0:
            raise ErrorValidacion("El empleado ya no existe en la base de datos.")
        # Si cambió de departamento o quedó inactivo, deja de ser gerente del anterior.
        if self.__departamento is None or not self.__activo:
            transaccion.ejecutar("UPDATE DEPARTAMENTO SET ID_GERENTE = NULL "
                                 "WHERE ID_GERENTE = ?", (self.__id_empleado,))
        else:
            transaccion.ejecutar("UPDATE DEPARTAMENTO SET ID_GERENTE = NULL "
                                 "WHERE ID_GERENTE = ? AND ID_DEPARTAMENTO <> ?",
                                 (self.__id_empleado, self.__departamento.obtener_id()))

    def _mensaje_duplicado(self, error):
        if "duplicado" in str(error):
            return ErrorIntegridad("Ya existe un empleado con el correo "
                                   f"{self.__correo_electronico}.")
        return error

    # [DATOS] PestanaCRUD.guardar() llega aquí para un empleado nuevo. El bloque with confirma o
    # revierte en Transaccion.__exit__().
    def guardar(self):
        try:
            with Conexion().transaccion() as transaccion:
                self._insertar_empleado(transaccion)
        except ErrorEcoTech as error:
            self._asignar_id(None)      # el INSERT se deshizo con rollback
            raise self._mensaje_duplicado(error) from error

    def actualizar(self):
        self._exigir_id(self.__id_empleado, "empleado")
        try:
            with Conexion().transaccion() as transaccion:
                self._actualizar_empleado(transaccion)
        except ErrorIntegridad as error:
            raise self._mensaje_duplicado(error) from error

    def eliminar(self):
        self._exigir_id(self.__id_empleado, "empleado")
        try:
            Conexion().ejecutar("DELETE FROM EMPLEADO WHERE ID_EMPLEADO = ?",
                                (self.__id_empleado,))
        except ErrorIntegridad as error:
            raise ErrorIntegridad(
                "No se puede eliminar al empleado porque tiene horas registradas o "
                "informes asociados. Puede dejarlo en estado Inactivo.") from error
        self.quitar_departamento()

    # [DATOS] Convierte la fila SQL en Empleado. Si el LEFT JOIN trae departamento, crea ese objeto
    # y lo vincula.
    @classmethod
    def _desde_fila(cls, fila):
        """Construye un Empleado desde una fila con las columnas de COLUMNAS_EMPLEADO."""
        empleado = Empleado(fila[0], fila[1], fila[2], fila[3], fila[4], fila[5],
                            fila[6], fila[7], validar_nombre=False)
        if len(fila) >= 11 and fila[8] is not None:
            Departamento(fila[8], fila[9], fila[10])._incorporar_empleado(empleado)
        return empleado

    @classmethod
    def buscar_por_id(cls, id_empleado):
        fila = Conexion().consultar_uno(cls.SQL_SELECT + " WHERE E.ID_EMPLEADO = ?",
                                        (id_empleado,))
        return Empleado._desde_fila(fila) if fila else None

    # [DATOS] La lista devuelta se convierte en self.lista en PestanaEmpleados.
    # Departamento.buscar_todos() también la usa para reunir miembros.
    @classmethod
    def buscar_todos(cls):
        filas = Conexion().consultar(cls.SQL_SELECT + " ORDER BY E.NOMBRE")
        return [Empleado._desde_fila(fila) for fila in filas]

    @classmethod
    def buscar_por_nombre(cls, texto):
        """Búsqueda parcial por nombre. El texto viaja como parámetro, no dentro del SQL."""
        filas = Conexion().consultar(cls.SQL_SELECT + " WHERE UPPER(E.NOMBRE) LIKE UPPER(?) "
                                     "ORDER BY E.NOMBRE", (f"%{texto.strip()}%",))
        return [Empleado._desde_fila(fila) for fila in filas]

    @classmethod
    def buscar_por_departamento(cls, id_departamento):
        filas = Conexion().consultar(cls.SQL_SELECT + " WHERE E.ID_DEPARTAMENTO = ? "
                                     "ORDER BY E.NOMBRE", (id_departamento,))
        return [Empleado._desde_fila(fila) for fila in filas]

    # [DATOS] Su SELECT aporta los empleados del desplegable self.combo_empleado de Proyectos y el
    # selector Empleado de Registro de horas.
    @classmethod
    def buscar_activos(cls):
        filas = Conexion().consultar(cls.SQL_SELECT + " WHERE E.ACTIVO = 1 ORDER BY E.NOMBRE")
        return [Empleado._desde_fila(fila) for fila in filas]

    # [DATOS] NOT EXISTS devuelve empleados sin cuenta. PestanaUsuarios lo muestra en el desplegable
    # Empleado de pantallas/ui_crud.py.
    @classmethod
    def buscar_sin_usuario(cls):
        """Empleados que todavía no tienen cuenta (para crear usuarios)."""
        filas = Conexion().consultar(
            cls.SQL_SELECT + " WHERE NOT EXISTS (SELECT 1 FROM USUARIO U "
            "WHERE U.ID_EMPLEADO = E.ID_EMPLEADO) ORDER BY E.NOMBRE")
        return [Empleado._desde_fila(fila) for fila in filas]

    def cargar_proyectos(self):
        """Lee desde la BD los proyectos del empleado y los enlaza en memoria."""
        for proyecto in Proyecto.buscar_por_empleado(self.__id_empleado):
            proyecto._incorporar_empleado(self)
        return self.consultar_proyectos()

    # ------------------------------------------------------------- otros
    def __eq__(self, otro):
        """Dos objetos son el mismo empleado si tienen el mismo ID."""
        if not isinstance(otro, Empleado):
            return NotImplemented
        if self.__id_empleado is None or otro.obtener_id() is None:
            return self is otro
        return self.__id_empleado == otro.obtener_id()

    __hash__ = None     # objetos modificables: no se usan como clave de diccionario

    def __str__(self):
        return f"{self.__id_empleado} - {self.__nombre}"


# =============================================================================
# 2. Administrador (hereda de Empleado)
# =============================================================================
# [DIAGRAMA] Clase Administrador. Hereda de Empleado. Su perfil y permisos usan tablas asociadas a
# EMPLEADO.
class Administrador(Empleado):
    """Empleado con permisos para administrar empleados, departamentos y proyectos."""

    # [DATOS] JOIN con ADMINISTRADOR por ID_EMPLEADO. Conserva los campos del empleado y agrega el
    # área que muestra PestanaAdministradores.
    SQL_SELECT_ADMIN = (f"SELECT {COLUMNAS_EMPLEADO}, D.ID_DEPARTAMENTO, D.NOMBRE, D.ACTIVO, "
                        "A.AREA_ADMINISTRACION FROM EMPLEADO E "
                        "JOIN ADMINISTRADOR A ON A.ID_EMPLEADO = E.ID_EMPLEADO "
                        "LEFT JOIN DEPARTAMENTO D ON D.ID_DEPARTAMENTO = E.ID_DEPARTAMENTO")

    def __init__(self, id_empleado, nombre, direccion, telefono, correo_electronico,
                 fecha_inicio, salario, area_administracion, permisos, activo=True,
                 validar_nombre=True):
        # super() llama al constructor de Empleado y reutiliza sus validaciones.
        # [DATOS] Herencia en uso. El constructor de Empleado valida y guarda los datos comunes
        # antes de añadir área y permisos.
        super().__init__(id_empleado, nombre, direccion, telefono,
                         correo_electronico, fecha_inicio, salario, activo, validar_nombre)
        self.modificar_area(area_administracion)
        self.modificar_permisos(permisos)
        self.__empleados = []

    def obtener_area(self):
        return self.__area_administracion

    def modificar_area(self, area):
        self.__area_administracion = val.texto_obligatorio(area, "Área de administración",
                                                           minimo=3, maximo=100)

    def obtener_permisos(self):
        """Entrega una copia de los permisos asignados al administrador."""
        return self.__permisos.copy()

    def modificar_permisos(self, permisos):
        permisos = list(dict.fromkeys(permisos))       # quita repetidos
        if not permisos:
            raise ErrorValidacion("Marque al menos un permiso para el administrador.", "Permisos")
        for permiso in permisos:
            if permiso not in PERMISOS_DISPONIBLES:
                raise ErrorValidacion(f"El permiso '{permiso}' no existe.", "Permisos")
        self.__permisos = permisos

    def tiene_permiso(self, permiso):
        return permiso in self.__permisos

    def __exigir_permiso(self, permiso):
        if not self.tiene_permiso(permiso):
            raise ErrorPermiso(f"{self.obtener_nombre()} no tiene el permiso '{permiso}'.")

    # ------------------------------------------------- métodos del diagrama UML
    # [DATOS] PestanaEmpleados.crear_objeto() llama aquí. Se comprueba el permiso y se conserva el
    # Empleado creado en la lista en memoria.
    def registrar_empleado(self, id_empleado, nombre, direccion, telefono,
                           correo, fecha_inicio, salario):
        """Crea un empleado y lo agrega a la lista del administrador."""
        self.__exigir_permiso("gestionar_empleados")
        empleado = Empleado(id_empleado, nombre, direccion, telefono,
                            correo, fecha_inicio, salario)
        self.__empleados.append(empleado)
        return empleado

    def crear_departamento(self, id_departamento, nombre):
        self.__exigir_permiso("gestionar_departamentos")
        return Departamento(id_departamento, nombre)

    def desactivar_departamento(self, departamento):
        """Antes se cambiaba departamento._Departamento__activo; ahora se usa su método."""
        self.__exigir_permiso("gestionar_departamentos")
        departamento.desactivar()
        return True

    def asignar_departamento(self, empleado, departamento):
        self.__exigir_permiso("gestionar_empleados")
        return departamento.agregar_empleado(empleado)

    def asignar_gerente(self, empleado, departamento):
        self.__exigir_permiso("gestionar_departamentos")
        return departamento.asignar_gerente(empleado)

    def crear_proyecto(self, id_proyecto, nombre, descripcion, fecha_inicio):
        self.__exigir_permiso("gestionar_proyectos")
        return Proyecto(id_proyecto, nombre, descripcion, fecha_inicio)

    def asignar_empleado_proyecto(self, empleado, proyecto):
        self.__exigir_permiso("gestionar_proyectos")
        return proyecto.agregar_empleado(empleado)

    def desasignar_empleado_proyecto(self, empleado, proyecto):
        self.__exigir_permiso("gestionar_proyectos")
        return proyecto.remover_empleado(empleado)

    # [DATOS] PestanaInformes.generar() recibe el Informe. Los registros proceden de
    # RegistroTiempo.buscar_por_periodo() y se resumen en Informe.generar().
    def generar_informe(self, id_informe, tipo, formato, desde, hasta, registros=None):
        """Crea un informe del período. Si no se entregan registros, los lee de la BD."""
        self.__exigir_permiso("generar_informes")
        informe = Informe(id_informe, tipo, formato, desde, hasta, self)
        if registros is None:
            registros = RegistroTiempo.buscar_por_periodo(informe.obtener_periodo_inicio(),
                                                          informe.obtener_periodo_fin())
        if informe.generar(registros):
            return informe
        return None

    # ------------------------------------------------------- persistencia
    # [DATOS] Persiste el perfil ADMINISTRADOR con el mismo ID de EMPLEADO dentro de la transacción.
    def __guardar_perfil(self, transaccion):
        transaccion.ejecutar("INSERT INTO ADMINISTRADOR (ID_EMPLEADO, AREA_ADMINISTRACION) "
                             "VALUES (?, ?)", (self.obtener_id(), self.__area_administracion))
        self.__guardar_permisos(transaccion)

    # [DATOS] Registra los permisos de las casillas de PestanaAdministradores en
    # ADMINISTRADOR_PERMISO.
    def __guardar_permisos(self, transaccion):
        for permiso in self.__permisos:
            transaccion.ejecutar("INSERT INTO ADMINISTRADOR_PERMISO (ID_EMPLEADO, PERMISO) "
                                 "VALUES (?, ?)", (self.obtener_id(), permiso))

    def guardar(self):
        """Polimorfismo: guarda EMPLEADO, ADMINISTRADOR y permisos en una transacción."""
        try:
            with Conexion().transaccion() as transaccion:
                self._insertar_empleado(transaccion)     # código heredado de Empleado
                self.__guardar_perfil(transaccion)
        except ErrorEcoTech as error:
            self._asignar_id(None)
            raise self._mensaje_duplicado(error) from error

    def actualizar(self):
        self._exigir_id(self.obtener_id(), "administrador")
        try:
            with Conexion().transaccion() as transaccion:
                self._actualizar_empleado(transaccion)
                transaccion.ejecutar("UPDATE ADMINISTRADOR SET AREA_ADMINISTRACION = ? "
                                     "WHERE ID_EMPLEADO = ?",
                                     (self.__area_administracion, self.obtener_id()))
                transaccion.ejecutar("DELETE FROM ADMINISTRADOR_PERMISO WHERE ID_EMPLEADO = ?",
                                     (self.obtener_id(),))
                self.__guardar_permisos(transaccion)
        except ErrorIntegridad as error:
            raise self._mensaje_duplicado(error) from error

    # eliminar() se hereda de Empleado: al borrar la fila de EMPLEADO, la base de
    # datos borra en cascada ADMINISTRADOR y ADMINISTRADOR_PERMISO.

    @staticmethod
    def __leer_permisos():
        permisos = {}
        for id_empleado, permiso in Conexion().consultar(
                "SELECT ID_EMPLEADO, PERMISO FROM ADMINISTRADOR_PERMISO ORDER BY PERMISO"):
            permisos.setdefault(id_empleado, []).append(permiso)
        return permisos

    @classmethod
    def _desde_fila(cls, fila, permisos=()):
        administrador = Administrador(fila[0], fila[1], fila[2], fila[3], fila[4], fila[5],
                                      fila[6], fila[11], list(permisos), fila[7],
                                      validar_nombre=False)
        if fila[8] is not None:
            Departamento(fila[8], fila[9], fila[10])._incorporar_empleado(administrador)
        return administrador

    @classmethod
    def buscar_por_id(cls, id_empleado):
        """Devuelve el Administrador, o None si ese empleado no es administrador."""
        fila = Conexion().consultar_uno(cls.SQL_SELECT_ADMIN + " WHERE E.ID_EMPLEADO = ?",
                                        (id_empleado,))
        if fila is None:
            return None
        return cls._desde_fila(fila, cls.__leer_permisos().get(fila[0], []))

    # [DATOS] Combina SQL_SELECT_ADMIN con __leer_permisos(). PestanaAdministradores usa área y
    # permisos en valores_fila() y en las casillas del formulario.
    @classmethod
    def buscar_todos(cls):
        permisos = cls.__leer_permisos()
        filas = Conexion().consultar(cls.SQL_SELECT_ADMIN + " ORDER BY E.NOMBRE")
        return [cls._desde_fila(fila, permisos.get(fila[0], [])) for fila in filas]

    def __str__(self):
        return f"{super().__str__()} (administrador)"


# =============================================================================
# 3. Departamento
# =============================================================================
# [DIAGRAMA] Clase Departamento. Hereda de ActiveRecord y reúne empleados con un gerente opcional.
class Departamento(ActiveRecord):
    """Grupo de empleados con un nombre, estado y un gerente opcional."""

    def __init__(self, id_departamento, nombre, activo=True):
        self.__id_departamento = id_departamento
        self.actualizar_nombre(nombre)
        self.__activo = bool(activo)
        self.__empleados = []
        self.__gerente = None

    def obtener_id(self):
        return self.__id_departamento

    def obtener_nombre(self):
        return self.__nombre

    def esta_activo(self):
        return self.__activo

    def obtener_gerente(self):
        return self.__gerente

    def activar(self):
        self.__activo = True

    def desactivar(self):
        self.__activo = False

    def quitar_gerente(self):
        self.__gerente = None

    # ------------------------------------------------- métodos del diagrama UML
    def actualizar_nombre(self, nuevo_nombre):
        self.__nombre = val.texto_obligatorio(nuevo_nombre, "Nombre del departamento",
                                              minimo=3, maximo=100)
        return True

    # [DATOS] La relación tiene dos lados en memoria. Se retira el departamento anterior antes de
    # incorporar al empleado en el actual.
    def agregar_empleado(self, empleado):
        """Agrega un empleado si el departamento está activo y aún no lo contiene."""
        if not self.__activo or empleado in self.__empleados:
            return False
        anterior = empleado.obtener_departamento()
        if anterior is not None:
            anterior.remover_empleado(empleado)
        self._incorporar_empleado(empleado)
        return True

    def remover_empleado(self, empleado):
        """Quita al empleado y, si era el gerente, el departamento queda sin gerente."""
        if empleado in self.__empleados:
            self.__empleados.remove(empleado)
            empleado._vincular_departamento(None)
            if self.__gerente == empleado:
                self.__gerente = None
            return True
        if empleado.obtener_departamento() == self:
            empleado._vincular_departamento(None)
            return True
        return False

    # [DATOS] El gerente es un empleado activo del departamento. PestanaDepartamentos obtiene ese
    # empleado con obtener_gerente().
    def asignar_gerente(self, nuevo_gerente):
        """Asigna como gerente a un integrante activo de un departamento activo."""
        if nuevo_gerente in self.__empleados and self.__activo and nuevo_gerente.esta_activo():
            self.__gerente = self.buscar_empleado(nuevo_gerente.obtener_id())
            return True
        return False

    def listar_empleados(self):
        return self.__empleados.copy()

    def buscar_empleado(self, id_empleado):
        """Busca un integrante por su ID; devuelve None si no existe."""
        for empleado in self.__empleados:
            if empleado.obtener_id() == id_empleado:
                return empleado
        return None

    # ------------------------------------------------- enlaces internos
    # [DATOS] Agrega el empleado a la lista interna y lo enlaza con
    # Empleado._vincular_departamento().
    def _incorporar_empleado(self, empleado):
        """Enlaza ambos objetos sin aplicar reglas (se usa al leer desde la BD)."""
        if empleado not in self.__empleados:
            self.__empleados.append(empleado)
        empleado._vincular_departamento(self)

    def _establecer_gerente(self, empleado):
        self.__gerente = empleado

    # ------------------------------------------------------- persistencia
    def __valores(self):
        gerente = self.__gerente.obtener_id() if self.__gerente else None
        return (self.__nombre, 1 if self.__activo else 0, gerente)

    # [DATOS] SELECT de EMPLEADO comprueba su ID_DEPARTAMENTO y ACTIVO antes de guardar el gerente
    # en Oracle.
    def __validar_gerente(self):
        """El gerente debe trabajar en este mismo departamento y estar activo."""
        if self.__gerente is None:
            return
        if self.__id_departamento is None:
            raise ErrorValidacion("Un departamento nuevo aún no tiene empleados. Guárdelo sin "
                                  "gerente, asígnele empleados y después elija el gerente.",
                                  "Gerente")
        fila = Conexion().consultar_uno("SELECT ID_DEPARTAMENTO, ACTIVO FROM EMPLEADO "
                                        "WHERE ID_EMPLEADO = ?", (self.__gerente.obtener_id(),))
        if fila is None or fila[0] != self.__id_departamento:
            raise ErrorValidacion("El gerente debe ser un empleado de este mismo departamento.",
                                  "Gerente")
        if not fila[1]:
            raise ErrorValidacion("El gerente debe ser un empleado activo.", "Gerente")

    def __mensaje_duplicado(self, error):
        if "duplicado" in str(error):
            return ErrorIntegridad(f"Ya existe un departamento llamado '{self.__nombre}'.")
        return error

    # [DATOS] INSERT en DEPARTAMENTO y obtención del ID por SEQ_DEPARTAMENTO. Se invoca al guardar
    # desde pantallas/ui_crud.py.
    def guardar(self):
        self.__validar_gerente()
        try:
            self.__id_departamento = Conexion().insertar(
                "INSERT INTO DEPARTAMENTO (NOMBRE, ACTIVO, ID_GERENTE) VALUES (?, ?, ?)",
                self.__valores(), "SEQ_DEPARTAMENTO")
        except ErrorIntegridad as error:
            raise self.__mensaje_duplicado(error) from error

    def actualizar(self):
        self._exigir_id(self.__id_departamento, "departamento")
        self.__validar_gerente()
        try:
            Conexion().ejecutar("UPDATE DEPARTAMENTO SET NOMBRE = ?, ACTIVO = ?, ID_GERENTE = ? "
                                "WHERE ID_DEPARTAMENTO = ?",
                                self.__valores() + (self.__id_departamento,))
        except ErrorIntegridad as error:
            raise self.__mensaje_duplicado(error) from error

    def eliminar(self):
        """Los empleados del departamento quedan sin departamento (ON DELETE SET NULL)."""
        self._exigir_id(self.__id_departamento, "departamento")
        Conexion().ejecutar("DELETE FROM DEPARTAMENTO WHERE ID_DEPARTAMENTO = ?",
                            (self.__id_departamento,))
        for empleado in self.listar_empleados():
            self.remover_empleado(empleado)

    @classmethod
    def buscar_por_id(cls, id_departamento):
        fila = Conexion().consultar_uno("SELECT ID_DEPARTAMENTO, NOMBRE, ACTIVO, ID_GERENTE "
                                        "FROM DEPARTAMENTO WHERE ID_DEPARTAMENTO = ?",
                                        (id_departamento,))
        if fila is None:
            return None
        departamento = cls(fila[0], fila[1], fila[2])
        for empleado in Empleado.buscar_por_departamento(fila[0]):
            departamento._incorporar_empleado(empleado)
        departamento._establecer_gerente(departamento.buscar_empleado(fila[3]))
        return departamento

    # [DATOS] SELECT de DEPARTAMENTO y lectura de empleados en Empleado.buscar_todos(). Alimenta la
    # tabla de Departamentos y el selector de Empleados en pantallas/ui_crud.py.
    @classmethod
    def buscar_todos(cls):
        """Lee los departamentos y reparte los empleados con solo dos consultas."""
        filas = Conexion().consultar("SELECT ID_DEPARTAMENTO, NOMBRE, ACTIVO, ID_GERENTE "
                                     "FROM DEPARTAMENTO ORDER BY NOMBRE")
        departamentos = {fila[0]: cls(fila[0], fila[1], fila[2]) for fila in filas}
        for empleado in Empleado.buscar_todos():
            actual = empleado.obtener_departamento()
            if actual is not None and actual.obtener_id() in departamentos:
                departamentos[actual.obtener_id()]._incorporar_empleado(empleado)
        for fila in filas:
            departamento = departamentos[fila[0]]
            departamento._establecer_gerente(departamento.buscar_empleado(fila[3]))
        return list(departamentos.values())

    def __eq__(self, otro):
        if not isinstance(otro, Departamento):
            return NotImplemented
        if self.__id_departamento is None or otro.obtener_id() is None:
            return self is otro
        return self.__id_departamento == otro.obtener_id()

    __hash__ = None

    def __str__(self):
        return f"{self.__id_departamento} - {self.__nombre}"


# =============================================================================
# 4. Proyecto
# =============================================================================
# [DIAGRAMA] Clase Proyecto. Hereda de ActiveRecord. Se relaciona con Empleado mediante
# EMPLEADO_PROYECTO.
class Proyecto(ActiveRecord):
    """Trabajo planificado al que se pueden asignar varios empleados."""

    def __init__(self, id_proyecto, nombre, descripcion, fecha_inicio, estado="activo"):
        self.__id_proyecto = id_proyecto
        self.__nombre = val.texto_obligatorio(nombre, "Nombre del proyecto", minimo=3, maximo=150)
        self.__descripcion = val.texto_obligatorio(descripcion, "Descripción",
                                                   minimo=10, maximo=1000)
        self.modificar_fecha_inicio(fecha_inicio)
        self.__estado = val.validar_opcion(estado, ESTADOS_PROYECTO, "Estado")
        self.__empleados = []

    def obtener_id(self):
        return self.__id_proyecto

    def obtener_nombre(self):
        return self.__nombre

    def obtener_descripcion(self):
        return self.__descripcion

    def obtener_fecha_inicio(self):
        return self.__fecha_inicio

    def obtener_estado(self):
        return self.__estado

    def modificar_fecha_inicio(self, fecha):
        self.__fecha_inicio = val.validar_fecha(fecha, "Fecha de inicio")

    # ------------------------------------------------- métodos del diagrama UML
    def actualizar_datos(self, nombre, descripcion, estado):
        """Actualiza nombre, descripción y estado. Valida todo antes de asignar."""
        nombre = val.texto_obligatorio(nombre, "Nombre del proyecto", minimo=3, maximo=150)
        descripcion = val.texto_obligatorio(descripcion, "Descripción", minimo=10, maximo=1000)
        estado = val.validar_opcion(estado, ESTADOS_PROYECTO, "Estado")
        self.__nombre, self.__descripcion, self.__estado = nombre, descripcion, estado
        return True

    # [DATOS] Enlaza el empleado y el proyecto en memoria. guardar_asignacion() escribe la pareja de
    # IDs en Oracle.
    def agregar_empleado(self, empleado):
        """Agrega un empleado activo a un proyecto activo y enlaza ambas listas."""
        if empleado in self.__empleados or not self.esta_activo() or not empleado.esta_activo():
            return False
        self._incorporar_empleado(empleado)
        return True

    def remover_empleado(self, empleado):
        if empleado in self.__empleados:
            self.__empleados.remove(empleado)
            empleado._desvincular_proyecto(self)
            return True
        return False

    def listar_empleados(self):
        return self.__empleados.copy()

    def esta_activo(self):
        return self.__estado == "activo"

    def _incorporar_empleado(self, empleado):
        if empleado not in self.__empleados:
            self.__empleados.append(empleado)
        empleado._vincular_proyecto(self)

    # ------------------------------------------------------- persistencia
    def __mensaje_duplicado(self, error):
        if "duplicado" in str(error):
            return ErrorIntegridad(f"Ya existe un proyecto llamado '{self.__nombre}'.")
        return error

    def guardar(self):
        try:
            self.__id_proyecto = Conexion().insertar(
                "INSERT INTO PROYECTO (NOMBRE, DESCRIPCION, FECHA_INICIO, ESTADO) "
                "VALUES (?, ?, ?, ?)",
                (self.__nombre, self.__descripcion, self.__fecha_inicio, self.__estado),
                "SEQ_PROYECTO")
        except ErrorIntegridad as error:
            raise self.__mensaje_duplicado(error) from error

    def actualizar(self):
        self._exigir_id(self.__id_proyecto, "proyecto")
        try:
            Conexion().ejecutar("UPDATE PROYECTO SET NOMBRE = ?, DESCRIPCION = ?, "
                                "FECHA_INICIO = ?, ESTADO = ? WHERE ID_PROYECTO = ?",
                                (self.__nombre, self.__descripcion, self.__fecha_inicio,
                                 self.__estado, self.__id_proyecto))
        except ErrorIntegridad as error:
            raise self.__mensaje_duplicado(error) from error

    def eliminar(self):
        self._exigir_id(self.__id_proyecto, "proyecto")
        try:
            Conexion().ejecutar("DELETE FROM PROYECTO WHERE ID_PROYECTO = ?",
                                (self.__id_proyecto,))
        except ErrorIntegridad as error:
            raise ErrorIntegridad("No se puede eliminar el proyecto porque tiene horas "
                                  "registradas. Puede cambiar su estado a inactivo.") from error

    # [DATOS] INSERT en EMPLEADO_PROYECTO desde PestanaProyectos.asignar(). La tabla puente
    # representa la relación muchos a muchos.
    def guardar_asignacion(self, empleado):
        """Guarda en EMPLEADO_PROYECTO una asignación hecha con agregar_empleado()."""
        self._exigir_id(self.__id_proyecto, "proyecto")
        if empleado not in self.__empleados:
            raise ErrorValidacion("Primero se debe agregar el empleado al proyecto.")
        try:
            Conexion().ejecutar("INSERT INTO EMPLEADO_PROYECTO (ID_EMPLEADO, ID_PROYECTO) "
                                "VALUES (?, ?)", (empleado.obtener_id(), self.__id_proyecto))
        except ErrorIntegridad as error:
            self.remover_empleado(empleado)       # se revierte también en memoria
            raise ErrorIntegridad("El empleado ya estaba asignado a este proyecto o "
                                  "ya no existe.") from error

    # [DATOS] DELETE de la pareja de IDs al pulsar Quitar en PestanaProyectos.
    def eliminar_asignacion(self, empleado):
        self._exigir_id(self.__id_proyecto, "proyecto")
        filas = Conexion().ejecutar("DELETE FROM EMPLEADO_PROYECTO WHERE ID_EMPLEADO = ? "
                                    "AND ID_PROYECTO = ?",
                                    (empleado.obtener_id(), self.__id_proyecto))
        if filas == 0:
            raise ErrorValidacion("El empleado no estaba asignado a este proyecto.")

    @classmethod
    def _desde_fila(cls, fila):
        return cls(fila[0], fila[1], fila[2], fila[3], fila[4])

    # [DATOS] El JOIN EMPLEADO_PROYECTO con EMPLEADO carga integrantes.
    # PestanaProyectos.mostrar_asignados() los pone en self.lista_asignados.
    @classmethod
    def __cargar_asignaciones(cls, proyectos, filtro="", valores=()):
        """Una sola consulta trae todos los empleados asignados y se reparten."""
        filas = Conexion().consultar(
            f"SELECT EP.ID_PROYECTO, {COLUMNAS_EMPLEADO} FROM EMPLEADO_PROYECTO EP "
            f"JOIN EMPLEADO E ON E.ID_EMPLEADO = EP.ID_EMPLEADO {filtro} ORDER BY E.NOMBRE",
            valores)
        for fila in filas:
            if fila[0] in proyectos:
                proyectos[fila[0]]._incorporar_empleado(Empleado._desde_fila(fila[1:]))

    @classmethod
    def buscar_por_id(cls, id_proyecto):
        fila = Conexion().consultar_uno(f"SELECT {COLUMNAS_PROYECTO} FROM PROYECTO P "
                                        "WHERE P.ID_PROYECTO = ?", (id_proyecto,))
        if fila is None:
            return None
        proyecto = cls._desde_fila(fila)
        cls.__cargar_asignaciones({fila[0]: proyecto}, "WHERE EP.ID_PROYECTO = ?",
                                  (id_proyecto,))
        return proyecto

    # [DATOS] SELECT de PROYECTO más __cargar_asignaciones(). Devuelve las filas de Proyectos y las
    # opciones para registrar horas.
    @classmethod
    def buscar_todos(cls):
        filas = Conexion().consultar(f"SELECT {COLUMNAS_PROYECTO} FROM PROYECTO P "
                                     "ORDER BY P.NOMBRE")
        proyectos = {fila[0]: cls._desde_fila(fila) for fila in filas}
        cls.__cargar_asignaciones(proyectos)
        return list(proyectos.values())

    # [DATOS] JOIN con la tabla puente filtrado por empleado. Alimenta la lista de proyectos de «Mis
    # horas» en PestanaRegistros.
    @classmethod
    def buscar_por_empleado(cls, id_empleado):
        """Proyectos en que participa un empleado (sin cargar a los demás integrantes)."""
        filas = Conexion().consultar(f"SELECT {COLUMNAS_PROYECTO} FROM PROYECTO P "
                                     "JOIN EMPLEADO_PROYECTO EP ON EP.ID_PROYECTO = P.ID_PROYECTO "
                                     "WHERE EP.ID_EMPLEADO = ? ORDER BY P.NOMBRE", (id_empleado,))
        return [cls._desde_fila(fila) for fila in filas]

    def __eq__(self, otro):
        if not isinstance(otro, Proyecto):
            return NotImplemented
        if self.__id_proyecto is None or otro.obtener_id() is None:
            return self is otro
        return self.__id_proyecto == otro.obtener_id()

    __hash__ = None

    def __str__(self):
        return f"{self.__id_proyecto} - {self.__nombre}"


# =============================================================================
# 5. RegistroTiempo
# =============================================================================
# [DIAGRAMA] Clase RegistroTiempo. Hereda de ActiveRecord. Cada registro enlaza un Empleado y un
# Proyecto.
class RegistroTiempo(ActiveRecord):
    """Horas trabajadas por un empleado en una tarea de un proyecto."""

    # [DATOS] JOIN de REGISTRO_TIEMPO con EMPLEADO y PROYECTO. Da los nombres que usa
    # PestanaRegistros.valores_fila() en pantallas/ui_crud.py.
    SQL_SELECT = ("SELECT R.ID_REGISTRO, R.FECHA, R.CANTIDAD_HORAS, R.DESCRIPCION_TAREA, "
                  f"R.CREADO_EN, R.MODIFICADO_EN, {COLUMNAS_EMPLEADO}, {COLUMNAS_PROYECTO} "
                  "FROM REGISTRO_TIEMPO R "
                  "JOIN EMPLEADO E ON E.ID_EMPLEADO = R.ID_EMPLEADO "
                  "JOIN PROYECTO P ON P.ID_PROYECTO = R.ID_PROYECTO")

    def __init__(self, id_registro, fecha, cantidad_horas, descripcion_tarea,
                 empleado, proyecto, creado_en=None, modificado_en=None):
        self.__id_registro = id_registro
        self.__fecha = val.validar_fecha(fecha, "Fecha", permitir_futura=False)
        self.__cantidad_horas = val.validar_horas(cantidad_horas)
        self.__descripcion_tarea = val.texto_obligatorio(descripcion_tarea, "Descripción de "
                                                         "la tarea", minimo=5, maximo=1000)
        self.modificar_empleado(empleado)
        self.modificar_proyecto(proyecto)
        self.__creado_en = creado_en or datetime.now()
        self.__modificado_en = modificado_en or self.__creado_en

    def obtener_id(self):
        return self.__id_registro

    def obtener_fecha(self):
        return self.__fecha

    def obtener_horas(self):
        return self.__cantidad_horas

    def obtener_descripcion(self):
        return self.__descripcion_tarea

    def obtener_empleado(self):
        return self.__empleado

    def obtener_proyecto(self):
        return self.__proyecto

    def obtener_creado_en(self):
        return self.__creado_en

    def obtener_modificado_en(self):
        return self.__modificado_en

    # [DATOS] La referencia al Empleado de este registro se guarda en self.__empleado.
    def modificar_empleado(self, empleado):
        if not isinstance(empleado, Empleado):
            raise ErrorValidacion("Debe seleccionar un empleado.", "Empleado")
        self.__empleado = empleado

    # [DATOS] La referencia al Proyecto de este registro se guarda en self.__proyecto.
    def modificar_proyecto(self, proyecto):
        if not isinstance(proyecto, Proyecto):
            raise ErrorValidacion("Debe seleccionar un proyecto.", "Proyecto")
        self.__proyecto = proyecto

    # ------------------------------------------------- métodos del diagrama UML
    def validar_horas(self, horas):
        """Devuelve True si la cantidad de horas es mayor que 0 y como máximo 24."""
        try:
            val.validar_horas(horas)
            return True
        except ErrorValidacion:
            return False

    def actualizar_registro(self, fecha, horas, descripcion):
        """Cambia los datos del registro; valida todo antes de asignar."""
        fecha = val.validar_fecha(fecha, "Fecha", permitir_futura=False)
        horas = val.validar_horas(horas)
        descripcion = val.texto_obligatorio(descripcion, "Descripción de la tarea",
                                            minimo=5, maximo=1000)
        self.__fecha, self.__cantidad_horas, self.__descripcion_tarea = fecha, horas, descripcion
        self.__modificado_en = datetime.now()
        return True

    def obtener_resumen(self):
        return (f"{val.formato_fecha(self.__fecha)}: {self.__descripcion_tarea} - "
                f"{self.__cantidad_horas} horas")

    # ------------------------------------------------------- persistencia
    # [DATOS] Antes de escribir, consulta la asignación en EMPLEADO_PROYECTO y suma las horas del
    # día en REGISTRO_TIEMPO.
    def __validar_reglas(self):
        """Reglas de negocio que necesitan consultar la base de datos."""
        empleado, proyecto = self.__empleado, self.__proyecto
        if not empleado.esta_activo():
            raise ErrorValidacion("No se pueden registrar horas a un empleado inactivo.",
                                  "Empleado")
        if not proyecto.esta_activo():
            raise ErrorValidacion("Solo se pueden registrar horas en proyectos activos.",
                                  "Proyecto")
        if self.__fecha < proyecto.obtener_fecha_inicio():
            raise ErrorValidacion("La fecha es anterior al inicio del proyecto "
                                  f"({val.formato_fecha(proyecto.obtener_fecha_inicio())}).",
                                  "Fecha")
        bd = Conexion()
        asignado = bd.consultar_uno("SELECT COUNT(*) FROM EMPLEADO_PROYECTO WHERE "
                                    "ID_EMPLEADO = ? AND ID_PROYECTO = ?",
                                    (empleado.obtener_id(), proyecto.obtener_id()))
        if not asignado or asignado[0] == 0:
            raise ErrorValidacion("El empleado no está asignado a ese proyecto.", "Proyecto")
        suma = bd.consultar_uno("SELECT COALESCE(SUM(CANTIDAD_HORAS), 0) FROM REGISTRO_TIEMPO "
                                "WHERE ID_EMPLEADO = ? AND FECHA = ? AND ID_REGISTRO <> ?",
                                (empleado.obtener_id(), self.__fecha, self.__id_registro or 0))
        horas_del_dia = Decimal(str(suma[0])) if suma else Decimal("0")
        if horas_del_dia + self.__cantidad_horas > 24:
            raise ErrorValidacion(f"El empleado ya tiene {horas_del_dia} horas registradas ese "
                                  "día; el total no puede superar 24 horas.", "Cantidad de horas")

    # [DATOS] INSERT en REGISTRO_TIEMPO con las FKs ID_EMPLEADO e ID_PROYECTO.
    def guardar(self):
        self.__validar_reglas()
        self.__id_registro = Conexion().insertar(
            "INSERT INTO REGISTRO_TIEMPO (FECHA, CANTIDAD_HORAS, DESCRIPCION_TAREA, CREADO_EN, "
            "MODIFICADO_EN, ID_EMPLEADO, ID_PROYECTO) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, ?, ?)",
            (self.__fecha, self.__cantidad_horas, self.__descripcion_tarea,
             self.__empleado.obtener_id(), self.__proyecto.obtener_id()),
            "SEQ_REGISTRO_TIEMPO")

    def actualizar(self):
        self._exigir_id(self.__id_registro, "registro de tiempo")
        self.__validar_reglas()
        Conexion().ejecutar("UPDATE REGISTRO_TIEMPO SET FECHA = ?, CANTIDAD_HORAS = ?, "
                            "DESCRIPCION_TAREA = ?, ID_EMPLEADO = ?, ID_PROYECTO = ?, "
                            "MODIFICADO_EN = CURRENT_TIMESTAMP WHERE ID_REGISTRO = ?",
                            (self.__fecha, self.__cantidad_horas, self.__descripcion_tarea,
                             self.__empleado.obtener_id(), self.__proyecto.obtener_id(),
                             self.__id_registro))

    def eliminar(self):
        self._exigir_id(self.__id_registro, "registro de tiempo")
        Conexion().ejecutar("DELETE FROM REGISTRO_TIEMPO WHERE ID_REGISTRO = ?",
                            (self.__id_registro,))

    @classmethod
    def _desde_fila(cls, fila):
        empleado = Empleado._desde_fila(fila[6:14])
        proyecto = Proyecto._desde_fila(fila[14:19])
        return cls(fila[0], fila[1], fila[2], fila[3], empleado, proyecto, fila[4], fila[5])

    # [DATOS] Ejecuta el SELECT común y convierte cada fila en RegistroTiempo con su empleado y
    # proyecto.
    @classmethod
    def __buscar(cls, condicion="", valores=()):
        filas = Conexion().consultar(f"{cls.SQL_SELECT} {condicion} "
                                     "ORDER BY R.FECHA DESC, R.ID_REGISTRO DESC", valores)
        return [cls._desde_fila(fila) for fila in filas]

    @classmethod
    def buscar_por_id(cls, id_registro):
        registros = cls.__buscar("WHERE R.ID_REGISTRO = ?", (id_registro,))
        return registros[0] if registros else None

    # [DATOS] PestanaRegistros usa esta variante para mostrar todos los registros de horas cuando no
    # hay empleado fijo.
    @classmethod
    def buscar_todos(cls):
        return cls.__buscar()

    # [DATOS] Filtro ID_EMPLEADO para «Mis horas». El resultado alimenta self.lista y self.tabla en
    # PestanaRegistros.
    @classmethod
    def buscar_por_empleado(cls, id_empleado):
        return cls.__buscar("WHERE R.ID_EMPLEADO = ?", (id_empleado,))

    # [DATOS] El BETWEEN de fechas aporta los registros que se agrupan en Informes al generar o
    # recalcular.
    @classmethod
    def buscar_por_periodo(cls, desde, hasta):
        return cls.__buscar("WHERE R.FECHA BETWEEN ? AND ?", (desde, hasta))

    # [DATOS] JOIN con INFORME_REGISTRO al abrir «Ver detalle» de un informe guardado.
    @classmethod
    def buscar_por_informe(cls, id_informe):
        return cls.__buscar("JOIN INFORME_REGISTRO IR ON IR.ID_REGISTRO = R.ID_REGISTRO "
                            "WHERE IR.ID_INFORME = ?", (id_informe,))

    def __str__(self):
        return f"Registro {self.__id_registro}: {self.obtener_resumen()}"


# =============================================================================
# 6. Informe
# =============================================================================
# [DIAGRAMA] Clase Informe. Hereda de ActiveRecord. Lo genera un Administrador y agrupa registros de
# tiempo.
class Informe(ActiveRecord):
    """Resumen de las horas registradas dentro de un período."""

    def __init__(self, id_informe, tipo, formato, periodo_inicio, periodo_fin,
                 administrador, fecha_generacion=None):
        self.__id_informe = id_informe
        if tipo not in TIPOS_INFORME:
            raise ErrorValidacion(f"El tipo de informe debe ser: {', '.join(TIPOS_INFORME)}.",
                                  "Tipo")
        self.__tipo = tipo
        self.__formato = val.validar_opcion(formato, FORMATOS_INFORME, "Formato")
        self.__periodo_inicio, self.__periodo_fin = val.validar_periodo(periodo_inicio,
                                                                        periodo_fin)
        if not isinstance(administrador, Administrador):
            raise ErrorValidacion("Solo un administrador puede generar informes.")
        # [DATOS] Relación con Administrador. guardar() usa su ID en INFORME.ID_ADMINISTRADOR.
        self.__administrador = administrador
        self.__fecha_generacion = fecha_generacion or datetime.now()
        self.__datos = {}
        self.__registros = []

    def obtener_id(self):
        return self.__id_informe

    def obtener_tipo(self):
        return self.__tipo

    def obtener_formato(self):
        return self.__formato

    def obtener_periodo_inicio(self):
        return self.__periodo_inicio

    def obtener_periodo_fin(self):
        return self.__periodo_fin

    def obtener_administrador(self):
        return self.__administrador

    def obtener_fecha_generacion(self):
        return self.__fecha_generacion

    def obtener_datos(self):
        return dict(self.__datos)

    # [DATOS] Entrega las filas agrupadas que PestanaInformes.mostrar() inserta en self.detalle.
    def obtener_detalle(self):
        return list(self.__datos.get("detalle", []))

    # ------------------------------------------------- métodos del diagrama UML
    # [DATOS] Calcula nombre del grupo, total de horas y cantidad de registros. PestanaInformes
    # muestra estos datos y la fila TOTAL en pantallas/ui_informes.py.
    def recopilar_datos(self, registros):
        """Suma horas y cuenta los registros del período, agrupados según el tipo."""
        total_horas = Decimal("0")
        cantidad = 0
        grupos = {}
        for registro in registros:
            if self.__periodo_inicio <= registro.obtener_fecha() <= self.__periodo_fin:
                total_horas += registro.obtener_horas()
                cantidad += 1
                if self.__tipo == "Horas por empleado":
                    clave = registro.obtener_empleado().obtener_nombre()
                else:
                    clave = registro.obtener_proyecto().obtener_nombre()
                horas, veces = grupos.get(clave, (Decimal("0"), 0))
                grupos[clave] = (horas + registro.obtener_horas(), veces + 1)
        detalle = sorted(((nombre, horas, veces) for nombre, (horas, veces) in grupos.items()),
                         key=lambda fila: fila[1], reverse=True)
        return {"total_horas": total_horas, "cantidad_registros": cantidad, "detalle": detalle}

    # [DATOS] Guarda el resumen en self.__datos y los RegistroTiempo del período en
    # self.__registros.
    def generar(self, registros):
        """Guarda los totales; devuelve False si el período no tiene registros."""
        datos = self.recopilar_datos(registros)
        if datos["cantidad_registros"] == 0:
            return False
        self.__datos = datos
        self.__registros = [r for r in registros
                            if self.__periodo_inicio <= r.obtener_fecha() <= self.__periodo_fin]
        self.__fecha_generacion = datetime.now()
        return True

    def exportar(self, ruta):
        """Escribe el informe en un archivo CSV (se abre con Excel) o TXT."""
        if not self.__datos:
            raise ErrorValidacion("Primero debe generar el informe.")
        ruta = Path(ruta)
        if ruta.suffix.lower() != f".{self.__formato}":
            ruta = ruta.with_suffix(f".{self.__formato}")
        encabezado = "Empleado" if self.__tipo == "Horas por empleado" else "Proyecto"
        periodo = (f"{val.formato_fecha(self.__periodo_inicio)} al "
                   f"{val.formato_fecha(self.__periodo_fin)}")
        try:
            if self.__formato == "csv":
                # utf-8-sig y ";" para que Excel en español muestre bien tildes y columnas.
                with ruta.open("w", newline="", encoding="utf-8-sig") as archivo:
                    escritor = csv.writer(archivo, delimiter=";")
                    escritor.writerow(["EcoTech Solutions", self.__tipo])
                    escritor.writerow(["Período", periodo])
                    escritor.writerow(["Generado por", self.__administrador.obtener_nombre()])
                    escritor.writerow([])
                    escritor.writerow([encabezado, "Horas", "Registros"])
                    for nombre, horas, veces in self.__datos["detalle"]:
                        escritor.writerow([nombre, str(horas).replace(".", ","), veces])
                    escritor.writerow(["Total", str(self.__datos["total_horas"]).replace(".", ","),
                                       self.__datos["cantidad_registros"]])
            else:
                lineas = [f"EcoTech Solutions - Informe N° {self.__id_informe or 's/n'}",
                          f"Tipo: {self.__tipo}", f"Período: {periodo}",
                          f"Generado por: {self.__administrador.obtener_nombre()} el "
                          f"{val.formato_fecha(self.__fecha_generacion)}", "",
                          f"{encabezado:<45}{'Horas':>10}{'Registros':>12}", "-" * 67]
                for nombre, horas, veces in self.__datos["detalle"]:
                    lineas.append(f"{nombre:<45}{horas:>10}{veces:>12}")
                lineas += ["-" * 67, f"{'Total':<45}{self.__datos['total_horas']:>10}"
                                     f"{self.__datos['cantidad_registros']:>12}"]
                ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        except OSError as error:
            raise ErrorEcoTech(f"No se pudo escribir el archivo {ruta.name}: "
                               f"{error.strerror}.") from error
        return ruta

    # ------------------------------------------------------- persistencia
    # [DATOS] INSERT en INFORME_REGISTRO para cada registro incluido. Se confirma junto al informe.
    def __guardar_registros(self, transaccion):
        for registro in self.__registros:
            transaccion.ejecutar("INSERT INTO INFORME_REGISTRO (ID_INFORME, ID_REGISTRO) "
                                 "VALUES (?, ?)", (self.__id_informe, registro.obtener_id()))

    # [DATOS] INSERT en INFORME y en su tabla puente mediante una sola Transaccion.
    def guardar(self):
        if not self.__datos:
            raise ErrorValidacion("Primero debe generar el informe.")
        try:
            with Conexion().transaccion() as transaccion:
                self.__id_informe = transaccion.insertar(
                    "INSERT INTO INFORME (TIPO, FECHA_GENERACION, FORMATO, PERIODO_INICIO, "
                    "PERIODO_FIN, ID_ADMINISTRADOR) VALUES (?, ?, ?, ?, ?, ?)",
                    (self.__tipo, self.__fecha_generacion.replace(microsecond=0),
                     self.__formato, self.__periodo_inicio, self.__periodo_fin,
                     self.__administrador.obtener_id()), "SEQ_INFORME")
                self.__guardar_registros(transaccion)
        except ErrorEcoTech:
            self.__id_informe = None
            raise

    def actualizar(self):
        """Vuelve a guardar el informe recalculado (datos y registros incluidos)."""
        self._exigir_id(self.__id_informe, "informe")
        with Conexion().transaccion() as transaccion:
            transaccion.ejecutar("UPDATE INFORME SET TIPO = ?, FECHA_GENERACION = ?, FORMATO = ?, "
                                 "PERIODO_INICIO = ?, PERIODO_FIN = ? WHERE ID_INFORME = ?",
                                 (self.__tipo, self.__fecha_generacion.replace(microsecond=0),
                                  self.__formato, self.__periodo_inicio, self.__periodo_fin,
                                  self.__id_informe))
            transaccion.ejecutar("DELETE FROM INFORME_REGISTRO WHERE ID_INFORME = ?",
                                 (self.__id_informe,))
            self.__guardar_registros(transaccion)

    def eliminar(self):
        """INFORME_REGISTRO se borra en cascada."""
        self._exigir_id(self.__id_informe, "informe")
        Conexion().ejecutar("DELETE FROM INFORME WHERE ID_INFORME = ?", (self.__id_informe,))

    # [DATOS] Desde «Ver detalle», recupera los registros usados por este informe y vuelve a
    # calcular el resumen para la pantalla.
    def cargar_registros(self):
        """Recupera desde la BD los registros incluidos y recalcula los totales."""
        self._exigir_id(self.__id_informe, "informe")
        fecha = self.__fecha_generacion
        self.generar(RegistroTiempo.buscar_por_informe(self.__id_informe))
        self.__fecha_generacion = fecha       # se mantiene la fecha original
        return self.obtener_detalle()

    # [DATOS] SELECT del historial en pantallas/ui_informes.py. El administrador asociado aporta el
    # nombre de la última columna.
    SQL_SELECT = ("SELECT ID_INFORME, TIPO, FORMATO, PERIODO_INICIO, PERIODO_FIN, "
                  "ID_ADMINISTRADOR, FECHA_GENERACION FROM INFORME")

    @classmethod
    def __desde_filas(cls, filas):
        administradores = {a.obtener_id(): a for a in Administrador.buscar_todos()}
        return [cls(f[0], f[1], f[2], f[3], f[4], administradores[f[5]], f[6]) for f in filas
                if f[5] in administradores]

    @classmethod
    def buscar_por_id(cls, id_informe):
        informes = cls.__desde_filas(Conexion().consultar(cls.SQL_SELECT +
                                                          " WHERE ID_INFORME = ?", (id_informe,)))
        return informes[0] if informes else None

    # [DATOS] PestanaInformes.cargar() inserta esta lista en self.tabla y la indexa por fila en
    # self.informes.
    @classmethod
    def buscar_todos(cls):
        return cls.__desde_filas(Conexion().consultar(cls.SQL_SELECT +
                                                      " ORDER BY ID_INFORME DESC"))

    def __str__(self):
        return f"Informe {self.__id_informe}: {self.__tipo}"


# =============================================================================
# 7. Usuario
# =============================================================================
MENSAJE_LOGIN_INCORRECTO = "Usuario o contraseña incorrectos."
# Hash sin contraseña real: se compara cuando el usuario no existe, para que la
# respuesta tarde lo mismo y no revele qué nombres de usuario existen.
HASH_FICTICIO = f"pbkdf2_sha256${ITERACIONES_HASH}${'0' * 32}${'0' * 64}"


# [DIAGRAMA] Clase Usuario. Hereda de ActiveRecord. La cuenta está asociada con un único Empleado.
class Usuario(ActiveRecord):
    """Cuenta de acceso asociada a un único empleado."""

    # [DATOS] Consulta USUARIO. El nombre, el empleado y el rol llegan a Usuarios y al encabezado de
    # la sesión. El hash se usa en autenticación.
    SQL_SELECT = ("SELECT U.ID_USUARIO, U.NOMBRE_USUARIO, U.CONTRASENA_HASH, U.ID_EMPLEADO "
                  "FROM USUARIO U")

    def __init__(self, id_usuario, nombre_usuario, contrasena_hash, empleado):
        if not isinstance(empleado, Empleado):
            raise ErrorValidacion("Debe seleccionar el empleado dueño de la cuenta.", "Empleado")
        # Un empleado solo puede tener una cuenta.
        if empleado.obtener_usuario() is not None:
            raise ErrorValidacion("El empleado ya tiene un usuario.", "Empleado")
        if not str(contrasena_hash).startswith("pbkdf2_sha256$"):
            raise ErrorValidacion("La contraseña debe guardarse como hash, nunca como texto.")
        self.__id_usuario = id_usuario
        self.modificar_nombre_usuario(nombre_usuario)
        self.__contrasena_hash = contrasena_hash
        self.__empleado = empleado
        # [DATOS] Enlace de vuelta a la cuenta. La FK única ID_EMPLEADO del SQL respalda la relación
        # de un empleado con hasta un usuario.
        empleado._vincular_usuario(self)

    def obtener_id(self):
        return self.__id_usuario

    def obtener_nombre_usuario(self):
        return self.__nombre_usuario

    def obtener_empleado(self):
        return self.__empleado

    def modificar_nombre_usuario(self, nombre_usuario):
        self.__nombre_usuario = val.validar_nombre_usuario(nombre_usuario)

    def es_administrador(self):
        """Polimorfismo: el empleado de la cuenta puede ser un Administrador."""
        return isinstance(self.__empleado, Administrador)

    def obtener_rol(self):
        return "Administrador" if self.es_administrador() else "Empleado"

    # --------------------------------------------- hash de contraseñas (PBKDF2)
    @staticmethod
    def generar_hash(contrasena):
        """PBKDF2-SHA256 con sal aleatoria de 16 bytes: formato algoritmo$iter$sal$hash."""
        val.validar_contrasena(contrasena)
        sal = secrets.token_bytes(16)
        resultado = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), sal,
                                        ITERACIONES_HASH)
        return f"pbkdf2_sha256${ITERACIONES_HASH}${sal.hex()}${resultado.hex()}"

    @staticmethod
    def verificar_hash(contrasena, hash_guardado):
        """Recalcula el hash con la misma sal y lo compara en tiempo constante."""
        try:
            algoritmo, iteraciones, sal, esperado = hash_guardado.split("$")
            if algoritmo != "pbkdf2_sha256":
                return False
            calculado = hashlib.pbkdf2_hmac("sha256", str(contrasena).encode("utf-8"),
                                            bytes.fromhex(sal), int(iteraciones))
        except (ValueError, AttributeError):
            return False            # hash dañado o con otro formato
        return hmac.compare_digest(calculado.hex(), esperado)

    # ------------------------------------------------- métodos del diagrama UML
    def autenticar(self, contrasena):
        """Antes estaba pendiente. Devuelve True si la contraseña coincide con el hash."""
        return self.verificar_hash(contrasena, self.__contrasena_hash)

    # [DATOS] VentanaCambiarContrasena.guardar() llama aquí. Tras validar, Usuario.actualizar()
    # guarda el nuevo hash en USUARIO.
    def cambiar_contrasena(self, actual, nueva):
        """Antes estaba pendiente. Exige la contraseña actual y guarda el nuevo hash."""
        if not self.autenticar(actual):
            raise ErrorAutenticacion("La contraseña actual no es correcta.")
        if nueva == actual:
            raise ErrorValidacion("La nueva contraseña debe ser distinta de la actual.",
                                  "Contraseña nueva")
        self.__contrasena_hash = self.generar_hash(nueva)
        self.actualizar()
        return True

    def restablecer_contrasena(self, nueva):
        """Lo usa el administrador cuando un empleado olvidó su contraseña."""
        self.__contrasena_hash = self.generar_hash(nueva)

    # [DATOS] MarcoLogin.ingresar() recibe el Usuario autenticado. La ventana principal usa su
    # empleado y rol en pantallas/ui_sesion.py.
    @classmethod
    def iniciar_sesion(cls, nombre_usuario, contrasena):
        """Devuelve el Usuario autenticado o lanza ErrorAutenticacion."""
        try:
            nombre_usuario = val.validar_nombre_usuario(nombre_usuario)
        except ErrorValidacion:
            raise ErrorAutenticacion(MENSAJE_LOGIN_INCORRECTO) from None
        usuario = cls.buscar_por_nombre_usuario(nombre_usuario)
        if usuario is None:
            cls.verificar_hash(contrasena, HASH_FICTICIO)
            raise ErrorAutenticacion(MENSAJE_LOGIN_INCORRECTO)
        if not usuario.autenticar(contrasena):
            raise ErrorAutenticacion(MENSAJE_LOGIN_INCORRECTO)
        if not usuario.obtener_empleado().esta_activo():
            raise ErrorAutenticacion("La cuenta está desactivada. Contacte al administrador.")
        return usuario

    # ------------------------------------------------------- persistencia
    def guardar(self):
        try:
            self.__id_usuario = Conexion().insertar(
                "INSERT INTO USUARIO (NOMBRE_USUARIO, CONTRASENA_HASH, ID_EMPLEADO) "
                "VALUES (?, ?, ?)",
                (self.__nombre_usuario, self.__contrasena_hash, self.__empleado.obtener_id()),
                "SEQ_USUARIO")
        except ErrorIntegridad as error:
            raise ErrorIntegridad("El nombre de usuario ya existe o el empleado ya tiene "
                                  "una cuenta.") from error

    def actualizar(self):
        self._exigir_id(self.__id_usuario, "usuario")
        try:
            Conexion().ejecutar("UPDATE USUARIO SET NOMBRE_USUARIO = ?, CONTRASENA_HASH = ? "
                                "WHERE ID_USUARIO = ?",
                                (self.__nombre_usuario, self.__contrasena_hash, self.__id_usuario))
        except ErrorIntegridad as error:
            raise ErrorIntegridad("Ese nombre de usuario ya está en uso.") from error

    def eliminar(self):
        self._exigir_id(self.__id_usuario, "usuario")
        Conexion().ejecutar("DELETE FROM USUARIO WHERE ID_USUARIO = ?", (self.__id_usuario,))
        self.__empleado._vincular_usuario(None)

    # [DATOS] El mismo ID permite recuperar un Administrador si tiene perfil, o un Empleado. De ese
    # objeto salen el rol y los permisos de pantalla.
    @staticmethod
    def __cargar_empleado(id_empleado, administradores=None):
        """Si el empleado es administrador se crea un Administrador (polimorfismo)."""
        if administradores is not None:
            if id_empleado in administradores:
                return administradores[id_empleado]
            return Empleado.buscar_por_id(id_empleado)
        return Administrador.buscar_por_id(id_empleado) or Empleado.buscar_por_id(id_empleado)

    @classmethod
    def buscar_por_id(cls, id_usuario):
        fila = Conexion().consultar_uno(cls.SQL_SELECT + " WHERE U.ID_USUARIO = ?", (id_usuario,))
        if fila is None:
            return None
        return cls(fila[0], fila[1], fila[2], cls.__cargar_empleado(fila[3]))

    # [DATOS] SELECT filtrado por nombre para el inicio de sesión. Carga la cuenta y el empleado
    # asociado para MarcoLogin.
    @classmethod
    def buscar_por_nombre_usuario(cls, nombre_usuario):
        fila = Conexion().consultar_uno(cls.SQL_SELECT + " WHERE U.NOMBRE_USUARIO = ?",
                                        (nombre_usuario,))
        if fila is None:
            return None
        return cls(fila[0], fila[1], fila[2], cls.__cargar_empleado(fila[3]))

    # [DATOS] Carga filas de USUARIO y las enlaza con empleados o administradores. PestanaUsuarios
    # las muestra en self.tabla.
    @classmethod
    def buscar_todos(cls):
        administradores = {a.obtener_id(): a for a in Administrador.buscar_todos()}
        empleados = {e.obtener_id(): e for e in Empleado.buscar_todos()}
        empleados.update(administradores)
        filas = Conexion().consultar(cls.SQL_SELECT + " ORDER BY U.NOMBRE_USUARIO")
        return [cls(f[0], f[1], f[2], empleados[f[3]]) for f in filas if f[3] in empleados]

    def __str__(self):
        return f"{self.__id_usuario} - {self.__nombre_usuario}"
