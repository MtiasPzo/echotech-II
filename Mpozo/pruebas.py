"""Pruebas del sistema contra la base de datos configurada en config.json.

Ejecuta operaciones CRUD reales, provoca errores a propósito y comprueba que el
sistema responda con la excepción esperada. Al final borra los datos de prueba.
Se ejecuta con: python pruebas.py
"""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from base_de_datos.conexion import Conexion
from clases.excepciones import (ErrorAutenticacion, ErrorIntegridad, ErrorPermiso,
                         ErrorValidacion)
from clases.modelo import (Administrador, Departamento, Empleado, Informe, Proyecto,
                    RegistroTiempo, Usuario)

resultados = []
# Sufijo para que los datos de prueba no choquen con los datos de poblar_datos.sql.
SUFIJO = date.today().strftime("%d%m")


def prueba(numero, descripcion, funcion, error_esperado=None):
    """Ejecuta una prueba; si se espera un error, la prueba pasa solo si ocurre."""
    try:
        detalle = funcion()
        if error_esperado is None:
            resultados.append((numero, descripcion, "Correcta", detalle or ""))
        else:
            resultados.append((numero, descripcion, "FALLA",
                               f"se esperaba {error_esperado.__name__}"))
    except Exception as error:
        if error_esperado is not None and isinstance(error, error_esperado):
            resultados.append((numero, descripcion, "Correcta",
                               f"{type(error).__name__}: {error}"))
        else:
            resultados.append((numero, descripcion, "FALLA", f"{type(error).__name__}: {error}"))


def contar(tabla):
    return Conexion().consultar_uno(f"SELECT COUNT(*) FROM {tabla}")[0]


datos = {}

# ------------------------------------------------------------- conexión
prueba(1, "Conexión al servidor y Singleton",
       lambda: f"{Conexion().probar()}; misma instancia: {Conexion() is Conexion()}")

# ---------------------------------------------------------- departamento
def crear_departamento():
    datos["dep"] = Departamento(None, f"Departamento de pruebas {SUFIJO}")
    datos["dep"].guardar()
    leido = Departamento.buscar_por_id(datos["dep"].obtener_id())
    return f"ID {leido.obtener_id()} - {leido.obtener_nombre()}"

prueba(2, "Registrar y consultar un departamento", crear_departamento)
prueba(3, "Departamento con nombre duplicado",
       lambda: Departamento(None, f"Departamento de pruebas {SUFIJO}").guardar(),
       ErrorIntegridad)

# -------------------------------------------------------------- empleado
def crear_empleado(clave, nombre, correo):
    empleado = Empleado(None, nombre, "Av. Picarte 100, Valdivia", "+56 9 5555 1234",
                        correo, date(2025, 1, 6), "1.150.000")
    datos["dep"].agregar_empleado(empleado)
    empleado.guardar()
    datos[clave] = empleado
    return f"ID {empleado.obtener_id()}, salario {empleado.obtener_salario()}"

prueba(4, "Registrar empleado con departamento",
       lambda: crear_empleado("emp1", "Prueba Uno Sistema", f"prueba.uno{SUFIJO}@ecotech.cl"))
prueba(5, "Registrar segundo empleado",
       lambda: crear_empleado("emp2", "Prueba Dos Sistema", f"prueba.dos{SUFIJO}@ecotech.cl"))
prueba(6, "Correo con formato inválido",
       lambda: Empleado(None, "Nombre Apellido", "Calle 123, Valdivia", "912345678",
                        "correo.sin.arroba", date(2025, 1, 1), 900000), ErrorValidacion)
prueba(7, "Salario negativo",
       lambda: Empleado(None, "Nombre Apellido", "Calle 123, Valdivia", "912345678",
                        "a@b.cl", date(2025, 1, 1), "-100"), ErrorValidacion)
prueba(8, "Nombre con números",
       lambda: Empleado(None, "Juan 123", "Calle 123, Valdivia", "912345678",
                        "a@b.cl", date(2025, 1, 1), 900000), ErrorValidacion)
