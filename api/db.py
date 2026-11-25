"""
Capa de Acceso a Base de Datos para Grupo Nouma (Compatible con cPanel HostingSSI).
Soporta:
  1. MySQL / MariaDB en cPanel (DB_ENGINE=mysql) mediante PyMySQL.
  2. SQLite3 integrado en Python (DB_ENGINE=sqlite) para desarrollo local y respaldo automático.
"""
import datetime
import json
import os
import re
import sqlite3
import unicodedata

from auth import hash_password, verify_password
from seed_data import INITIAL_NEWS

API_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(API_DIR, "data")
FALLBACK_JSON_PATH = os.path.join(API_DIR, "noticias_fallback.json")


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:180] or "noticia-grupo-nouma"


def get_db_engine() -> str:
    return os.environ.get("DB_ENGINE", "sqlite").strip().lower()


class DBConnection:
    """Envoltorio unificado para MySQL (PyMySQL) y SQLite3."""

    def __init__(self):
        self.engine = get_db_engine()
        self.conn = None

    def __enter__(self):
        if self.engine == "mysql":
            import pymysql
            import pymysql.cursors

            self.conn = pymysql.connect(
                host=os.environ.get("DB_HOST", "localhost"),
                port=int(os.environ.get("DB_PORT", "3306")),
                user=os.environ.get("DB_USER", "gruponou_noticias"),
                password=os.environ.get("DB_PASSWORD", ""),
                database=os.environ.get("DB_NAME", "gruponou_noticias"),
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,
            )
        else:
            os.makedirs(DATA_DIR, exist_ok=True)
            sqlite_path = os.environ.get("SQLITE_PATH", os.path.join(DATA_DIR, "nouma_portal.sqlite3"))
            self.conn = sqlite3.connect(sqlite_path, timeout=15)
            self.conn.row_factory = sqlite3.Row
        return self

    def execute(self, sql: str, params=()):
        if self.engine == "mysql":
            sql_adapted = sql.replace("?", "%s")
            cur = self.conn.cursor()
            cur.execute(sql_adapted, params)
            return cur
        else:
            cur = self.conn.cursor()
            cur.execute(sql, params)
            return cur

    def fetchall(self, sql: str, params=()):
        cur = self.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        return [dict(r) for r in rows]

    def fetchone(self, sql: str, params=()):
        cur = self.execute(sql, params)
        row = cur.fetchone()
        cur.close()
        return dict(row) if row else None

    def commit(self):
        if self.conn:
            self.conn.commit()

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.conn:
            if exc_type is not None:
                try:
                    self.conn.rollback()
                except Exception:
                    pass
            self.conn.close()


