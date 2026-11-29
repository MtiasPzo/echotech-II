"""Consulta del clima actual con Open-Meteo."""
import json
import math
from queue import Empty, Queue
from threading import Thread
from tkinter import ttk
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL_CIUDAD = "https://geocoding-api.open-meteo.com/v1/search?"
URL_CLIMA = "https://api.open-meteo.com/v1/forecast?"
ESTADOS = {
    0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado",
    3: "Nublado", 45: "Niebla", 48: "Niebla con escarcha",
    51: "Llovizna ligera", 53: "Llovizna moderada", 55: "Llovizna intensa",
    56: "Llovizna helada ligera", 57: "Llovizna helada intensa",
    61: "Lluvia ligera", 63: "Lluvia moderada", 65: "Lluvia intensa",
    66: "Lluvia helada ligera", 67: "Lluvia helada intensa",
    71: "Nieve ligera", 73: "Nieve moderada", 75: "Nieve intensa",
    77: "Granos de nieve", 80: "Chubascos ligeros",
    81: "Chubascos moderados", 82: "Chubascos intensos",
    85: "Chubascos de nieve ligeros", 86: "Chubascos de nieve intensos",
    95: "Tormenta", 96: "Tormenta con granizo ligero",
    97: "Tormenta fuerte", 99: "Tormenta con granizo intenso",
}


def pedir_json(url, nombre):
    solicitud = Request(url, headers={"Accept": "application/json"})
    with urlopen(solicitud, timeout=3) as respuesta:
        print(f"[CLIMA] {nombre}: código HTTP {respuesta.status}", flush=True)
        datos = json.load(respuesta)
    print(f"[CLIMA] {nombre}: JSON recibido:",
          json.dumps(datos, ensure_ascii=False), flush=True)
    return datos


def buscar_ciudades(ciudad):
    ciudad = ciudad.strip()
    if len(ciudad) < 2:
        raise ValueError("Escriba una ciudad.")
    url = URL_CIUDAD + urlencode({"name": ciudad, "count": 10, "language": "es"})
    datos = pedir_json(url, "Ciudad")
    if not isinstance(datos, dict) or not isinstance(datos.get("results"), list):
        raise ValueError("Respuesta de ciudades incompleta.")
    # [DATOS] PestanaClima._revisar_cola() recibe estos lugares de Open-Meteo. Con varios
    # resultados, construye el desplegable self.opciones.
    lugares = datos["results"]
    if not lugares:
        raise ValueError("No encontré esa ciudad.")
    for lugar in lugares:
        if not isinstance(lugar, dict) or not all(
                isinstance(lugar.get(clave), str) and lugar[clave]
                for clave in ("name", "country")):
            raise ValueError("Respuesta de ciudades incompleta.")
        for clave, limite in (("latitude", 90), ("longitude", 180)):
            valor = lugar.get(clave)
            if (isinstance(valor, bool) or not isinstance(valor, (int, float))
                    or not math.isfinite(valor) or abs(valor) > limite):
                raise ValueError("Coordenadas de ciudad inválidas.")
    return lugares


def consultar_clima(lugar):
    url = URL_CLIMA + urlencode({
        "latitude": lugar["latitude"], "longitude": lugar["longitude"],
        "current": "temperature_2m,relative_humidity_2m,weather_code",
        "temperature_unit": "celsius", "timezone": "auto"})
    datos = pedir_json(url, "Tiempo")
    if not isinstance(datos, dict) or not isinstance(datos.get("current"), dict):
        raise ValueError("Respuesta del clima incompleta.")
    # [DATOS] De la API salen temperatura, humedad y código. PestanaClima._revisar_cola() muestra el
    # resultado procesado en self.resultado.
    actual = datos["current"]
    temperatura = actual.get("temperature_2m")
    humedad = actual.get("relative_humidity_2m")
    codigo = actual.get("weather_code")
    if (isinstance(temperatura, bool) or not isinstance(temperatura, (int, float))
            or not math.isfinite(temperatura) or not -100 <= temperatura <= 60):
        raise ValueError("Temperatura fuera de rango.")
    if (isinstance(humedad, bool) or not isinstance(humedad, (int, float))
            or not math.isfinite(humedad) or not 0 <= humedad <= 100):
        raise ValueError("Humedad fuera de rango.")
    if isinstance(codigo, bool) or not isinstance(codigo, int):
        raise ValueError("Código del tiempo inválido.")
    estado = ESTADOS.get(codigo, "Estado no descrito")
    nombre, pais = lugar["name"], lugar["country"]
    print(f"[CLIMA] Datos elegidos: {nombre}, {pais}, "
          f"temperatura={temperatura}, humedad={humedad}, código={codigo}", flush=True)
    return nombre, pais, temperatura, humedad, estado