prueba(9, "Fecha de inicio inexistente (31-02-2025)",
       lambda: Empleado(None, "Nombre Apellido", "Calle 123, Valdivia", "912345678",
                        "a@b.cl", "31-02-2025", 900000), ErrorValidacion)
prueba(10, "Correo duplicado en otro empleado",
       lambda: crear_empleado("dup", "Prueba Tres Sistema", f"prueba.uno{SUFIJO}@ecotech.cl"),
       ErrorIntegridad)

def actualizar_empleado():
    empleado = Empleado.buscar_por_id(datos["emp1"].obtener_id())
    empleado.actualizar_datos("Calle Nueva 456, Valdivia", "+56 9 7777 8888",
                              f"prueba.uno{SUFIJO}@ecotech.cl")
    empleado.modificar_salario("1250000")
    empleado.actualizar()
    leido = Empleado.buscar_por_id(empleado.obtener_id())
    return f"teléfono {leido.obtener_telefono()}, salario {leido.obtener_salario()}"

prueba(11, "Actualizar datos de contacto y salario", actualizar_empleado)
prueba(12, "Búsqueda por nombre",
       lambda: f"{len(Empleado.buscar_por_nombre('Prueba'))} coincidencias")
prueba(13, "Intento de inyección SQL en la búsqueda",
       lambda: f"{len(Empleado.buscar_por_nombre(chr(39) + ' OR ' + chr(39) + '1' + chr(39) + '=' + chr(39) + '1'))} filas devueltas")

# --------------------------------------------------------------- gerente
def asignar_gerente():
    departamento = Departamento.buscar_por_id(datos["dep"].obtener_id())
    if not departamento.asignar_gerente(departamento.buscar_empleado(datos["emp1"].obtener_id())):
        raise AssertionError("no se asignó")
    departamento.actualizar()
    return f"gerente: {Departamento.buscar_por_id(departamento.obtener_id()).obtener_gerente()}"

prueba(14, "Asignar gerente del mismo departamento", asignar_gerente)

def gerente_de_otro_departamento():
    otro = Departamento.buscar_todos()[0]
    if otro.obtener_id() == datos["dep"].obtener_id():
        otro = Departamento.buscar_todos()[1]
    otro._establecer_gerente(datos["emp2"])     # se salta la regla en memoria a propósito
    otro.actualizar()                            # la validación con la BD debe detenerlo

prueba(15, "Gerente que pertenece a otro departamento", gerente_de_otro_departamento,
       ErrorValidacion)

# --------------------------------------------------------------- proyecto
def crear_proyecto():
    datos["proy"] = Proyecto(None, f"Proyecto de pruebas {SUFIJO}",
                             "Proyecto creado por el script de pruebas", date(2026, 1, 5))
    datos["proy"].guardar()
    datos["proy"].agregar_empleado(datos["emp1"])
    datos["proy"].guardar_asignacion(datos["emp1"])
    leido = Proyecto.buscar_por_id(datos["proy"].obtener_id())
    return f"ID {leido.obtener_id()}, asignados: {len(leido.listar_empleados())}"

prueba(16, "Registrar proyecto y asignar empleado", crear_proyecto)

def asignacion_duplicada():
    proyecto = Proyecto.buscar_por_id(datos["proy"].obtener_id())
    proyecto._incorporar_empleado(Empleado.buscar_por_id(datos["emp2"].obtener_id()))
    proyecto.guardar_asignacion(datos["emp2"])
    proyecto.guardar_asignacion(datos["emp2"])   # la segunda vez debe fallar

prueba(17, "Asignar dos veces al mismo empleado", asignacion_duplicada, ErrorIntegridad)

