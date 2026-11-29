"""Entrada de la aplicación de escritorio EcoTech Solutions."""
from pantallas.ui_sesion import (Aplicacion, MarcoLogin, MarcoPrincipal,
                       VentanaCambiarContrasena)
from pantallas.ui_comun import mostrar_error, probar_conexion, configurar_estilos
from pantallas.ui_crud import (PestanaCRUD, PestanaEmpleados, PestanaAdministradores,
                     PestanaDepartamentos, PestanaProyectos, PestanaRegistros,
                     PestanaUsuarios, texto_estado)
from pantallas.ui_informes import PestanaInformes


def main():
    # [DIAGRAMA] Punto de entrada de la arquitectura. Aplicacion está declarada en
    # pantallas/ui_sesion.py.
    Aplicacion().mainloop()


if __name__ == '__main__':
    main()
