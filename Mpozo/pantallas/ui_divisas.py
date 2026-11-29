"""Cotizaciones y conversión informativa con DolarApi Chile."""
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from queue import Empty, Queue
from threading import Thread
from tkinter import ttk
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MONEDAS = ("USD", "EUR", "BRL")
URL_API = "https://cl.dolarapi.com/v1/cotizaciones/"
MAX_ANTIGUEDAD = timedelta(days=7)
DIRECCIONES = ("CLP a divisa", "Divisa a CLP")


def _decimal_positivo(valor):
    if isinstance(valor, bool):
        raise ValueError("Valor inválido.")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Valor inválido.") from None
    if not numero.is_finite() or numero <= 0:
        raise ValueError("Valor inválido.")
    return numero


def validar_cotizacion(datos, moneda, ahora=None):
    if not isinstance(datos, dict) or datos.get("moneda") != moneda:
        raise ValueError("Cotización de moneda incorrecta.")
    compra = _decimal_positivo(datos.get("compra"))
    venta = _decimal_positivo(datos.get("venta"))
    fecha = datos.get("fechaActualizacion")
    if not isinstance(fecha, str):
        raise ValueError("Falta la fecha de actualización.")
    try:
        actualizada = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Fecha de actualización inválida.") from None
    if actualizada.tzinfo is None:
        raise ValueError("Fecha sin zona horaria.")
    ahora = ahora or datetime.now(timezone.utc)
    antiguedad = ahora - actualizada.astimezone(timezone.utc)
    if antiguedad > MAX_ANTIGUEDAD or antiguedad < -timedelta(minutes=5):
        raise ValueError("Cotización desactualizada.")
    return compra, venta, fecha


