"""
Punto de Entrada CloudLinux Passenger WSGI para Django en cPanel (HostingSSI).
=============================================================================
Configuración en cPanel -> Setup Python App:
  - Python Version: 3.10 / 3.11 / 3.12+ (o 3.9+)
  - Application Root: Identiti (o Crud-Nouma/Crud-Nouma)
  - Application URL: Identiti (o carnets.gruponouma.com)
  - Application Startup File: passenger_wsgi.py
  - Application Entry Point: application
"""
import os
import sys
import traceback

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project_core.settings")

_startup_error = None
try:
    from django.core.wsgi import get_wsgi_application
    _real_application = get_wsgi_application()
    try:
        from empleados.apps import auto_ensure_columns
        auto_ensure_columns(None)
    except Exception:
        pass
except Exception:
    _startup_error = traceback.format_exc()


def application(environ, start_response):
    if _startup_error:
        body = (
            "ERROR 500 AL INICIAR DJANGO WSGI EN CPANEL (SISTEMA IDENTITI):\n"
            "==============================================================\n\n"
            f"{_startup_error}\n\n"
            "Verificaciones recomendadas en cPanel -> Setup Python App:\n"
            "1. Haga clic en 'Run Pip Install' sobre requirements.txt (instala Django, Pillow, qrcode, PyMySQL).\n"
            "2. Verifique que 'Application startup file' sea 'passenger_wsgi.py' y 'Application entry point' sea 'application'.\n"
            "3. En Environment variables, si usa MySQL defina DB_ENGINE=mysql, o déjelo vacío para usar SQLite automático.\n"
            "4. Haga clic en el botón 'Restart' de la aplicación Python."
        ).encode("utf-8")
        start_response(
            "500 Internal Server Error",
            [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]

    return _real_application(environ, start_response)
