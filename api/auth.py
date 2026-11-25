"""
 Módulo de Seguridad y Autenticación para la API de Grupo Nouma.
 Implementa PBKDF2-HMAC-SHA256 para contraseñas y tokens firmados HMAC-SHA256
 compatibles con múltiples procesos CloudLinux Passenger en cPanel.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from http.cookies import SimpleCookie

PBKDF2_ITERATIONS = 260_000
TOKEN_TTL_SECONDS = 60 * 60 * 12  # 12 horas

# Control básico anti fuerza bruta en memoria por IP
_LOGIN_ATTEMPTS = {}
MAX_ATTEMPTS = 6
LOCKOUT_SECONDS = 300


def get_secret_key() -> bytes:
    """Obtiene la clave secreta del entorno o genera una clave persistente local."""
    env_key = os.environ.get("NOUMA_SECRET_KEY", "").strip()
    if env_key:
        return env_key.encode("utf-8")

    key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", ".secret_key")
    os.makedirs(os.path.dirname(key_file), exist_ok=True)
    if os.path.exists(key_file):
        with open(key_file, "rb") as f:
            data = f.read().strip()
            if len(data) >= 32:
                return data

    generated = secrets.token_hex(32).encode("utf-8")
    try:
        with open(key_file, "wb") as f:
            f.write(generated)
    except OSError:
        pass
    return generated


def hash_password(password: str, salt: str = None) -> str:
    """Genera un hash seguro PBKDF2-HMAC-SHA256 con sal aleatoria."""
    if not salt:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica una contraseña contra su hash almacenado en tiempo constante."""
    try:
        algo, iterations_str, salt, digest_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        )
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def create_token(user_id: int, username: str, nombre: str) -> str:
    """Crea un token firmado HMAC-SHA256 sin dependencias externas."""
    payload = {
        "uid": user_id,
        "usr": username,
        "nom": nombre,
        "iat": int(time.time()),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("ascii").rstrip("=")
    sig = hmac.new(get_secret_key(), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_token(token: str):
    """Verifica la firma y vigencia de un token. Retorna dict de usuario o None."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(
            get_secret_key(), payload_b64.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None

        padding = "=" * (-len(payload_b64) % 4)
        payload_bytes = base64.urlsafe_b64decode(payload_b64 + padding)
        payload = json.loads(payload_bytes.decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_authenticated_user(environ):
    """Extrae y valida el token desde encabezado Authorization o Cookie HttpOnly."""
    auth_header = environ.get("HTTP_AUTHORIZATION", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        user = verify_token(token)
        if user:
            return user

    raw_cookie = environ.get("HTTP_COOKIE", "")
    if raw_cookie:
        cookie = SimpleCookie()
        try:
            cookie.load(raw_cookie)
            if "nouma_session" in cookie:
                user = verify_token(cookie["nouma_session"].value)
                if user:
                    return user
        except Exception:
            pass
    return None


def check_rate_limit(ip: str) -> bool:
    """Retorna True si la IP puede intentar login; False si está bloqueada."""
    now = time.time()
    entry = _LOGIN_ATTEMPTS.get(ip)
    if not entry:
        return True
    attempts, last_time = entry
    if now - last_time > LOCKOUT_SECONDS:
        _LOGIN_ATTEMPTS.pop(ip, None)
        return True
    return attempts < MAX_ATTEMPTS


def record_failed_login(ip: str):
    now = time.time()
    attempts, last_time = _LOGIN_ATTEMPTS.get(ip, (0, now))
    if now - last_time > LOCKOUT_SECONDS:
        attempts = 0
    _LOGIN_ATTEMPTS[ip] = (attempts + 1, now)


def clear_login_attempts(ip: str):
    _LOGIN_ATTEMPTS.pop(ip, None)

