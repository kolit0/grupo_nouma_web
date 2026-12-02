import getpass
from werkzeug.security import generate_password_hash
from db import db_cursor


def main():
    username = input("Usuario (ej. admin_tesoreria): ").strip()
    full_name = input("Nombre completo: ").strip()
    role = input("Rol [ADMIN / VIEWER] (default ADMIN): ").strip().upper() or "ADMIN"
    if role not in ("ADMIN", "VIEWER"):
        raise SystemExit("Rol inválido. Usa ADMIN o VIEWER.")

    password = getpass.getpass("Contraseña (mínimo 10 caracteres): ")
    if len(password) < 10:
        raise SystemExit("La contraseña debe tener al menos 10 caracteres.")

    pw_hash = generate_password_hash(password)
    with db_cursor() as cur:
        cur.execute(
            """
            INSERT INTO binance_users (username, full_name, password_hash, role)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE full_name = %s, password_hash = %s, role = %s, is_active = 1
            """,
            (username, full_name, pw_hash, role, full_name, pw_hash, role),
        )
    print(f"Usuario '{username}' ({role}) creado/actualizado correctamente.")


if __name__ == "__main__":
    main()
