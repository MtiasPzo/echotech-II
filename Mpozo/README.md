# EcoTech

Aplicación de escritorio en Python y Tkinter con Oracle para empleados, departamentos, proyectos, usuarios, registro de horas e informes. Las pestañas **Clima** y **Divisas** son funciones beta de consulta externa; no modifican los datos de Oracle.

## Requisitos

- Python 3.10 o superior con Tkinter.
- Oracle Database XE con el servicio `XEPDB1` y un usuario para EcoTech.
- Internet para las pestañas **Clima** y **Divisas**.

Oracle explica cómo conectarse a [XEPDB1](https://docs.oracle.com/en/database/oracle/oracle-database/21/xeinw/connecting-oracle-database-xe.html). Para ejecutar los scripts SQL se puede usar [Oracle SQL Developer](https://www.oracle.com/database/sqldeveloper/).

## Si Oracle y la base de EcoTech ya están preparados

1. Compruebe en SQL Developer que puede conectarse al usuario `ECHOTECH`, normalmente con host `localhost`, puerto `1521` y **nombre de servicio** `XEPDB1`. Si Oracle está en otro equipo o usa otro puerto, emplee los datos reales de ese servidor.
2. Revise `base_de_datos/config.json`. Debe contener una sección `oracle` con `host`, `puerto`, `usuario`, `contrasena` y `servicio`. La contraseña debe ser la del usuario de **Oracle**, no la contraseña de inicio de sesión de la aplicación. Por ejemplo:

   ```json
   {
     "oracle": {
       "host": "localhost",
       "puerto": 1521,
       "usuario": "ECHOTECH",
       "contrasena": "SU_CONTRASENA_DE_ORACLE",
       "servicio": "XEPDB1"
     }
   }
   ```

3. Abra una terminal en la carpeta `EcoTech` e instale la dependencia de Python:

   ```console
   python -m pip install -r requirements.txt
   ```

4. Ejecute `2_abrir_sistema.bat` o, desde la misma terminal, `python interfaz.py`. En la pantalla de acceso use una cuenta de la **tabla `USUARIO`**, no el usuario `ECHOTECH` de Oracle. Los usuarios iniciales, si se cargaron los datos de prueba, están indicados en `04_poblar_datos.sql`.
5. Pulse **Probar conexión** si necesita comprobar que EcoTech llega a Oracle. Para Clima y Divisas también necesitará Internet.

Si `python` no se reconoce en la terminal, pruebe `py` en esos comandos o indique la ruta del `python.exe` instalado. **No vuelva a ejecutar los scripts SQL** si ya tiene datos que quiere conservar.

Si su instalación de Oracle usa **otro nombre de servicio** en lugar de `XEPDB1`, u otro servidor, puerto, usuario o contraseña, cambie los campos `servicio`, `host`, `puerto`, `usuario` y `contrasena` de `base_de_datos/config.json` según corresponda. El archivo contiene los parámetros de conexión que lee el programa; no necesita cambiar el código Python. La cuenta indicada en `usuario` debe tener acceso a las tablas de EcoTech en ese esquema. Cambiar solo `servicio` no crea ni traslada las tablas a otra base. Esta configuración sirve para otras instalaciones de **Oracle**; usar un motor distinto, como MySQL, requeriría adaptar la conexión y los scripts SQL.

## Si Oracle está instalado, pero la base de EcoTech no existe

1. Abra SQL Developer y conecte como `SYSTEM` al servicio `XEPDB1`.
2. Revise `base_de_datos/sql/01_crear_usuario.sql`: contiene una contraseña inicial de ejemplo para `ECHOTECH`. Cámbiela antes de ejecutar el script y use la misma contraseña en `base_de_datos/config.json`. Ejecute el script **una sola vez** con **F5**.
3. Cree una conexión en SQL Developer como `ECHOTECH`, también al servicio `XEPDB1`.
4. En esa conexión ejecute con **F5** y en este orden:

   ```text
   base_de_datos/sql/02_crear_tablas.sql
   base_de_datos/sql/03_crear_secuencias.sql
   base_de_datos/sql/04_poblar_datos.sql
   ```

5. Siga los pasos de la sección anterior para instalar la dependencia y abrir EcoTech.

**Atención:** `02_crear_tablas.sql` elimina las tablas y secuencias de EcoTech si ya existen. Use esta secuencia solo para una base nueva o después de respaldar los datos. `04_poblar_datos.sql` carga cuentas y datos de ejemplo.

## Si todavía no tiene Oracle

Instale [Oracle Database XE para Windows](https://docs.oracle.com/en/database/oracle/oracle-database/21/xeinw/database-express-edition-installation-guide-microsoft-windows.pdf) y SQL Developer. Confirme que el servicio `XEPDB1` está disponible; después siga la sección **Si Oracle está instalado, pero la base de EcoTech no existe**. Si ya dispone de otro servidor Oracle compatible, use su host, puerto y servicio reales en SQL Developer y en `config.json`.

`base_de_datos/config.json` es local y contiene una contraseña: **no lo incluya en el ZIP de entrega** ni lo publique.

## Cambios implementados en esta revisión de las pestañas beta

La revisión solicitada señaló los aspectos que había que verificar. Los cambios de código realizados aquí son:

- **Clima:** busca hasta diez lugares en Open-Meteo. Cuando hay varios, muestra ciudad, región, país y coordenadas para que el usuario elija antes de consultar el pronóstico. El selector ocupa el ancho disponible de la pestaña y el resultado se ajusta al redimensionar la ventana. Se puede escribir `Ciudad, país` o `Ciudad, región` para acotar la búsqueda. Solicita temperatura actual en Celsius, humedad relativa y código WMO; muestra una descripción en español. Rechaza respuestas incompletas, humedad fuera de 0–100 % y temperaturas fuera del rango de comprobación −100 a 60 °C. Un código WMO desconocido se muestra como «Estado no descrito».
- **Divisas:** consulta USD, EUR o BRL en DolarApi Chile, siempre expresados en CLP. Comprueba moneda, valores positivos y finitos, fecha con zona horaria y antigüedad máxima de siete días; acepta hasta cinco minutos de diferencia futura por desfase de reloj. Un HTTP 403 se informa sin mostrar una cotización. Permite convertir un monto positivo hasta 1 000 000 000 000, con coma o punto decimal y sin separador de miles. Para pasar de divisa a CLP usa `compra` (la entidad compra la divisa); para pasar de CLP a divisa usa `venta` (la entidad vende la divisa). El resultado se redondea a dos decimales y es informativo.
- **Interfaz:** ambas consultas se ejecutan en un hilo de trabajo y entregan el resultado al hilo de Tkinter; los botones se desactivan durante cada consulta. Se conservan las impresiones en consola del código HTTP, JSON recibido y datos elegidos.

Los siete días y el rango de temperatura son criterios de validación de EcoTech para este prototipo, no límites prometidos por las APIs. Una cotización rechazada no se usa para convertir. Las tasas pueden diferir del precio ofrecido por una casa de cambio.

## Comprobación

Ejecutar `python -m unittest -v test_pestanas_beta`. Las pruebas simulan respuestas de las APIs y comprueban los parámetros, una respuesta válida, ciudades repetidas, rangos, datos incompletos, fecha antigua, HTTP 403 y ambos sentidos de conversión. No requieren Oracle ni conexión a Internet. La verificación visual de Tkinter y la disponibilidad real de las APIs requieren abrir la aplicación en el equipo.

## Bitácora de uso de IA

Registro los intercambios que utilicé para revisar las pestañas de Clima y Divisas. Las horas proceden del historial que compartí; esta bitácora resume las respuestas y distingue mis instrucciones del código escrito con ayuda de IA.

### 1. Contexto del proyecto — domingo, 23:23

**Resumen del prompt que envié:**

> Tengo un proyecto de escritorio llamado EcoTech, hecho con Python, Tkinter y Oracle. Trabaja sobre mi código existente y conserva el diseño y las funciones de gestión de empleados, proyectos, usuarios, horas e informes.

**Respuesta y decisión:** la IA revisó el proyecto y confirmó que ya existían las pantallas, el modelo y la conexión a Oracle. Indicó que necesitaba un cambio concreto para continuar. En este intercambio **no se modificó ningún archivo**.

### 2. Revisión técnica de las pestañas beta — 00:20

**Resumen del prompt que envié:**

> Revisa `pantallas/ui_clima.py` y `pantallas/ui_divisas.py` de EcoTech sin cambiar el diseño Tkinter ni las demás funciones. En Clima verifica los parámetros de Open-Meteo, el JSON, los rangos de temperatura y humedad, los códigos del tiempo, las ciudades con nombres repetidos y si la consulta bloquea la ventana. En Divisas verifica los parámetros de DolarApi Chile, el sentido de `compra` y `venta`, la vigencia de la cotización, HTTP 403, datos incompletos y bloqueo de la ventana; después añade la conversión. Enumera primero los problemas comprobados, corrige solo esos problemas, conserva mensajes seguros y los `print` del HTTP, JSON y datos elegidos, prueba casos válidos y fallidos, y actualiza el README.

**Problemas identificados:** Clima tomaba la primera ciudad aunque hubiese varias, mostraba un código WMO sin explicación y aceptaba valores fuera de rango. Divisas no verificaba antigüedad ni valores de la cotización y no distinguía HTTP 403. Ambas consultas detenían momentáneamente la interfaz de Tkinter.

**Cambios realizados por la IA:** ajustó [ui_clima.py](pantallas/ui_clima.py) para ofrecer la selección de ciudad, describir el estado del tiempo y validar temperatura y humedad; ajustó [ui_divisas.py](pantallas/ui_divisas.py) para validar tasas y fecha, informar HTTP 403 y convertir montos usando `compra` o `venta` según la dirección. Trasladó las solicitudes a hilos de trabajo para mantener disponible la ventana y añadió [test_pestanas_beta.py](test_pestanas_beta.py). También actualizó este README. Según la respuesta recibida, pasaron nueve pruebas simuladas y la compilación de ambos módulos. Quedó pendiente entonces la comprobación visual con las APIs reales.

**Mi participación:** definí qué parámetros, fallos y decisiones quería revisar. La implementación de estos cambios de código la hizo la IA; no presento esos fragmentos como escritura manual mía.

### 3. Ajuste de lectura en Clima — 01:24

**Prompt que envié:**

> ¿Podrías hacer más grande el área para visualizar mejor los textos grandes que devuelve?

**Cambio realizado por la IA:** amplió el selector de ciudades y ajustó el texto del resultado al ancho disponible en [ui_clima.py](pantallas/ui_clima.py); documentó el cambio en este README. La respuesta indicó que se probó el selector en ventanas de 1200 y 720 píxeles y que las nueve pruebas automatizadas continuaron pasando. El código actual contiene esa adaptación de ancho.

**Comprobación actual:** durante esta revisión con IA se ejecutó `python -m unittest -q test_pestanas_beta` y las nueve pruebas pasaron. Esta comprobación automatizada no sustituye abrir la aplicación y revisar visualmente ambas pestañas en el equipo de entrega.

Referencias de formato y parámetros: [Open-Meteo, geocodificación](https://open-meteo.com/en/docs/geocoding-api), [Open-Meteo, pronóstico y códigos WMO](https://open-meteo.com/en/docs), [DolarApi Chile, cotizaciones](https://dolarapi.com/docs/chile/operations/get-cotizaciones).
