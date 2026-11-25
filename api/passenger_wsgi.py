"""
Punto de entrada CloudLinux Passenger WSGI para cPanel (HostingSSI)
===================================================================
Configuración en cPanel -> Setup Python App:
  - Python Version: 3.10 / 3.11 / 3.12+
  - Application Root: public_html/api (o api)
  - Application URL: api (o gruponouma.com/api)
  - Application Startup File: passenger_wsgi.py
  - Application Entry Point: application
"""
import os
import sys
import traceback

API_DIR = os.path.dirname(os.path.abspath(__file__))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

_startup_error = None
try:
    from app import application as _real_app
except Exception:
    _startup_error = traceback.format_exc()


def application(environ, start_response):
    if _startup_error:
        # Diagnóstico amigable si hay fallo de importación, librería faltante o base de datos
        body = (
            "ERROR 500 AL INICIAR PYTHON WSGI EN CPANEL:\n"
            "============================================\n\n"
            f"{_startup_error}\n\n"
            "Sugerencias:\n"
            "1. Verifique en Setup Python App haber ejecutado 'Run Pip Install' sobre requirements.txt\n"
            "2. Verifique en Environment variables los datos de DB_ENGINE, DB_NAME, DB_USER y DB_PASSWORD\n"
            "3. Haga clic en el botón 'Restart' de la aplicación Python en cPanel."
        ).encode("utf-8")
        start_response(
            "500 Internal Server Error",
            [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]

    return _real_app(environ, start_response)