# [DIAGRAMA] Clase PestanaClima. Hereda de ttk.Frame. Usa Open-Meteo y actualiza las etiquetas desde
# Tkinter.
class PestanaClima(ttk.Frame):
    def __init__(self, cuaderno):
        super().__init__(cuaderno, padding=18)
        self.cola = Queue()
        self.lugares = []
        self.columnconfigure(0, weight=1)
        caja = ttk.LabelFrame(self, text="Clima · prototipo", padding=16)
        caja.grid(row=0, column=0, sticky="ew")
        caja.columnconfigure(1, weight=1)
        ttk.Label(caja, text="Ciudad:").grid(row=0, column=0, pady=6)
        self.ciudad = ttk.Entry(caja, width=28)
        self.ciudad.insert(0, "Santiago, Chile")
        self.ciudad.grid(row=0, column=1, sticky="ew", pady=6)
        self.boton = ttk.Button(caja, text="Consultar", command=self.consultar)
        self.boton.grid(row=0, column=2, padx=8)
        # [DATOS] Etiqueta de resultados y errores. El pronóstico proviene de consultar_clima() en
        # este archivo.
        self.resultado = ttk.Label(caja, text="Esperando consulta...", justify="left")
        self.resultado.grid(row=1, column=0, columnspan=3, sticky="ew", pady=8)
        self.opciones = ttk.Combobox(caja, state="readonly", width=48)
        self.opciones.grid(row=2, column=0, columnspan=3, sticky="ew", pady=4)
        self.opciones.grid_remove()
        self.opciones.bind("<<ComboboxSelected>>", self._elegir_ciudad)
        caja.bind("<Configure>", lambda evento: self.resultado.config(
            wraplength=max(300, evento.width - 32)))

    def cargar(self):
        pass

    def consultar(self):
        ciudad = self.ciudad.get().strip()
        if len(ciudad) < 2:
            self.resultado.config(text="Escriba una ciudad.")
            return
        self.lugares = []
        self.opciones.grid_remove()
        self._iniciar(buscar_ciudades, ciudad)

    def _iniciar(self, funcion, argumento):
        self.boton.config(state="disabled")
        self.ciudad.config(state="disabled")
        self.opciones.config(state="disabled")
        self.resultado.config(text="Consultando...")

        def trabajo():
            try:
                self.cola.put(("ok", funcion(argumento)))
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
        self.ciudad.config(state="normal")
        self.opciones.config(state="readonly")
        if tipo == "error":
            if isinstance(valor, HTTPError):
                print(f"[CLIMA] Código HTTP: {valor.code}", flush=True)
                self.resultado.config(text=f"La API respondió con el código {valor.code}.")
            else:
                self.resultado.config(text="No pude obtener datos válidos del clima.")
            return
        if isinstance(valor, list):
            # [DATOS] Resultados de buscar_ciudades(). self.opciones muestra las etiquetas y
            # conserva el índice del lugar elegido.
            self.lugares = valor
            if len(valor) == 1:
                self._iniciar(consultar_clima, valor[0])
            else:
                self.opciones["values"] = [self._etiqueta(lugar) for lugar in valor]
                self.opciones.set("")
                self.opciones.grid()
                self.resultado.config(text="Hay varias ciudades. Seleccione la correcta.")
        else:
            # [DATOS] Tupla de consultar_clima() que llega por self.cola. El config(text=...)
            # siguiente escribe el clima en pantalla.
            nombre, pais, temperatura, humedad, estado = valor
            self.resultado.config(text=f"{nombre}, {pais}: {temperatura} °C, "
                                       f"humedad {humedad} %, {estado}")

    @staticmethod
    def _etiqueta(lugar):
        partes = [lugar["name"], lugar.get("admin1"), lugar["country"]]
        return (", ".join(parte for parte in partes if parte)
                + f" ({lugar['latitude']:.3f}, {lugar['longitude']:.3f})")

    def _elegir_ciudad(self, evento=None):
        indice = self.opciones.current()
        if indice >= 0:
            self._iniciar(consultar_clima, self.lugares[indice])