def consultar_cotizacion(moneda):
    if moneda not in MONEDAS:
        raise ValueError("Seleccione una moneda válida.")
    solicitud = Request(URL_API + moneda.lower(), headers={
        "User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urlopen(solicitud, timeout=3) as respuesta:
        print(f"[DIVISAS] Código HTTP: {respuesta.status}", flush=True)
        datos = json.load(respuesta)
    print("[DIVISAS] JSON recibido:", json.dumps(datos, ensure_ascii=False), flush=True)
    # [DATOS] Los datos validados salen de DolarApi Chile. PestanaDivisas._revisar_cola() los
    # muestra en self.resultado y los conserva en self.cotizacion.
    compra, venta, fecha = validar_cotizacion(datos, moneda)
    print(f"[DIVISAS] Datos elegidos: compra={compra}, venta={venta}, fecha={fecha}",
          flush=True)
    return compra, venta, fecha


def convertir_monto(monto, direccion, compra, venta):
    """La entidad compra divisa a `compra` y la vende a `venta`."""
    monto = _decimal_positivo(monto.replace(",", ".") if isinstance(monto, str) else monto)
    if monto > 1000000000000:
        raise ValueError("Monto fuera de rango.")
    if direccion == "CLP a divisa":
        resultado = monto / _decimal_positivo(venta)
    elif direccion == "Divisa a CLP":
        resultado = monto * _decimal_positivo(compra)
    else:
        raise ValueError("Dirección de conversión inválida.")
    try:
        # [DATOS] El monto devuelto se muestra en self.conversion dentro de
        # PestanaDivisas.convertir().
        return resultado.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError("Resultado fuera de rango.") from None


# [DIAGRAMA] Clase PestanaDivisas. Hereda de ttk.Frame. Consulta DolarApi Chile y calcula
# conversiones informativas.
class PestanaDivisas(ttk.Frame):
    def __init__(self, cuaderno):
        super().__init__(cuaderno, padding=18)
        self.primera_consulta = True
        self.cola = Queue()
        self.cotizacion = None
        caja = ttk.LabelFrame(self, text="Divisas · prototipo", padding=16)
        caja.grid(row=0, column=0, sticky="nw")
        ttk.Label(caja, text="Moneda:").grid(row=0, column=0, pady=6)
        self.moneda = ttk.Combobox(caja, values=MONEDAS, state="readonly", width=18)
        self.moneda.current(0)
        self.moneda.grid(row=0, column=1, pady=6)
        self.boton = ttk.Button(caja, text="Consultar", command=self.consultar)
        self.boton.grid(row=0, column=2, padx=8)
        # [DATOS] Etiqueta de cotización. _revisar_cola() le pasa compra, venta y fecha recibidas de
        # consultar_cotizacion().
        self.resultado = ttk.Label(caja, text="Esperando consulta...")
        self.resultado.grid(row=1, column=0, columnspan=3, sticky="w", pady=8)

        ttk.Label(caja, text="Monto:").grid(row=2, column=0, sticky="w", pady=6)
        self.monto = ttk.Entry(caja, width=18)
        self.monto.insert(0, "1000")
        self.monto.grid(row=2, column=1, sticky="w", pady=6)
        self.direccion = ttk.Combobox(caja, values=DIRECCIONES, state="readonly", width=18)
        self.direccion.current(0)
        self.direccion.grid(row=2, column=2, sticky="w", padx=8)
        ttk.Button(caja, text="Convertir", command=self.convertir).grid(
            row=3, column=2, sticky="w", padx=8)
        # [DATOS] Etiqueta del monto convertido. convertir() la actualiza con el valor de
        # convertir_monto().
        self.conversion = ttk.Label(caja, text="Consulte una cotización para convertir.")
        self.conversion.grid(row=4, column=0, columnspan=3, sticky="w", pady=8)

    def cargar(self):
        if self.primera_consulta:
            self.primera_consulta = False
            self.consultar()

    def consultar(self):
        moneda = self.moneda.get()
        self.cotizacion = None
        self.conversion.config(text="Consulte una cotización para convertir.")
        self.boton.config(state="disabled")
        self.moneda.config(state="disabled")
        self.resultado.config(text="Consultando...")

        def trabajo():
            try:
                self.cola.put(("ok", consultar_cotizacion(moneda)))
            except Exception as error:
                self.cola.put(("error", error))

        Thread(target=trabajo, daemon=True).start()
        self.after(100, self._revisar_cola)

    def _revisar_cola(self):
        try:
            tipo, valor = self.cola.get_nowait()
        except Empty:
            self.after(100, self._revisar_cola)
            return
        self.boton.config(state="normal")
        self.moneda.config(state="readonly")
        if tipo == "error":
            if isinstance(valor, HTTPError):
                print(f"[DIVISAS] Código HTTP: {valor.code}", flush=True)
                mensaje = ("DolarApi rechazó la consulta (HTTP 403). Intente más tarde."
                           if valor.code == 403 else
                           f"La API respondió con el código {valor.code}.")
            else:
                mensaje = "No pude obtener una cotización válida y reciente."
            self.resultado.config(text=mensaje)
            return
        # [DATOS] Datos recibidos por la cola desde consultar_cotizacion(). Se usan para el texto
        # visible y para la conversión.
        self.cotizacion = (self.moneda.get(), *valor)
        compra, venta, fecha = valor
        self.resultado.config(text=f"Compra: {compra}   Venta: {venta}   Fecha: {fecha}")

    def convertir(self):
        if self.cotizacion is None or self.cotizacion[0] != self.moneda.get():
            self.conversion.config(text="Consulte la cotización de esta moneda primero.")
            return
        moneda, compra, venta, fecha = self.cotizacion
        try:
            validar_cotizacion({"moneda": moneda, "compra": compra, "venta": venta,
                                "fechaActualizacion": fecha}, moneda)
            # [DATOS] resultado proviene de un cálculo en este archivo. La etiqueta self.conversion
            # muestra el monto y la moneda de destino.
            resultado = convertir_monto(self.monto.get(), self.direccion.get(), compra, venta)
        except ValueError:
            self.conversion.config(text="Revise el monto o consulte una cotización reciente.")
            return
        destino = moneda if self.direccion.get() == DIRECCIONES[0] else "CLP"
        self.conversion.config(text=f"Resultado informativo: {resultado} {destino}")
