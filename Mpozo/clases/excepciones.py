"""Excepciones propias del sistema EcoTech.

Todas heredan de ErrorEcoTech, así la interfaz puede capturar cualquier error
conocido del sistema con un solo except, y distinguir el tipo cuando necesita
mostrar un mensaje distinto (validación, conexión, base de datos, permisos).
"""


# [DIAGRAMA] Clase ErrorEcoTech. Hereda de Exception. Base de las excepciones controladas que
# reconoce pantallas/ui_comun.py.
class ErrorEcoTech(Exception):
    """Clase base de todos los errores controlados del sistema."""

    def __init__(self, mensaje):
        super().__init__(mensaje)
        self.mensaje = mensaje

    def __str__(self):
        return self.mensaje


# [DIAGRAMA] Clase ErrorValidacion. Hereda de ErrorEcoTech. Lleva el campo opcional que
# PestanaCRUD.informar_error() intenta enfocar.
class ErrorValidacion(ErrorEcoTech):
    """Un dato ingresado no cumple las reglas (formato, largo, rango, etc.)."""

    def __init__(self, mensaje, campo=None):
        super().__init__(mensaje)
        # Nombre del campo con problemas, para que la interfaz pueda indicarlo.
        # [DATOS] Este valor llega a pantallas/ui_crud.py. informar_error() lo compara con los
        # nombres de self.entradas.
        self.campo = campo


# [DIAGRAMA] Clase ErrorConfiguracion. Hereda de ErrorEcoTech. Conexion la usa para configuración o
# conector faltante o inválido.
class ErrorConfiguracion(ErrorEcoTech):
    """Falta config.json, tiene un error de formato o falta instalar un conector."""


# [DIAGRAMA] Clase ErrorConexion. Hereda de ErrorEcoTech. Conexion la usa al fallar o perderse el
# acceso a Oracle.
class ErrorConexion(ErrorEcoTech):
    """No fue posible conectarse al servidor o se perdió la conexión."""


# [DIAGRAMA] Clase ErrorBaseDatos. Hereda de ErrorEcoTech. Conexion.convertir_error() la usa para un
# error SQL general.
class ErrorBaseDatos(ErrorEcoTech):
    """La base de datos rechazó una sentencia SQL."""


# [DIAGRAMA] Clase ErrorIntegridad. Hereda de ErrorBaseDatos. Identifica fallos como duplicados y
# restricciones de Oracle.
class ErrorIntegridad(ErrorBaseDatos):
    """Se violó una restricción: dato duplicado, clave foránea o CHECK."""


# [DIAGRAMA] Clase ErrorAutenticacion. Hereda de ErrorEcoTech. Usuario.iniciar_sesion() la lanza y
# MarcoLogin la muestra en pantalla.
class ErrorAutenticacion(ErrorEcoTech):
    """Usuario o contraseña incorrectos, o cuenta desactivada."""


# [DIAGRAMA] Clase ErrorPermiso. Hereda de ErrorEcoTech. Administrador la lanza cuando falta permiso
# para una operación.
class ErrorPermiso(ErrorEcoTech):
    """El usuario no tiene el permiso necesario para la operación."""
