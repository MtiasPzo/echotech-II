"""Conexión local a Oracle para las consultas escritas en modelo.py."""

import json
from pathlib import Path

from clases.excepciones import (ErrorBaseDatos, ErrorConexion, ErrorConfiguracion,
                         ErrorIntegridad, ErrorValidacion)


# [DIAGRAMA] Clase Conexion. Instancia única que abre Oracle, adapta SQL y entrega las filas a
# clases/modelo.py.
class Conexion:
    """Comparte una conexión Oracle entre las clases del programa."""

    _instancia = None

    # [DATOS] Punto del patrón Singleton. Reutiliza la instancia entre las clases del modelo.
    def __new__(cls):
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
            cls._instancia._conexion = None
            cls._instancia._oracledb = None
        return cls._instancia

    # [DATOS] Lee la sección oracle de config.json. obtener_conexion() usa estos parámetros para
    # abrir la sesión de Oracle.
    @staticmethod
    def _datos_oracle():
        archivo = Path(__file__).with_name("config.json")
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))["oracle"]
            for campo in ("host", "puerto", "usuario", "contrasena", "servicio"):
                if campo not in datos:
                    raise ErrorConfiguracion(f"Falta '{campo}' en config.json.")
            return datos
        except FileNotFoundError:
            raise ErrorConfiguracion("No se encontró config.json.") from None
        except json.JSONDecodeError:
            raise ErrorConfiguracion("config.json no tiene un formato JSON válido.") from None
        except (KeyError, TypeError):
            raise ErrorConfiguracion("Falta la sección 'oracle' en config.json.") from None

    def obtener_motor(self):
        return "oracle"

    # [DATOS] Abre la conexión con oracledb y la conserva en self._conexion. Consultas y
    # transacciones pasan por aquí.
    def obtener_conexion(self):
        if self._conexion is not None:
            try:
                self._conexion.ping()
                return self._conexion
            except self._oracledb.Error:
                self._conexion = None

        try:
            import oracledb
        except ImportError:
            raise ErrorConfiguracion(
                "Instale el conector: python -m pip install -r requirements.txt"
            ) from None

        datos = self._datos_oracle()
        try:
            dsn = oracledb.makedsn(
                datos["host"], int(datos["puerto"]), service_name=datos["servicio"]
            )
            self._conexion = oracledb.connect(
                user=datos["usuario"], password=datos["contrasena"],
                dsn=dsn, tcp_connect_timeout=5
            )
        except ValueError:
            raise ErrorConfiguracion("El puerto de Oracle debe ser un número.") from None
        except oracledb.Error as error:
            raise ErrorConexion(f"No se pudo conectar con Oracle: {error}") from error
        self._oracledb = oracledb
        return self._conexion

    def cerrar(self):
        if self._conexion is not None:
            try:
                self._conexion.close()
            except self._oracledb.Error:
                pass
            self._conexion = None

    # [DATOS] SELECT 1 FROM DUAL confirma el acceso. pantallas/ui_comun.py muestra la versión
    # devuelta al pulsar «Probar conexión».
    def probar(self):
        conexion = self.obtener_conexion()
        self.consultar_uno("SELECT 1 FROM DUAL")
        return f"Oracle {conexion.version}"

    # [DATOS] Convierte los ? que escribe el modelo a :1, :2, etc. Los valores se pasan aparte a
    # cursor.execute().
    @staticmethod
    def adaptar_sql(sql):
        """Convierte los signos ? del modelo a parámetros de Oracle."""
        partes = sql.split("?")
        return partes[0] + "".join(
            f":{numero}{parte}" for numero, parte in enumerate(partes[1:], 1)
        )

    # [DATOS] Traduce errores de Oracle a ErrorIntegridad, ErrorConexion o ErrorBaseDatos.
    # pantallas/ui_comun.py elige el mensaje según la clase.
    def convertir_error(self, error):
        mensaje = str(error)
        errores = {
            "ORA-00001": "Ya existe un registro con ese dato (valor duplicado).",
            "ORA-02292": "No se puede eliminar porque tiene información relacionada.",
            "ORA-02291": "El registro relacionado no existe.",
            "ORA-02290": "Un dato no cumple las reglas de la base de datos.",
            "ORA-01400": "Falta un dato obligatorio.",
        }
        for codigo, texto in errores.items():
            if codigo in mensaje:
                return ErrorIntegridad(texto)
        if any(codigo in mensaje for codigo in
               ("ORA-03113", "ORA-03114", "DPY-1001", "DPY-4011")):
            self._conexion = None
            return ErrorConexion("Se perdió la conexión con Oracle. Intente nuevamente.")
        if isinstance(error, self._oracledb.IntegrityError):
            return ErrorIntegridad("La operación no cumple las reglas de la base de datos.")
        return ErrorBaseDatos(f"La base de datos rechazó la operación: {mensaje}")

    # [DATOS] Ejecuta los SELECT del modelo y devuelve filas. Los métodos buscar_* las convierten en
    # objetos antes de que lleguen a Tkinter.
    def consultar(self, sql, valores=()):
        conexion = self.obtener_conexion()
        cursor = conexion.cursor()
        try:
            cursor.execute(self.adaptar_sql(sql), tuple(valores))
            filas = list(cursor.fetchall())
            conexion.commit()
            return filas
        except self._oracledb.Error as error:
            raise self.convertir_error(error) from error
        finally:
            cursor.close()

    def consultar_uno(self, sql, valores=()):
        filas = self.consultar(sql, valores)
        return filas[0] if filas else None

    # [DATOS] Relación «crea» del diagrama de persistencia. Pasa esta misma Conexion a Transaccion.
    def transaccion(self):
        return Transaccion(self)

    def ejecutar(self, sql, valores=()):
        with self.transaccion() as transaccion:
            return transaccion.ejecutar(sql, valores)

    def insertar(self, sql, valores, secuencia):
        with self.transaccion() as transaccion:
            return transaccion.insertar(sql, valores, secuencia)