# -------------------------------------------------------------- registros
def registrar_horas():
    datos["reg"] = RegistroTiempo(None, date.today() - timedelta(days=1), "6,5",
                                  "Prueba de registro de horas", datos["emp1"], datos["proy"])
    datos["reg"].guardar()
    return f"ID {datos['reg'].obtener_id()}, horas {datos['reg'].obtener_horas()}"

prueba(18, "Registrar horas trabajadas", registrar_horas)
prueba(19, "Registrar 25 horas",
       lambda: RegistroTiempo(None, date.today(), "25", "Horas de más",
                              datos["emp1"], datos["proy"]), ErrorValidacion)
prueba(20, "Registrar horas con fecha futura",
       lambda: RegistroTiempo(None, date.today() + timedelta(days=3), "2", "Tarea futura",
                              datos["emp1"], datos["proy"]), ErrorValidacion)
prueba(21, "Superar 24 horas en el mismo día",
       lambda: RegistroTiempo(None, date.today() - timedelta(days=1), "18", "Turno doble",
                              datos["emp1"], datos["proy"]).guardar(), ErrorValidacion)

def empleado_no_asignado():
    # Un proyecto activo distinto al de la prueba, donde el empleado no participa.
    otro = [p for p in Proyecto.buscar_todos()
            if p.esta_activo() and p.obtener_id() != datos["proy"].obtener_id()][0]
    RegistroTiempo(None, date.today() - timedelta(days=1), "2", "Sin asignación",
                   datos["emp1"], otro).guardar()

prueba(22, "Registrar horas en un proyecto no asignado", empleado_no_asignado, ErrorValidacion)

def actualizar_registro():
    registro = RegistroTiempo.buscar_por_id(datos["reg"].obtener_id())
    registro.actualizar_registro(registro.obtener_fecha(), "7", "Prueba de registro corregida")
    registro.actualizar()
    return f"horas ahora: {RegistroTiempo.buscar_por_id(registro.obtener_id()).obtener_horas()}"

prueba(23, "Actualizar un registro de horas", actualizar_registro)
prueba(24, "Eliminar proyecto que tiene horas registradas",
       lambda: Proyecto.buscar_por_id(datos["proy"].obtener_id()).eliminar(), ErrorIntegridad)
prueba(25, "Eliminar empleado que tiene horas registradas",
       lambda: Empleado.buscar_por_id(datos["emp1"].obtener_id()).eliminar(), ErrorIntegridad)

# ------------------------------------------------------- administrador
def rollback_administrador():
    antes = contar("EMPLEADO")
    administrador = Administrador(None, "Prueba Admin Sistema", "Calle 1, Valdivia", "912345678",
                                  f"prueba.uno{SUFIJO}@ecotech.cl", date(2025, 1, 1), 1500000,
                                  "Pruebas", ["generar_informes"])
    try:
        administrador.guardar()
    finally:
        datos["filas_rollback"] = (antes, contar("EMPLEADO"))

prueba(26, "Administrador con correo repetido (transacción)", rollback_administrador,
       ErrorIntegridad)
prueba(27, "Rollback: no quedó un EMPLEADO a medias",
       lambda: f"empleados antes/después: {datos['filas_rollback']}"
       if datos["filas_rollback"][0] == datos["filas_rollback"][1] else 1 / 0)

def crear_administrador():
    datos["admin"] = Administrador(None, "Prueba Admin Sistema", "Calle 1, Valdivia",
                                   "912345678", f"prueba.admin{SUFIJO}@ecotech.cl",
                                   date(2025, 1, 1), 1500000, "Pruebas",
                                   ["generar_informes", "gestionar_proyectos"])
    datos["admin"].guardar()
    leido = Administrador.buscar_por_id(datos["admin"].obtener_id())
    return f"ID {leido.obtener_id()}, permisos {leido.obtener_permisos()}"

prueba(28, "Registrar administrador con permisos", crear_administrador)
prueba(29, "Administrador sin permiso para crear departamentos",
       lambda: datos["admin"].crear_departamento(None, "No permitido"), ErrorPermiso)

