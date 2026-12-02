import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from db import db_cursor

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=int(os.environ.get("SESSION_LIFETIME_MINUTES", "60"))),
)

ACCOUNT_ID = 1
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.remote_addr or "0.0.0.0")[:45]


def get_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def verify_csrf() -> bool:
    token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    return bool(token and secrets.compare_digest(token, session.get("csrf_token", "")))


def login_required(is_api: bool = False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                if is_api:
                    return jsonify({"error": "No autenticado"}), 401
                return redirect(url_for("login"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


@app.after_request
def security_headers(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        if not verify_csrf():
            return render_template("login.html", csrf_token=get_csrf_token(), error="Sesión expirada, intenta nuevamente."), 403

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        ip_addr = get_client_ip()
        since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=LOCKOUT_MINUTES)

        with db_cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS fails FROM login_attempts
                WHERE (ip_address = %s OR username = %s)
                  AND succeeded = 0 AND attempted_at >= %s
                """,
                (ip_addr, username, since),
            )
            if cur.fetchone()["fails"] >= MAX_LOGIN_ATTEMPTS:
                error = f"Demasiados intentos fallidos. Espera {LOCKOUT_MINUTES} minutos."
            else:
                cur.execute(
                    "SELECT id, username, full_name, password_hash, role, is_active FROM binance_users WHERE username = %s",
                    (username,),
                )
                user = cur.fetchone()
                valid = bool(user and user["is_active"] and check_password_hash(user["password_hash"], password))

                cur.execute(
                    "INSERT INTO login_attempts (username, ip_address, succeeded) VALUES (%s, %s, %s)",
                    (username[:64], ip_addr, int(valid)),
                )

                if valid:
                    cur.execute("UPDATE binance_users SET last_login_at = NOW() WHERE id = %s", (user["id"],))
                    session.clear()
                    session.permanent = True
                    session["user_id"] = user["id"]
                    session["username"] = user["username"]
                    session["full_name"] = user["full_name"]
                    session["role"] = user["role"]
                    session["csrf_token"] = secrets.token_hex(32)
                    return redirect(url_for("dashboard"))
                error = "Usuario o contraseña incorrectos."

    return render_template("login.html", csrf_token=get_csrf_token(), error=error)


@app.route("/logout", methods=["POST"])
@login_required()
def logout():
    if not verify_csrf():
        return jsonify({"error": "CSRF inválido"}), 403
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required()
def dashboard():
    return render_template(
        "dashboard.html",
        user_name=session.get("full_name"),
        user_role=session.get("role"),
        csrf_token=get_csrf_token(),
    )


@app.route("/api/overview")
@login_required(is_api=True)
def api_overview():
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT asset,
                   SUM(free_amount) AS free_amount,
                   SUM(locked_amount) AS locked_amount,
                   SUM(freeze_amount) AS freeze_amount,
                   SUM(total_amount) AS total_amount
            FROM wallet_balances
            WHERE account_id = %s AND total_amount > 0
            GROUP BY asset
            ORDER BY total_amount DESC
            """,
            (ACCOUNT_ID,),
        )
        assets = [
            {k: (str(v) if isinstance(v, Decimal) else v) for k, v in row.items()}
            for row in cur.fetchall()
        ]

        cur.execute(
            """
            SELECT wallet_name, usdt_balance, updated_at
            FROM wallet_summaries
            WHERE account_id = %s AND usdt_balance > 0
            ORDER BY usdt_balance DESC
            """,
            (ACCOUNT_ID,),
        )
        wallets = [
            {
                "wallet_name": r["wallet_name"],
                "usdt_balance": str(r["usdt_balance"]),
                "updated_at": r["updated_at"].strftime("%Y-%m-%d %H:%M:%S UTC") if r["updated_at"] else None,
            }
            for r in cur.fetchall()
        ]

        cur.execute(
            "SELECT channel, last_synced_at, status, last_error FROM sync_cursors WHERE account_id = %s",
            (ACCOUNT_ID,),
        )
        cursors = [
            {
                "channel": r["channel"],
                "last_synced_at": r["last_synced_at"].strftime("%Y-%m-%d %H:%M:%S UTC") if r["last_synced_at"] else None,
                "status": r["status"],
                "last_error": r["last_error"],
            }
            for r in cur.fetchall()
        ]

    total_usdt = sum(Decimal(w["usdt_balance"]) for w in wallets)
    return jsonify({"total_usdt": str(total_usdt), "wallets": wallets, "assets": assets, "sync_status": cursors})


@app.route("/api/transactions")
@login_required(is_api=True)
def api_transactions():
    direction = request.args.get("direction", "").upper()
    channel = request.args.get("channel", "").upper()
    asset = request.args.get("asset", "").upper()
    search = request.args.get("q", "").strip()
    page = max(int(request.args.get("page", "1")), 1)
    per_page = min(max(int(request.args.get("per_page", "50")), 10), 200)
    offset = (page - 1) * per_page

    where = ["account_id = %s"]
    params = [ACCOUNT_ID]

    if direction in ("IN", "OUT", "INTERNAL"):
        where.append("direction = %s")
        params.append(direction)
    if channel:
        where.append("source_channel = %s")
        params.append(channel)
    if asset:
        where.append("asset = %s")
        params.append(asset)
    if search:
        like = f"%{search}%"
        where.append("(confirmation_ref LIKE %s OR counterparty_name LIKE %s OR counterparty_identifier LIKE %s OR attributed_entity LIKE %s)")
        params.extend([like, like, like, like])

    where_sql = " AND ".join(where)

    with db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS total FROM transactions WHERE {where_sql}", params)
        total = cur.fetchone()["total"]

        cur.execute(
            f"""
            SELECT id, occurred_at, source_channel, direction, category,
                   asset, amount, fee, net_delta, affects_asset_balance,
                   confirmation_ref, network_or_method, wallet_from, wallet_to,
                   counterparty_name, counterparty_identifier, counterparty_type,
                   attributed_entity, reconciliation_status, status
            FROM transactions
            WHERE {where_sql}
            ORDER BY occurred_at DESC, id DESC
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
        rows = cur.fetchall()

        cur.execute(
            "SELECT asset, SUM(total_amount) AS bal FROM wallet_balances WHERE account_id = %s GROUP BY asset",
            (ACCOUNT_ID,),
        )
        current_balances = {r["asset"]: r["bal"] for r in cur.fetchall()}

        result = []
        for r in rows:
            cur.execute(
                """
                SELECT COALESCE(SUM(net_delta), 0) AS later_delta
                FROM transactions
                WHERE account_id = %s AND asset = %s
                  AND status = 'COMPLETED' AND affects_asset_balance = 1
                  AND (occurred_at > %s OR (occurred_at = %s AND id > %s))
                """,
                (ACCOUNT_ID, r["asset"], r["occurred_at"], r["occurred_at"], r["id"]),
            )
            later_delta = cur.fetchone()["later_delta"]
            est_balance = current_balances.get(r["asset"], Decimal("0")) - later_delta

            actor = r["attributed_entity"] or r["counterparty_name"] or r["counterparty_identifier"] or "Sin identificar (Blockchain)"
            result.append({
                "id": r["id"],
                "occurred_at": r["occurred_at"].strftime("%Y-%m-%d %H:%M:%S UTC"),
                "source_channel": r["source_channel"],
                "direction": r["direction"],
                "category": r["category"],
                "asset": r["asset"],
                "amount": str(r["amount"]),
                "fee": str(r["fee"]),
                "confirmation_ref": r["confirmation_ref"],
                "network_or_method": r["network_or_method"],
                "efectuado_por": actor,
                "counterparty_name": r["counterparty_name"],
                "counterparty_identifier": r["counterparty_identifier"],
                "attributed_entity": r["attributed_entity"],
                "status": r["status"],
                "estimated_balance_after": str(est_balance),
            })

    return jsonify({"total": total, "page": page, "per_page": per_page, "items": result})


@app.route("/api/transactions/<int:tx_id>/attribute", methods=["POST"])
@login_required(is_api=True)
def attribute_transaction(tx_id: int):
    """Permite asignar manualmente el cliente/factura (clave para depósitos blockchain)."""
    if not verify_csrf():
        return jsonify({"error": "CSRF inválido"}), 403
    if session.get("role") != "ADMIN":
        return jsonify({"error": "Solo administradores pueden editar atribuciones"}), 403

    data = request.get_json(silent=True) or {}
    entity = str(data.get("attributed_entity", "")).strip()[:160] or None
    recon = "MANUALLY_MATCHED" if entity else "UNMATCHED"

    with db_cursor() as cur:
        cur.execute(
            """
            SELECT source_channel, counterparty_identifier
            FROM transactions
            WHERE id = %s AND account_id = %s
            """,
            (tx_id, ACCOUNT_ID),
        )
        tx_row = cur.fetchone()
        if not tx_row:
            return jsonify({"error": "Transacción no encontrada"}), 404

        cur.execute(
            """
            UPDATE transactions
            SET attributed_entity = %s, reconciliation_status = %s
            WHERE id = %s AND account_id = %s
            """,
            (entity, recon, tx_id, ACCOUNT_ID),
        )
        updated_count = cur.rowcount

        # Si el canal identifica de forma única a la contraparte/cartera externa,
        # actualizar también todos sus movimientos asociados.
        cp_id = tx_row["counterparty_identifier"]
        if cp_id and tx_row["source_channel"] in ("BINANCE_PAY", "P2P", "CRYPTO_WITHDRAW"):
            cur.execute(
                """
                UPDATE transactions
                SET attributed_entity = %s, reconciliation_status = %s
                WHERE account_id = %s AND source_channel = %s AND counterparty_identifier = %s AND id != %s
                """,
                (entity, recon, ACCOUNT_ID, tx_row["source_channel"], cp_id, tx_id),
            )
            updated_count += cur.rowcount

    return jsonify({"ok": True, "attributed_entity": entity, "updated_count": updated_count})


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5050)
