"""Pruebas de las dos APIs sin depender de red, Oracle ni ventanas."""
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from decimal import Decimal
from queue import Queue
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

from pantallas import ui_clima, ui_divisas


class Respuesta(io.BytesIO):
    status = 200

    def __init__(self, datos):
        super().__init__(json.dumps(datos).encode("utf-8"))


class PruebasClima(unittest.TestCase):
    def setUp(self):
        self.lugar = {"name": "Santiago", "country": "Chile", "admin1": "Metropolitana",
                      "latitude": -33.45, "longitude": -70.67}

    def test_busqueda_con_varias_ciudades_no_elige_una(self):
        otro = {**self.lugar, "country": "Cuba", "latitude": 20.02}
        with patch.object(ui_clima, "urlopen", return_value=Respuesta(
                {"results": [self.lugar, otro]})) as abrir, redirect_stdout(io.StringIO()):
            lugares = ui_clima.buscar_ciudades("Santiago")
        self.assertEqual(len(lugares), 2)
        self.assertEqual(abrir.call_count, 1)
        parametros = parse_qs(urlparse(abrir.call_args.args[0].full_url).query)
        self.assertEqual(parametros["name"], ["Santiago"])
        self.assertEqual(parametros["count"], ["10"])
        self.assertEqual(parametros["language"], ["es"])

    def test_clima_valido_y_parametros(self):
        datos = {"current": {"temperature_2m": 18.5,
                             "relative_humidity_2m": 65, "weather_code": 2}}
        salida = io.StringIO()
        with patch.object(ui_clima, "urlopen", return_value=Respuesta(datos)) as abrir, \
                redirect_stdout(salida):
            resultado = ui_clima.consultar_clima(self.lugar)
        self.assertEqual(resultado, ("Santiago", "Chile", 18.5, 65,
                                     "Parcialmente nublado"))
        parametros = parse_qs(urlparse(abrir.call_args.args[0].full_url).query)
        self.assertEqual(parametros["current"],
                         ["temperature_2m,relative_humidity_2m,weather_code"])
        self.assertEqual(parametros["timezone"], ["auto"])
        self.assertEqual(parametros["temperature_unit"], ["celsius"])
        self.assertIn("código HTTP 200", salida.getvalue())
        self.assertIn("JSON recibido", salida.getvalue())
        self.assertIn("Datos elegidos", salida.getvalue())

    def test_clima_rechaza_humedad_y_temperatura_imposibles(self):
        for campo, valor in (("relative_humidity_2m", 101),
                             ("temperature_2m", -150),
                             ("temperature_2m", None)):
            with self.subTest(campo=campo, valor=valor):
                actual = {"temperature_2m": 20, "relative_humidity_2m": 60,
                          "weather_code": 0}
                actual[campo] = valor
                with patch.object(ui_clima, "pedir_json", return_value={"current": actual}):
                    with self.assertRaises(ValueError):
                        ui_clima.consultar_clima(self.lugar)

    def test_clima_rechaza_json_incompleto(self):
        with patch.object(ui_clima, "pedir_json", return_value={}):
            with self.assertRaises(ValueError):
                ui_clima.consultar_clima(self.lugar)


class PruebasDivisas(unittest.TestCase):
    def setUp(self):
        self.ahora = datetime(2026, 11, 23, 12, tzinfo=timezone.utc)
        self.datos = {"moneda": "USD", "compra": 900, "venta": 950,
                      "fechaActualizacion": "2026-11-20T12:00:00Z"}

    def test_consulta_valida_y_ruta(self):
        salida = io.StringIO()
        with patch.object(ui_divisas, "urlopen", return_value=Respuesta(self.datos)) as abrir, \
                patch.object(ui_divisas, "datetime") as reloj, \
                redirect_stdout(salida):
            reloj.fromisoformat.side_effect = datetime.fromisoformat
            reloj.now.return_value = self.ahora
            compra, venta, fecha = ui_divisas.consultar_cotizacion("USD")
        self.assertEqual((compra, venta, fecha),
                         (Decimal("900"), Decimal("950"), self.datos["fechaActualizacion"]))
        self.assertEqual(abrir.call_args.args[0].full_url,
                         "https://cl.dolarapi.com/v1/cotizaciones/usd")
        self.assertIn("Código HTTP: 200", salida.getvalue())
        self.assertIn("JSON recibido", salida.getvalue())
        self.assertIn("Datos elegidos", salida.getvalue())

    def test_compra_y_venta_en_sentido_correcto(self):
        self.assertEqual(ui_divisas.convertir_monto("950", "CLP a divisa", 900, 950),
                         Decimal("1.00"))
        self.assertEqual(ui_divisas.convertir_monto("1", "Divisa a CLP", 900, 950),
                         Decimal("900.00"))

    def test_rechaza_fecha_vieja_y_datos_incompletos(self):
        for cambios in ({"fechaActualizacion": "2026-11-10T12:00:00Z"},
                        {"venta": None}, {"moneda": "EUR"}, {"compra": 0}):
            with self.subTest(cambios=cambios):
                with self.assertRaises(ValueError):
                    ui_divisas.validar_cotizacion({**self.datos, **cambios},
                                                  "USD", self.ahora)

    def test_403_se_muestra_sin_cotizacion(self):
        class Etiqueta:
            def __init__(self):
                self.texto = ""

            def config(self, **opciones):
                self.texto = opciones.get("text", self.texto)

        class Moneda(Etiqueta):
            pass

        class Pestaña:
            cola = Queue()
            boton = Etiqueta()
            moneda = Moneda()
            resultado = Etiqueta()
            cotizacion = None

        error = HTTPError(ui_divisas.URL_API + "usd", 403, "Forbidden", {}, None)
        Pestaña.cola.put(("error", error))
        with redirect_stdout(io.StringIO()):
            ui_divisas.PestanaDivisas._revisar_cola(Pestaña())
        error.close()
        self.assertIn("HTTP 403", Pestaña.resultado.texto)
        self.assertIsNone(Pestaña.cotizacion)

    def test_monto_invalido(self):
        for monto in ("0", "-1", "abc", "1e99"):
            with self.subTest(monto=monto):
                with self.assertRaises(ValueError):
                    ui_divisas.convertir_monto(monto, "CLP a divisa", 900, 950)


if __name__ == "__main__":
    unittest.main()
