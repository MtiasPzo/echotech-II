# Ejemplos de uso de las clases del modelo, SIN base de datos.
# Cada bloque crea objetos en memoria y muestra sus métodos.
# Se ejecuta con: python ejemplos.py
from datetime import date
from decimal import Decimal

from clases.excepciones import ErrorPermiso, ErrorValidacion
from clases.modelo import (Administrador, Empleado, Informe,
                    RegistroTiempo, Usuario)


# 1. Crear un empleado y modificar su contacto.
empleado_1 = Empleado(
    1, "Juan Pérez Soto", "Calle Central 123, Valdivia", "+56 9 1234 5678",
    "juan@ecotech.cl", date(2026, 3, 1), Decimal("800000")
)
print("1. EMPLEADO")
print("Contacto actualizado:", empleado_1.actualizar_datos(
    "Calle Norte 456, Valdivia", "987654321", "juan.nuevo@ecotech.cl"
))
print("Teléfono guardado sin espacios:", empleado_1.obtener_telefono())

# Los datos inválidos se rechazan con un mensaje claro.
try:
    empleado_1.modificar_correo("correo-sin-arroba")
except ErrorValidacion as error:
    print("Validación:", error)
try:
    empleado_1.modificar_salario("-5000")
except ErrorValidacion as error:
    print("Validación:", error)


# 2. Crear un administrador. También puede usar los métodos de Empleado (herencia).
administrador_1 = Administrador(
    2, "Ana Soto Vidal", "Calle Sur 789, Valdivia", "911223344",
    "ana@ecotech.cl", date(2026, 3, 1), Decimal("1200000"),
    "Recursos Humanos",
    ["gestionar_empleados", "gestionar_departamentos", "gestionar_proyectos",
     "generar_informes"]
)
print("\n2. ADMINISTRADOR")
print("Permisos:", administrador_1.obtener_permisos())
print("Contacto actualizado mediante herencia:", administrador_1.actualizar_datos(
    "Calle Sur 789, Valdivia", "911223344", "ana.nuevo@ecotech.cl"
))
print("¿Es también un Empleado?:", isinstance(administrador_1, Empleado))


# 3. Crear un departamento y agregar al empleado como integrante y gerente.
departamento_1 = administrador_1.crear_departamento(1, "Desarrollo")
print("\n3. DEPARTAMENTO")
print("Empleado agregado:", administrador_1.asignar_departamento(empleado_1, departamento_1))
print("Gerente asignado:", administrador_1.asignar_gerente(empleado_1, departamento_1))
print("Cantidad de empleados:", len(departamento_1.listar_empleados()))
print("Empleado encontrado:", departamento_1.buscar_empleado(1) is empleado_1)
print("Departamento del empleado:", empleado_1.obtener_departamento().obtener_nombre())


# 4. Crear un proyecto y asignarle al mismo empleado.
proyecto_1 = administrador_1.crear_proyecto(1, "EcoTech", "Sistema de gestión de empleados",
                                            date(2026, 3, 1))
print("\n4. PROYECTO")
print("Proyecto actualizado:", proyecto_1.actualizar_datos(
    "EcoTech", "Sistema de gestión de empleados para la empresa", "activo"
))
print("Empleado asignado:", administrador_1.asignar_empleado_proyecto(empleado_1, proyecto_1))
print("Proyecto activo:", proyecto_1.esta_activo())
print("Cantidad de proyectos del empleado:", len(empleado_1.consultar_proyectos()))


# 5. Crear registros de tiempo.
registro_1 = RegistroTiempo(
    1, date(2026, 3, 5), Decimal("2.5"), "Diseño de las clases",
    empleado_1, proyecto_1
)
print("\n5. REGISTRO DE TIEMPO")
print(registro_1.obtener_resumen())
print("¿25 horas es válido?:", registro_1.validar_horas(Decimal("25")))
registro_1.actualizar_registro(date(2026, 3, 5), "3", "Corrección del diseño")
print("Registro actualizado:", registro_1.obtener_resumen())

# Este método además guarda la entrada en la lista de registros del empleado.
registro_2 = empleado_1.registrar_tiempo(
    2, proyecto_1, date(2026, 3, 6), "1,5", "Revisión del modelo"
)
print("Registro creado por el empleado:", registro_2.obtener_resumen())


# 6. Crear un informe con los dos registros anteriores.
informe_1 = Informe(
    1, "Horas por empleado", "txt", date(2026, 3, 1), date(2026, 3, 31), administrador_1
)
print("\n6. INFORME")
print("Informe generado:", informe_1.generar([registro_1, registro_2]))
print("Datos recopilados:", informe_1.obtener_datos())


# 7. Crear la cuenta del empleado; la contraseña se guarda como hash.
usuario_1 = Usuario(1, "juan.perez", Usuario.generar_hash("Valdivia2026"), empleado_1)
print("\n7. USUARIO")
print("Autenticación con la contraseña correcta:", usuario_1.autenticar("Valdivia2026"))
print("Autenticación con una contraseña incorrecta:", usuario_1.autenticar("otra1234"))
print("Rol de la cuenta:", usuario_1.obtener_rol())


# 8. Un administrador sin el permiso necesario no puede realizar la acción.
administrador_2 = Administrador(
    3, "Luis Rojas Díaz", "Pasaje Uno 12, Valdivia", "922334455", "luis@ecotech.cl",
    date(2026, 4, 1), "950000", "Informes", ["generar_informes"]
)
print("\n8. PERMISOS")
try:
    administrador_2.crear_proyecto(2, "Otro", "Proyecto de prueba", date(2026, 5, 1))
except ErrorPermiso as error:
    print("Permiso denegado:", error)
