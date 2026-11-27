from django.apps import AppConfig
from django.db.models.signals import post_migrate


def auto_ensure_columns(sender, **kwargs):
    """Auto-asegurar la columna codigo_empleado en cPanel/Passenger si la tabla existe."""
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            if connection.vendor == 'sqlite':
                cursor.execute("PRAGMA table_info(empleados);")
                cols = [row[1] for row in cursor.fetchall()]
                if cols and 'codigo_empleado' not in cols:
                    cursor.execute("ALTER TABLE empleados ADD COLUMN codigo_empleado varchar(50) NULL;")
            elif connection.vendor in ('mysql', 'mariadb'):
                cursor.execute("SHOW COLUMNS FROM empleados LIKE 'codigo_empleado';")
                if not cursor.fetchone():
                    cursor.execute("ALTER TABLE empleados ADD COLUMN codigo_empleado VARCHAR(50) NULL;")
            elif connection.vendor == 'postgresql':
                cursor.execute(
                    "SELECT 1 FROM information_schema.columns WHERE table_name = 'empleados' AND column_name = 'codigo_empleado';"
                )
                if not cursor.fetchone():
                    cursor.execute("ALTER TABLE empleados ADD COLUMN codigo_empleado VARCHAR(50) NULL;")
    except Exception:
        pass


class EmpleadosConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'empleados'

    def ready(self):
        post_migrate.connect(auto_ensure_columns, sender=self)