def _serialize_row(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        if isinstance(v, (datetime.date, datetime.datetime)):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def init_db():
    """Inicializa el esquema en MySQL o SQLite y siembra noticias iniciales si está vacío."""
    with DBConnection() as db:
        if db.engine == "mysql":
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS noticias (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    slug VARCHAR(220) NOT NULL UNIQUE,
                    titulo VARCHAR(255) NOT NULL,
                    resumen TEXT NOT NULL,
                    contenido MEDIUMTEXT NOT NULL,
                    categoria VARCHAR(100) NOT NULL,
                    autor VARCHAR(150) NOT NULL DEFAULT 'Grupo Nouma',
                    imagen_principal VARCHAR(255) NOT NULL,
                    destacada TINYINT(1) NOT NULL DEFAULT 0,
                    estado VARCHAR(20) NOT NULL DEFAULT 'publicado',
                    fecha_publicacion DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS administradores (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    usuario VARCHAR(100) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    nombre VARCHAR(150) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS contactos (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    tipo VARCHAR(40) NOT NULL DEFAULT 'comercial',
                    nombre VARCHAR(180) NOT NULL,
                    empresa VARCHAR(180) DEFAULT '',
                    email VARCHAR(180) NOT NULL,
                    telefono VARCHAR(80) NOT NULL,
                    area_interes VARCHAR(120) NOT NULL,
                    mensaje TEXT NOT NULL,
                    estado VARCHAR(30) NOT NULL DEFAULT 'nuevo',
                    ip_origen VARCHAR(64) DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
        else:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS noticias (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL UNIQUE,
                    titulo TEXT NOT NULL,
                    resumen TEXT NOT NULL,
                    contenido TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    autor TEXT NOT NULL DEFAULT 'Grupo Nouma',
                    imagen_principal TEXT NOT NULL,
                    destacada INTEGER NOT NULL DEFAULT 0,
                    estado TEXT NOT NULL DEFAULT 'publicado',
                    fecha_publicacion TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now')),
                    updated_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS administradores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    nombre TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS contactos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tipo TEXT NOT NULL DEFAULT 'comercial',
                    nombre TEXT NOT NULL,
                    empresa TEXT DEFAULT '',
                    email TEXT NOT NULL,
                    telefono TEXT NOT NULL,
                    area_interes TEXT NOT NULL,
                    mensaje TEXT NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'nuevo',
                    ip_origen TEXT DEFAULT '',
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )

        # Verificar administrador inicial
        admin_count = db.fetchone("SELECT COUNT(*) AS total FROM administradores")
        if not admin_count or int(admin_count["total"]) == 0:
            default_user = os.environ.get("NOUMA_ADMIN_USER", "admin")
            default_pass = os.environ.get("NOUMA_ADMIN_PASS", "Nouma2026*Admin")
            db.execute(
                "INSERT INTO administradores (usuario, password_hash, nombre) VALUES (?, ?, ?)",
                (default_user, hash_password(default_pass), "Comunicaciones Grupo Nouma"),
            )

        # Verificar noticias iniciales
        news_count = db.fetchone("SELECT COUNT(*) AS total FROM noticias")
        if not news_count or int(news_count["total"]) == 0:
            for item in INITIAL_NEWS:
                db.execute(
                    """
                    INSERT INTO noticias
                    (slug, titulo, resumen, contenido, categoria, autor, imagen_principal, destacada, estado, fecha_publicacion)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["slug"],
                        item["titulo"],
                        item["resumen"],
                        item["contenido"],
                        item["categoria"],
                        item["autor"],
                        item["imagen_principal"],
                        item["destacada"],
                        item["estado"],
                        item["fecha_publicacion"],
                    ),
                )
        db.commit()

    sync_fallback_json()


def sync_fallback_json():
    """Sincroniza el archivo estático de respaldo para disponibilidad continua."""
    try:
        items = list_news(include_drafts=False, limit=50)
        payload = {
            "status": "ok",
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "noticias": items,
        }
        with open(FALLBACK_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def list_news(categoria: str = "", q: str = "", destacadas_only: bool = False, include_drafts: bool = False, limit: int = 50):
    clauses = []
    params = []

    if not include_drafts:
        clauses.append("estado = ?")
        params.append("publicado")

    if categoria:
        clauses.append("categoria = ?")
        params.append(categoria)

    if destacadas_only:
        clauses.append("destacada = 1")

    if q:
        clauses.append("(titulo LIKE ? OR resumen LIKE ? OR contenido LIKE ?)")
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    limit = max(1, min(int(limit), 100))
    sql = f"SELECT * FROM noticias {where_sql} ORDER BY destacada DESC, fecha_publicacion DESC, id DESC LIMIT {limit}"

    with DBConnection() as db:
        rows = db.fetchall(sql, tuple(params))
    return [_serialize_row(r) for r in rows]


def get_news_detail(slug_or_id: str, include_drafts: bool = False):
    with DBConnection() as db:
        if str(slug_or_id).isdigit():
            row = db.fetchone("SELECT * FROM noticias WHERE id = ?", (int(slug_or_id),))
        else:
            row = db.fetchone("SELECT * FROM noticias WHERE slug = ?", (slug_or_id,))

        if not row:
            return None
        if not include_drafts and row.get("estado") != "publicado":
            return None

        related = db.fetchall(
            "SELECT id, slug, titulo, resumen, categoria, autor, imagen_principal, fecha_publicacion "
            "FROM noticias WHERE estado = ? AND id != ? ORDER BY fecha_publicacion DESC, id DESC LIMIT 3",
            ("publicado", row["id"]),
        )

    return {
        "noticia": _serialize_row(row),
        "relacionadas": [_serialize_row(r) for r in related],
    }


def _unique_slug(db: DBConnection, base_slug: str, exclude_id: int = None) -> str:
    candidate = base_slug
    counter = 2
    while True:
        if exclude_id is not None:
            existing = db.fetchone("SELECT id FROM noticias WHERE slug = ? AND id != ?", (candidate, exclude_id))
        else:
            existing = db.fetchone("SELECT id FROM noticias WHERE slug = ?", (candidate,))
        if not existing:
            return candidate
        candidate = f"{base_slug}-{counter}"
        counter += 1


def create_news(data: dict) -> dict:
    titulo = str(data.get("titulo", "")).strip()
    resumen = str(data.get("resumen", "")).strip()
    contenido = str(data.get("contenido", "")).strip()
    categoria = str(data.get("categoria", "Corporativo")).strip() or "Corporativo"
    autor = str(data.get("autor", "Grupo Nouma")).strip() or "Grupo Nouma"
    imagen = str(data.get("imagen_principal", "assets/images/brand/logo-grupo-nouma.jpeg")).strip() or "assets/images/brand/logo-grupo-nouma.jpeg"
    destacada = 1 if str(data.get("destacada", "0")).lower() in ("1", "true", "on", "si") else 0
    estado = "borrador" if str(data.get("estado", "publicado")).strip().lower() == "borrador" else "publicado"
    fecha = str(data.get("fecha_publicacion", "")).strip() or datetime.date.today().isoformat()
    raw_slug = str(data.get("slug", "")).strip() or titulo

    with DBConnection() as db:
        final_slug = _unique_slug(db, slugify(raw_slug))
        cur = db.execute(
            """
            INSERT INTO noticias
            (slug, titulo, resumen, contenido, categoria, autor, imagen_principal, destacada, estado, fecha_publicacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (final_slug, titulo, resumen, contenido, categoria, autor, imagen, destacada, estado, fecha),
        )
        new_id = cur.lastrowid
        cur.close()
        db.commit()
        created = db.fetchone("SELECT * FROM noticias WHERE id = ?", (new_id,))

    sync_fallback_json()
    return _serialize_row(created)


def update_news(news_id: int, data: dict):
    with DBConnection() as db:
        existing = db.fetchone("SELECT * FROM noticias WHERE id = ?", (news_id,))
        if not existing:
            return None

        titulo = str(data.get("titulo", existing["titulo"])).strip()
        resumen = str(data.get("resumen", existing["resumen"])).strip()
        contenido = str(data.get("contenido", existing["contenido"])).strip()
        categoria = str(data.get("categoria", existing["categoria"])).strip()
        autor = str(data.get("autor", existing["autor"])).strip()
        imagen = str(data.get("imagen_principal", existing["imagen_principal"])).strip() or existing["imagen_principal"]
        if "destacada" in data:
            destacada = 1 if str(data.get("destacada")).lower() in ("1", "true", "on", "si") else 0
        else:
            destacada = existing["destacada"]
        estado = str(data.get("estado", existing["estado"])).strip().lower()
        if estado not in ("publicado", "borrador"):
            estado = existing["estado"]
        fecha = str(data.get("fecha_publicacion", existing["fecha_publicacion"])).strip()

        raw_slug = str(data.get("slug", "")).strip() or titulo
        final_slug = _unique_slug(db, slugify(raw_slug), exclude_id=news_id)

        if db.engine == "sqlite":
            db.execute(
                """
                UPDATE noticias
                SET slug=?, titulo=?, resumen=?, contenido=?, categoria=?, autor=?,
                    imagen_principal=?, destacada=?, estado=?, fecha_publicacion=?, updated_at=datetime('now')
                WHERE id=?
                """,
                (final_slug, titulo, resumen, contenido, categoria, autor, imagen, destacada, estado, fecha, news_id),
            )
        else:
            db.execute(
                """
                UPDATE noticias
                SET slug=?, titulo=?, resumen=?, contenido=?, categoria=?, autor=?,
                    imagen_principal=?, destacada=?, estado=?, fecha_publicacion=?
                WHERE id=?
                """,
                (final_slug, titulo, resumen, contenido, categoria, autor, imagen, destacada, estado, fecha, news_id),
            )
        db.commit()
        updated = db.fetchone("SELECT * FROM noticias WHERE id = ?", (news_id,))

    sync_fallback_json()
    return _serialize_row(updated)


def delete_news(news_id: int) -> bool:
    with DBConnection() as db:
        existing = db.fetchone("SELECT id FROM noticias WHERE id = ?", (news_id,))
        if not existing:
            return False
        db.execute("DELETE FROM noticias WHERE id = ?", (news_id,))
        db.commit()

    sync_fallback_json()
    return True


def authenticate_admin(username: str, password: str):
    with DBConnection() as db:
        row = db.fetchone("SELECT * FROM administradores WHERE usuario = ?", (username.strip(),))
    if not row:
        return None
    if verify_password(password, row["password_hash"]):
        return {"id": row["id"], "usuario": row["usuario"], "nombre": row["nombre"]}
    return None


def update_admin_password(user_id: int, current_password: str, new_password: str) -> bool:
    with DBConnection() as db:
        row = db.fetchone("SELECT * FROM administradores WHERE id = ?", (user_id,))
        if not row or not verify_password(current_password, row["password_hash"]):
            return False
        db.execute(
            "UPDATE administradores SET password_hash = ? WHERE id = ?",
            (hash_password(new_password), user_id),
        )
        db.commit()
    return True


def save_contact(data: dict, ip_origen: str = "") -> dict:
    tipo = str(data.get("tipo", "comercial")).strip().lower()
    if tipo not in ("comercial", "talento"):
        tipo = "comercial"
    nombre = str(data.get("nombre", "")).strip()[:180]
    empresa = str(data.get("empresa", "")).strip()[:180]
    email = str(data.get("email", "")).strip()[:180]
    telefono = str(data.get("telefono", "")).strip()[:80]
    area = str(data.get("area_interes", "General")).strip()[:120]
    mensaje = str(data.get("mensaje", "")).strip()[:4000]

    with DBConnection() as db:
        cur = db.execute(
            """
            INSERT INTO contactos (tipo, nombre, empresa, email, telefono, area_interes, mensaje, ip_origen)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tipo, nombre, empresa, email, telefono, area, mensaje, ip_origen[:64]),
        )
        cid = cur.lastrowid
        cur.close()
        db.commit()
        saved = db.fetchone("SELECT * FROM contactos WHERE id = ?", (cid,))
    return _serialize_row(saved)


def list_contacts(limit: int = 100):
    with DBConnection() as db:
        rows = db.fetchall(
            f"SELECT * FROM contactos ORDER BY id DESC LIMIT {max(1, min(int(limit), 200))}"
        )
    return [_serialize_row(r) for r in rows]


def update_contact_status(contact_id: int, estado: str) -> bool:
    if estado not in ("nuevo", "revisado", "atendido"):
        return False
    with DBConnection() as db:
        db.execute("UPDATE contactos SET estado = ? WHERE id = ?", (estado, contact_id))
        db.commit()
    return True