# [DIAGRAMA] Clase Transaccion. La crea Conexion.transaccion() y conserva esa Conexion en self.bd.
class Transaccion:
    """Confirma todo al terminar o deshace todo si ocurre un error."""

    def __init__(self, bd):
        self.bd = bd
        self.conexion = None
        self.cursor = None

    # [DATOS] Obtiene la conexión y abre un cursor al entrar al bloque with de una operación del
    # modelo.
    def __enter__(self):
        self.conexion = self.bd.obtener_conexion()
        self.cursor = self.conexion.cursor()
        return self

    # [DATOS] Ejecuta la escritura con parámetros de Oracle. INSERT, UPDATE y DELETE los define
    # principalmente clases/modelo.py.
    def ejecutar(self, sql, valores=()):
        self.cursor.execute(self.bd.adaptar_sql(sql), tuple(valores))
        return self.cursor.rowcount

    def consultar(self, sql, valores=()):
        self.cursor.execute(self.bd.adaptar_sql(sql), tuple(valores))
        return list(self.cursor.fetchall())

    # [DATOS] Tras el INSERT, lee CURRVAL de la secuencia. El modelo guarda ese ID y
    # PestanaCRUD.guardar() lo muestra al usuario.
    def insertar(self, sql, valores, secuencia):
        if not secuencia.startswith("SEQ_") or not secuencia.replace("_", "").isalnum():
            raise ErrorValidacion("El nombre de la secuencia no es válido.")
        self.ejecutar(sql, valores)
        self.cursor.execute(f"SELECT {secuencia}.CURRVAL FROM DUAL")
        return int(self.cursor.fetchone()[0])

    # [DATOS] Si la operación termina bien hace commit(). Si se produjo una excepción durante el
    # bloque, intenta rollback() y traduce el error de Oracle.
    def __exit__(self, tipo, error, traza):
        try:
            if tipo is None:
                self.conexion.commit()
            else:
                self.conexion.rollback()
        except self.bd._oracledb.Error as fallo:
            if tipo is None:
                raise self.bd.convertir_error(fallo) from fallo
        finally:
            self.cursor.close()
        if tipo is not None and isinstance(error, self.bd._oracledb.Error):
            raise self.bd.convertir_error(error) from error
        return False


# [DIAGRAMA] Clase ActiveRecord. Clase base de Empleado, Departamento, Proyecto, RegistroTiempo,
# Informe y Usuario. Administrador la hereda a través de Empleado.
class ActiveRecord:
    """Métodos que comparten las siete clases del modelo."""

    # [DATOS] Los objetos concretos implementan guardar(), actualizar(), eliminar() y las búsquedas.
    # PestanaCRUD invoca estas operaciones sobre el objeto de su pestaña.
    def guardar(self):
        raise NotImplementedError

    def actualizar(self):
        raise NotImplementedError

    def eliminar(self):
        raise NotImplementedError

    @classmethod
    def buscar_por_id(cls, id_objeto):
        raise NotImplementedError

    @classmethod
    def buscar_todos(cls):
        raise NotImplementedError

    @staticmethod
    def _exigir_id(id_objeto, entidad):
        if id_objeto is None:
            raise ErrorValidacion(f"Primero debe guardar o seleccionar el {entidad}.")
