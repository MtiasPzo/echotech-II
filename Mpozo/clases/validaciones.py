"""Funciones de validación de datos de entrada.

Cada función recibe el valor tal como llega (normalmente texto escrito en la
interfaz), lo limpia, lo convierte al tipo correcto y lo devuelve. Si el valor
no cumple la regla, lanza ErrorValidacion con un mensaje claro para el usuario.
Las clases del modelo llaman a estas funciones desde sus métodos modificar_*,
por lo que un objeto nunca queda con datos inválidos.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from clases.excepciones import ErrorValidacion

# Expresiones regulares compiladas una sola vez.
PATRON_NOMBRE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+$")
PATRON_CORREO = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
PATRON_TELEFONO = re.compile(r"^\+?\d{8,15}$")
PATRON_USUARIO = re.compile(r"^[A-Za-z0-9._-]{4,30}$")
PATRON_MILES = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")   # 1.250.000 o 1.250.000,50
CARACTERES_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def texto_obligatorio(valor, campo, minimo=1, maximo=100):
    """Quita espacios sobrantes y comprueba que el texto tenga un largo válido."""
    if valor is None:
        raise ErrorValidacion(f"Debe completar el campo '{campo}'.", campo)
    texto = " ".join(str(valor).split())      # también une espacios repetidos
    if CARACTERES_CONTROL.search(texto):
        raise ErrorValidacion(f"El campo '{campo}' contiene caracteres no permitidos.", campo)
    if len(texto) < minimo:
        if minimo == 1:
            raise ErrorValidacion(f"Debe completar el campo '{campo}'.", campo)
        raise ErrorValidacion(f"El campo '{campo}' debe tener al menos {minimo} caracteres.", campo)
    if len(texto) > maximo:
        raise ErrorValidacion(f"El campo '{campo}' admite como máximo {maximo} caracteres.", campo)
    return texto


# [DATOS] Empleado.modificar_nombre() usa esta regla. ErrorValidacion puede volver al formulario de
# Empleados con el nombre del campo.
def validar_nombre_persona(valor, campo="Nombre"):
    """Nombre y apellidos: solo letras (con tildes y ñ), espacios, guion y apóstrofo."""
    nombre = texto_obligatorio(valor, campo, minimo=3, maximo=150)
    if not PATRON_NOMBRE.match(nombre):
        raise ErrorValidacion(f"El campo '{campo}' solo puede contener letras y espacios.", campo)
    if len(nombre.split()) < 2:
        raise ErrorValidacion(f"Ingrese al menos un nombre y un apellido en '{campo}'.", campo)
    return nombre


def validar_correo(valor, campo="Correo electrónico"):
    """Correo con formato usuario@dominio.ext; se guarda en minúsculas."""
    correo = texto_obligatorio(valor, campo, minimo=6, maximo=254).lower()
    if " " in correo or not PATRON_CORREO.match(correo):
        raise ErrorValidacion("El correo electrónico no tiene un formato válido "
                              "(ejemplo: nombre@ecotech.cl).", campo)
    return correo


def validar_telefono(valor, campo="Teléfono"):
    """Acepta +56 9 1234 5678, 912345678, etc. Se guarda sin espacios ni guiones."""
    telefono = texto_obligatorio(valor, campo, minimo=8, maximo=30)
    limpio = re.sub(r"[\s\-()]", "", telefono)
    if not PATRON_TELEFONO.match(limpio):
        raise ErrorValidacion("El teléfono debe tener entre 8 y 15 dígitos "
                              "(puede empezar con +).", campo)
    return limpio


def validar_fecha(valor, campo="Fecha", permitir_futura=True, minima=None):
    """Convierte 'AAAA-MM-DD' o 'DD-MM-AAAA' (también con /) a un objeto date."""
    if isinstance(valor, datetime):        # Oracle entrega las fechas como datetime
        fecha = valor.date()
    elif isinstance(valor, date):
        fecha = valor
    else:
        texto = texto_obligatorio(valor, campo, maximo=10).replace("/", "-")
        fecha = None
        for formato in ("%Y-%m-%d", "%d-%m-%Y"):
            try:
                fecha = datetime.strptime(texto, formato).date()
                break
            except ValueError:
                continue
        if fecha is None:
            raise ErrorValidacion(f"La fecha de '{campo}' no es válida. "
                                  "Use el formato DD-MM-AAAA.", campo)
    if fecha.year < 1950:
        raise ErrorValidacion(f"La fecha de '{campo}' es demasiado antigua.", campo)
    if not permitir_futura and fecha > date.today():
        raise ErrorValidacion(f"La fecha de '{campo}' no puede ser posterior a hoy.", campo)
    if minima is not None and fecha < minima:
        raise ErrorValidacion(f"La fecha de '{campo}' no puede ser anterior al "
                              f"{minima.strftime('%d-%m-%Y')}.", campo)
    return fecha


def convertir_decimal(valor, campo):
    """Convierte texto a Decimal. Acepta coma decimal y puntos de miles (1.250.000)."""
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, (int, float)):
        return Decimal(str(valor))         # str evita arrastrar errores del float
    texto = texto_obligatorio(valor, campo, maximo=20).replace("$", "").replace(" ", "")
    if PATRON_MILES.match(texto):
        texto = texto.replace(".", "")
    texto = texto.replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        raise ErrorValidacion(f"El campo '{campo}' debe ser un número.", campo) from None
    if not numero.is_finite():
        raise ErrorValidacion(f"El campo '{campo}' debe ser un número.", campo)
    return numero


def validar_salario(valor, campo="Salario"):
    """Salario en pesos: mayor que 0 y dentro del tamaño de DECIMAL(12,2)."""
    salario = convertir_decimal(valor, campo)
    if salario <= 0:
        raise ErrorValidacion("El salario debe ser mayor que cero.", campo)
    if salario > Decimal("9999999999.99"):
        raise ErrorValidacion("El salario ingresado es demasiado alto.", campo)
    return salario.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validar_horas(valor, campo="Cantidad de horas"):
    """Horas de un registro: mayor que 0 y como máximo 24, con hasta 2 decimales."""
    horas = convertir_decimal(valor, campo)
    if horas <= 0 or horas > 24:
        raise ErrorValidacion("Las horas deben ser mayores que 0 y como máximo 24.", campo)
    return horas.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validar_opcion(valor, opciones, campo):
    """Comprueba que el valor (sin importar mayúsculas) esté entre las opciones."""
    texto = texto_obligatorio(valor, campo).lower()
    if texto not in opciones:
        raise ErrorValidacion(f"El valor de '{campo}' debe ser uno de: "
                              f"{', '.join(opciones)}.", campo)
    return texto


def validar_nombre_usuario(valor, campo="Nombre de usuario"):
    """Entre 4 y 30 caracteres: letras sin tilde, números, punto, guion y guion bajo."""
    nombre = texto_obligatorio(valor, campo, maximo=30)
    if not PATRON_USUARIO.match(nombre):
        raise ErrorValidacion("El nombre de usuario debe tener entre 4 y 30 caracteres y "
                              "solo letras sin tilde, números, punto o guiones.", campo)
    return nombre.lower()


def validar_contrasena(valor, campo="Contraseña"):
    """Política mínima: 8 a 64 caracteres, al menos una letra y un número."""
    if valor is None or len(valor) < 8:
        raise ErrorValidacion("La contraseña debe tener al menos 8 caracteres.", campo)
    if len(valor) > 64:
        raise ErrorValidacion("La contraseña admite como máximo 64 caracteres.", campo)
    if valor != valor.strip():
        raise ErrorValidacion("La contraseña no puede empezar ni terminar con espacios.", campo)
    if not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", valor) or not re.search(r"\d", valor):
        raise ErrorValidacion("La contraseña debe incluir al menos una letra y un número.", campo)
    return valor


def validar_periodo(desde, hasta):
    """Convierte ambas fechas y comprueba que el inicio no sea posterior al fin."""
    inicio = validar_fecha(desde, "Desde")
    fin = validar_fecha(hasta, "Hasta")
    if inicio > fin:
        raise ErrorValidacion("La fecha 'Desde' no puede ser posterior a la fecha 'Hasta'.",
                              "Desde")
    return inicio, fin


def formato_fecha(fecha):
    """Muestra una fecha como DD-MM-AAAA (formato usado en Chile)."""
    if fecha is None:
        return ""
    if isinstance(fecha, datetime):
        return fecha.strftime("%d-%m-%Y %H:%M")
    return fecha.strftime("%d-%m-%Y")


def formato_pesos(monto):
    """Muestra un monto como $1.250.000 (sin decimales)."""
    entero = int(Decimal(monto).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return "$" + f"{entero:,}".replace(",", ".")
