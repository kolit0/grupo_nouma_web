"""
API Principal WSGI en Python para Grupo Nouma.
100% compatible con CloudLinux Passenger (Setup Python App) en cPanel de HostingSSI.
Cero dependencias frágiles en C y compatible con Python 3.8 hasta 3.13+.
"""
import base64
import datetime
import email.message
import html
import json
import mimetypes
import os
import re
import smtplib
import ssl
import time
import urllib.parse
import uuid

from auth import (
    TOKEN_TTL_SECONDS,
    check_rate_limit,
    clear_login_attempts,
    create_token,
    get_authenticated_user,
    record_failed_login,
)
from db import (
    authenticate_admin,
    create_news,
    delete_news,
    get_db_engine,
    get_news_detail,
    init_db,
    list_contacts,
    list_news,
    save_contact,
    update_admin_password,
    update_contact_status,
    update_news,
)

API_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(API_DIR, ".."))
IMAGENES_DIR = os.path.join(PROJECT_ROOT, "assets", "images", "news")

MAX_BODY_BYTES = 8 * 1024 * 1024  # 8 MB máx para cargas de imágenes
_CONTACT_RATE_LIMIT = {}


def load_dotenv(env_path: str):
    """Cargador ligero de archivo .env sin librerías externas."""
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except OSError:
        pass


load_dotenv(os.path.join(API_DIR, ".env"))

_DB_INITIALIZED = False


def ensure_db():
    global _DB_INITIALIZED
    if not _DB_INITIALIZED:
        init_db()
        _DB_INITIALIZED = True


def _client_ip(environ) -> str:
    xff = environ.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()
    return environ.get("REMOTE_ADDR", "0.0.0.0")