# --------------------------------------------------------------- usuario
def crear_usuario():
    empleado = Empleado.buscar_por_id(datos["emp2"].obtener_id())
    datos["usu"] = Usuario(None, f"prueba{SUFIJO}", Usuario.generar_hash("Clave2026"), empleado)
    datos["usu"].guardar()
    guardado = Conexion().consultar_uno("SELECT CONTRASENA_HASH FROM USUARIO WHERE "
                                        "ID_USUARIO = ?", (datos["usu"].obtener_id(),))[0]
    return f"hash guardado: {guardado[:30]}..."

prueba(30, "Crear usuario (contraseña guardada como hash)", crear_usuario)
prueba(31, "Contraseña débil (sin números)",
       lambda: Usuario.generar_hash("solamenteletras"), ErrorValidacion)
prueba(32, "Inicio de sesión correcto",
       lambda: f"rol: {Usuario.iniciar_sesion(f'prueba{SUFIJO}', 'Clave2026').obtener_rol()}")
prueba(33, "Inicio de sesión con contraseña incorrecta",
       lambda: Usuario.iniciar_sesion(f"prueba{SUFIJO}", "Incorrecta1"), ErrorAutenticacion)
prueba(34, "Inicio de sesión con usuario inexistente",
       lambda: Usuario.iniciar_sesion("noexiste", "Clave2026"), ErrorAutenticacion)

def cambiar_contrasena():
    usuario = Usuario.buscar_por_id(datos["usu"].obtener_id())
    usuario.cambiar_contrasena("Clave2026", "NuevaClave2026")
    return f"login con la nueva: {Usuario.iniciar_sesion(f'prueba{SUFIJO}', 'NuevaClave2026') is not None}"

prueba(35, "Cambiar contraseña", cambiar_contrasena)

# --------------------------------------------------------------- informe
def generar_informe():
    hoy = date.today()
    informe = datos["admin"].generar_informe(None, "Horas por proyecto", "csv",
                                             hoy - timedelta(days=60), hoy)
    informe.guardar()
    datos["inf"] = informe
    ruta = informe.exportar(Path(tempfile.gettempdir()) / "informe_prueba.csv")
    return (f"ID {informe.obtener_id()}, total {informe.obtener_datos()['total_horas']} h, "
            f"archivo {ruta.name} ({ruta.stat().st_size} bytes)")

prueba(36, "Generar, guardar y exportar informe", generar_informe)
prueba(37, "Informe con período invertido",
       lambda: Informe(None, "Horas por empleado", "txt", date(2026, 10, 30),
                       date(2026, 10, 1), datos["admin"]), ErrorValidacion)

# --------------------------------------------------------------- limpieza
def limpiar():
    Informe.buscar_por_id(datos["inf"].obtener_id()).eliminar()
    RegistroTiempo.buscar_por_id(datos["reg"].obtener_id()).eliminar()
    Proyecto.buscar_por_id(datos["proy"].obtener_id()).eliminar()
    Usuario.buscar_por_id(datos["usu"].obtener_id()).eliminar()
    for clave in ("emp1", "emp2", "admin"):
        Empleado.buscar_por_id(datos[clave].obtener_id()).eliminar()
    Departamento.buscar_por_id(datos["dep"].obtener_id()).eliminar()
    return f"empleados restantes: {contar('EMPLEADO')}"

prueba(38, "Eliminar todos los datos de prueba", limpiar)

# ------------------------------------------------------------- resumen
print(f"{'N°':<4}{'Prueba':<52}{'Resultado':<10}Detalle")
print("-" * 120)
for numero, descripcion, estado, detalle in resultados:
    print(f"{numero:<4}{descripcion:<52}{estado:<10}{detalle}")
correctas = sum(1 for r in resultados if r[2] == "Correcta")
print("-" * 120)
print(f"{correctas} de {len(resultados)} pruebas correctas.")
Conexion().cerrar()