def _json_response(start_response, status_code: int, payload: dict, extra_headers=None):
    status_map = {
        200: "200 OK",
        201: "201 Created",
        400: "400 Bad Request",
        401: "401 Unauthorized",
        403: "403 Forbidden",
        404: "404 Not Found",
        405: "405 Method Not Allowed",
        413: "413 Payload Too Large",
        429: "429 Too Many Requests",
        500: "500 Internal Server Error",
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    start_response(status_map.get(status_code, f"{status_code} OK"), headers)
    return [body]


def _read_json_body(environ) -> dict:
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if length <= 0:
        return {}
    if length > MAX_BODY_BYTES:
        raise ValueError("PAYLOAD_TOO_LARGE")
    raw = environ["wsgi.input"].read(length)
    content_type = environ.get("CONTENT_TYPE", "").lower()
    if "application/x-www-form-urlencoded" in content_type:
        parsed = urllib.parse.parse_qs(raw.decode("utf-8", errors="replace"))
        return {k: v[0] if len(v) == 1 else v for k, v in parsed.items()}
    return json.loads(raw.decode("utf-8"))


def _sanitize_html_content(raw_html: str) -> str:
    """Elimina etiquetas peligrosas (<script>, <iframe>, <object>, manejadores on*) preservando formato editorial."""
    cleaned = re.sub(r"<\s*(script|iframe|object|embed|form|meta|link)\b[^>]*>.*?<\s*/\s*\1\s*>", "", raw_html, flags=re.I | re.S)
    cleaned = re.sub(r"<\s*(script|iframe|object|embed|meta|link)\b[^>]*/?\s*>", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\son[a-z]+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.I | re.S)
    cleaned = re.sub(r"\son[a-z]+\s*=\s*[^\s>]+", "", cleaned, flags=re.I)
    cleaned = re.sub(r"javascript\s*:", "", cleaned, flags=re.I)
    return cleaned.strip()


def _detect_image_magic(data: bytes):
    """Valida firma binaria real (magic bytes) de imágenes permitidas."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _send_notification_email(contact_record: dict):
    """Envía notificación por SMTP de cPanel si SMTP_HOST y SMTP_USER están configurados."""
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    dest_email = os.environ.get("CONTACT_TO_EMAIL", "info@gruponouma.com").strip()

    if not smtp_host or not smtp_user or not smtp_pass:
        return False

    try:
        smtp_port = int(os.environ.get("SMTP_PORT", "465"))
        msg = email.message.EmailMessage()
        tipo_label = "Postulación Laboral" if contact_record["tipo"] == "talento" else "Consulta Comercial"
        msg["Subject"] = f"[{tipo_label} Web] {contact_record['nombre']} - {contact_record['area_interes']}"
        msg["From"] = smtp_user
        msg["To"] = dest_email
        msg["Reply-To"] = contact_record["email"]

        cuerpo = (
            f"Nueva solicitud recibida en el portal web de Grupo Nouma\n"
            f"==========================================================\n"
            f"Tipo: {tipo_label}\n"
            f"Nombre: {contact_record['nombre']}\n"
            f"Empresa: {contact_record.get('empresa') or 'No especificada'}\n"
            f"Correo: {contact_record['email']}\n"
            f"Teléfono: {contact_record['telefono']}\n"
            f"Área / División: {contact_record['area_interes']}\n\n"
            f"Mensaje:\n{contact_record['mensaje']}\n"
        )
        msg.set_content(cuerpo)

        if smtp_port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=10) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return True
    except Exception:
        return False


def _normalize_route(environ) -> str:
    """Normaliza la ruta tanto para Passenger en subcarpeta /api como en ejecución directa."""
    path = environ.get("PATH_INFO", "")
    if not path:
        req_uri = environ.get("REQUEST_URI", "/")
        path = req_uri.split("?", 1)[0]
    if path.startswith("/api/"):
        path = path[4:]
    elif path == "/api":
        path = "/"
    if not path.startswith("/"):
        path = "/" + path
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return path


def application(environ, start_response):
    """Punto de entrada estándar WSGI para CloudLinux Passenger."""
    try:
        ensure_db()
    except Exception as exc:
        return _json_response(
            start_response,
            500,
            {"status": "error", "message": "Error inicializando base de datos", "detail": str(exc)},
        )

    method = environ.get("REQUEST_METHOD", "GET").upper()
    route = _normalize_route(environ)
    query = urllib.parse.parse_qs(environ.get("QUERY_STRING", ""))

    # 1. Diagnóstico de salud de la API
    if route in ("/", "/health") and method == "GET":
        items = list_news(include_drafts=False, limit=5)
        return _json_response(
            start_response,
            200,
            {
                "status": "ok",
                "service": "Grupo Nouma Python API (Passenger WSGI)",
                "db_engine": get_db_engine(),
                "published_news_count": len(list_news(include_drafts=False, limit=100)),
                "latest_preview": len(items),
                "server_time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            },
        )

    # 2. Autenticación de Administrador
    if route == "/auth/login" and method == "POST":
        ip = _client_ip(environ)
        if not check_rate_limit(ip):
            return _json_response(
                start_response,
                429,
                {"status": "error", "message": "Demasiados intentos fallidos. Intente de nuevo en 5 minutos."},
            )
        try:
            body = _read_json_body(environ)
        except Exception:
            return _json_response(start_response, 400, {"status": "error", "message": "Formato JSON inválido."})

        username = str(body.get("usuario", "")).strip()
        password = str(body.get("password", ""))
        user = authenticate_admin(username, password)
        if not user:
            record_failed_login(ip)
            return _json_response(
                start_response, 401, {"status": "error", "message": "Usuario o contraseña incorrectos."}
            )

        clear_login_attempts(ip)
        token = create_token(user["id"], user["usuario"], user["nombre"])
        is_https = environ.get("wsgi.url_scheme") == "https" or environ.get("HTTP_X_FORWARDED_PROTO") == "https"
        secure_flag = "; Secure" if is_https else ""
        cookie_val = (
            f"nouma_session={token}; Path=/; Max-Age={TOKEN_TTL_SECONDS}; HttpOnly; SameSite=Lax{secure_flag}"
        )
        return _json_response(
            start_response,
            200,
            {"status": "ok", "token": token, "user": user},
            extra_headers=[("Set-Cookie", cookie_val), ("Cache-Control", "no-store")],
        )

    if route == "/auth/logout" and method == "POST":
        cookie_val = "nouma_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
        return _json_response(
            start_response,
            200,
            {"status": "ok", "message": "Sesión cerrada correctamente."},
            extra_headers=[("Set-Cookie", cookie_val), ("Cache-Control", "no-store")],
        )

    if route == "/auth/me" and method == "GET":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(
                start_response, 401, {"status": "error", "message": "Sesión no autenticada."}, extra_headers=[("Cache-Control", "no-store")]
            )
        return _json_response(
            start_response,
            200,
            {"status": "ok", "user": {"id": user["uid"], "usuario": user["usr"], "nombre": user["nom"]}},
            extra_headers=[("Cache-Control", "no-store")],
        )

    if route == "/auth/password" and method == "POST":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(start_response, 401, {"status": "error", "message": "No autorizado."})
        try:
            body = _read_json_body(environ)
        except Exception:
            return _json_response(start_response, 400, {"status": "error", "message": "Solicitud inválida."})

        curr_pw = str(body.get("current_password", ""))
        new_pw = str(body.get("new_password", ""))
        if len(new_pw) < 8:
            return _json_response(
                start_response, 400, {"status": "error", "message": "La nueva contraseña debe tener mínimo 8 caracteres."}
            )
        if not update_admin_password(int(user["uid"]), curr_pw, new_pw):
            return _json_response(
                start_response, 400, {"status": "error", "message": "La contraseña actual no es correcta."}
            )
        return _json_response(start_response, 200, {"status": "ok", "message": "Contraseña actualizada con éxito."})

    # 3. Carga segura de imágenes para Noticias
    if route == "/upload" and method == "POST":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
        try:
            body = _read_json_body(environ)
        except ValueError as e:
            if str(e) == "PAYLOAD_TOO_LARGE":
                return _json_response(start_response, 413, {"status": "error", "message": "La imagen supera el límite de 8 MB."})
            return _json_response(start_response, 400, {"status": "error", "message": "Datos de imagen inválidos."})

        data_url = str(body.get("data_url", ""))
        if "," in data_url:
            data_url = data_url.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(data_url)
        except Exception:
            return _json_response(start_response, 400, {"status": "error", "message": "Codificación Base64 inválida."})

        if len(raw_bytes) < 32 or len(raw_bytes) > 6 * 1024 * 1024:
            return _json_response(start_response, 400, {"status": "error", "message": "El tamaño de imagen debe ser menor a 6 MB."})

        ext = _detect_image_magic(raw_bytes)
        if not ext:
            return _json_response(
                start_response, 400, {"status": "error", "message": "Formato no permitido. Use JPG, PNG o WebP."}
            )

        os.makedirs(IMAGENES_DIR, exist_ok=True)
        filename = f"noticia-{datetime.date.today().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}{ext}"
        dest_path = os.path.join(IMAGENES_DIR, filename)
        with open(dest_path, "wb") as f:
            f.write(raw_bytes)

        return _json_response(
            start_response,
            201,
            {"status": "ok", "path": f"assets/images/news/{filename}", "filename": filename},
        )

    # 4. Endpoints públicos y administrativos de Noticias
    if route == "/noticias" and method == "GET":
        categoria = query.get("categoria", [""])[0].strip()
        q = query.get("q", [""])[0].strip()
        destacadas = query.get("destacadas", ["0"])[0] in ("1", "true")
        want_drafts = query.get("incluir_borradores", ["0"])[0] in ("1", "true")
        try:
            limit = int(query.get("limit", ["50"])[0])
        except ValueError:
            limit = 50

        include_drafts = False
        if want_drafts and get_authenticated_user(environ):
            include_drafts = True

        items = list_news(
            categoria=categoria,
            q=q,
            destacadas_only=destacadas,
            include_drafts=include_drafts,
            limit=limit,
        )
        return _json_response(start_response, 200, {"status": "ok", "noticias": items})

    if route == "/noticias" and method == "POST":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
        try:
            body = _read_json_body(environ)
        except Exception:
            return _json_response(start_response, 400, {"status": "error", "message": "Datos JSON inválidos."})

        titulo = str(body.get("titulo", "")).strip()
        resumen = str(body.get("resumen", "")).strip()
        contenido = _sanitize_html_content(str(body.get("contenido", "")))
        if not titulo or not resumen or not contenido:
            return _json_response(
                start_response, 400, {"status": "error", "message": "Título, resumen y contenido son obligatorios."}
            )
        body["contenido"] = contenido
        created = create_news(body)
        return _json_response(start_response, 201, {"status": "ok", "noticia": created})

    # Detalle, Edición y Eliminación de Noticia: /noticias/<slug_or_id>
    m_news = re.match(r"^/noticias/([^/]+)(?:/(update|delete))?$", route)
    if m_news:
        identifier = urllib.parse.unquote(m_news.group(1))
        sub_action = m_news.group(2)

        if method == "GET" and not sub_action:
            include_drafts = bool(get_authenticated_user(environ))
            detail = get_news_detail(identifier, include_drafts=include_drafts)
            if not detail:
                return _json_response(start_response, 404, {"status": "error", "message": "Noticia no encontrada."})
            return _json_response(start_response, 200, {"status": "ok", **detail})

        if (method == "PUT" and not sub_action) or (method == "POST" and sub_action == "update"):
            user = get_authenticated_user(environ)
            if not user:
                return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
            if not identifier.isdigit():
                return _json_response(start_response, 400, {"status": "error", "message": "ID numérico requerido."})
            try:
                body = _read_json_body(environ)
            except Exception:
                return _json_response(start_response, 400, {"status": "error", "message": "Datos JSON inválidos."})

            if "contenido" in body:
                body["contenido"] = _sanitize_html_content(str(body["contenido"]))
            updated = update_news(int(identifier), body)
            if not updated:
                return _json_response(start_response, 404, {"status": "error", "message": "Noticia no encontrada."})
            return _json_response(start_response, 200, {"status": "ok", "noticia": updated})

        if (method == "DELETE" and not sub_action) or (method == "POST" and sub_action == "delete"):
            user = get_authenticated_user(environ)
            if not user:
                return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
            if not identifier.isdigit():
                return _json_response(start_response, 400, {"status": "error", "message": "ID numérico requerido."})
            ok = delete_news(int(identifier))
            if not ok:
                return _json_response(start_response, 404, {"status": "error", "message": "Noticia no encontrada."})
            return _json_response(start_response, 200, {"status": "ok", "message": "Noticia eliminada correctamente."})

    # 5. Formulario de Contacto Comercial y Postulación ("Trabaja con Nosotros")
    if route == "/contacto" and method == "POST":
        ip = _client_ip(environ)
        now = time.time()
        last_sent = _CONTACT_RATE_LIMIT.get(ip, 0)
        if now - last_sent < 10:
            return _json_response(
                start_response, 429, {"status": "error", "message": "Por favor espere unos segundos antes de enviar otra solicitud."}
            )

        try:
            body = _read_json_body(environ)
        except Exception:
            return _json_response(start_response, 400, {"status": "error", "message": "Datos de formulario inválidos."})

        # Honeypot anti-bots
        if str(body.get("website_url", "")).strip():
            return _json_response(start_response, 200, {"status": "ok", "message": "Solicitud recibida."})

        nombre = html.escape(str(body.get("nombre", "")).strip())
        email_addr = str(body.get("email", "")).strip()
        telefono = html.escape(str(body.get("telefono", "")).strip())
        mensaje = html.escape(str(body.get("mensaje", "")).strip())

        if not nombre or not email_addr or not telefono or not mensaje:
            return _json_response(
                start_response, 400, {"status": "error", "message": "Por favor complete todos los campos requeridos."}
            )
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_addr):
            return _json_response(
                start_response, 400, {"status": "error", "message": "Ingrese un correo electrónico válido."}
            )

        saved = save_contact(
            {
                "tipo": body.get("tipo", "comercial"),
                "nombre": nombre,
                "empresa": html.escape(str(body.get("empresa", "")).strip()),
                "email": email_addr,
                "telefono": telefono,
                "area_interes": html.escape(str(body.get("area_interes", "Atención Comercial")).strip()),
                "mensaje": mensaje,
            },
            ip_origen=ip,
        )
        _CONTACT_RATE_LIMIT[ip] = now
        email_sent = _send_notification_email(saved)
        return _json_response(
            start_response,
            201,
            {
                "status": "ok",
                "message": "¡Hemos recibido su mensaje correctamente! Nuestro equipo se pondrá en contacto a la brevedad.",
                "email_dispatched": email_sent,
                "id": saved["id"],
            },
        )

    if route == "/contactos" and method == "GET":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
        return _json_response(start_response, 200, {"status": "ok", "contactos": list_contacts()})

    m_contact = re.match(r"^/contactos/(\d+)/estado$", route)
    if m_contact and method == "POST":
        user = get_authenticated_user(environ)
        if not user:
            return _json_response(start_response, 401, {"status": "error", "message": "Autenticación requerida."})
        body = _read_json_body(environ)
        estado = str(body.get("estado", "")).strip().lower()
        if not update_contact_status(int(m_contact.group(1)), estado):
            return _json_response(start_response, 400, {"status": "error", "message": "Estado no válido."})
        return _json_response(start_response, 200, {"status": "ok"})

    return _json_response(start_response, 404, {"status": "error", "message": f"Ruta API no encontrada: {route}"})


# ==============================================================================
# Servidor de Desarrollo Local Integrado (sirve Web Estática + API /api/*)
# Uso local: python api/app.py
# ==============================================================================
def _dev_router(environ, start_response):
    path = environ.get("PATH_INFO", "/")
    if path == "/api" or path.startswith("/api/"):
        return application(environ, start_response)

    rel_path = urllib.parse.unquote(path.lstrip("/"))
    if not rel_path or rel_path.endswith("/"):
        rel_path = os.path.join(rel_path, "index.html")

    full_path = os.path.abspath(os.path.join(PROJECT_ROOT, rel_path))
    if not full_path.startswith(PROJECT_ROOT) or not os.path.isfile(full_path):
        start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
        return [b"404 Archivo no encontrado"]

    ctype, _ = mimetypes.guess_type(full_path)
    with open(full_path, "rb") as f:
        data = f.read()
    start_response(
        "200 OK",
        [
            ("Content-Type", ctype or "application/octet-stream"),
            ("Content-Length", str(len(data))),
        ],
    )
    return [data]


if __name__ == "__main__":
    from wsgiref.simple_server import make_server

    ensure_db()
    port = int(os.environ.get("PORT", "8080"))
    print(f"Servidor Grupo Nouma activo en http://127.0.0.1:{port}")
    with make_server("127.0.0.1", port, _dev_router) as httpd:
        httpd.serve_forever()

