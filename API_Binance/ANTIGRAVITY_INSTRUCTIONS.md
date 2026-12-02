# Contexto e Instrucciones para Agente IA (Antigravity) — Proyecto `API_Binance`

## 1. Regla estricta de alcance (Scope)
- Trabaja **EXCLUSIVAMENTE** dentro de la carpeta `API_Binance/`.
- **NO audites, NO modifiques y NO refactorices** ningún archivo fuera de `API_Binance/` (no tocar `api/`, `Crud-Nouma/`, `Identiti/`, `roundcube/`, `index.html`, `News/`, etc.).

## 2. Objetivo del módulo
Construir y mantener un panel corporativo de consulta de tesorería de Binance para **Grupo Nouma**, desplegado en **cPanel** (Python + Passenger WSGI + MySQL), que muestre:
1. **Todas las entradas (ingresos)** y **todas las salidas (egresos)** provenientes de **todos los canales** de Binance.
2. **Saldo actual consolidado** de la cuenta (por billetera y por activo).
3. En cada transacción: **quién efectuó la operación**, **número de confirmación (`confirmation_ref`)**, monto, comisión y **saldo resultante estimado** tras el movimiento.
4. **Acceso protegido mediante login de seguridad** antes de visualizar cualquier dato o llamar a cualquier endpoint interno `/api/*`.

## 3. Restricciones arquitectónicas obligatorias
- **Cero llamadas directas a Binance desde la web (`app.py`):** La aplicación Flask lee **exclusivamente** de MySQL en cPanel para evitar bloqueos por *rate limit* (`HTTP 429`).
- **Sincronización desacoplada por Cron Jobs (`sync_worker.py`):** Es el único script que consulta la API de Binance con firma `HMAC-SHA256`, sincronización previa de reloj (`/api/v3/time` para evitar `-1021`), bloqueo de concurrencia `fcntl` y ventanas con solapamiento para actualizar estados (`PENDING -> COMPLETED`).
- **Permisos de API Key:** Solo lectura (`Enable Reading`). Nunca programar endpoints de retiro, trading o transferencia saliente.
- **Compatibilidad 100% cPanel:**
  - Base de datos **MySQL / MariaDB** (usar `DECIMAL(28,8)`, `DATETIME(3)` UTC, `LONGTEXT`, `ENGINE=InnoDB`). Nunca introducir sintaxis exclusiva de PostgreSQL.
  - Despliegue mediante **Setup Python App (Phusion Passenger)** usando `passenger_wsgi.py` con `application`.
  - Mantener `.htaccess` bloqueando acceso HTTP directo a `.env`, `.py`, `.sql` y `.lock`.

## 4. Endpoints de Binance que cubre el worker (`binance_client.py` + `sync_worker.py`)
- **Entradas/Salidas externas:**
  - `GET /sapi/v1/capital/deposit/hisrec` (Depósitos cripto — solo entradas).
  - `GET /sapi/v1/capital/withdraw/history` (Retiros cripto — solo salidas).
  - `GET /sapi/v1/pay/transactions` (Binance Pay — monto positivo = `IN`, negativo = `OUT`; incluye `payerInfo`/`receiverInfo`).
  - `GET /sapi/v1/c2c/orderMatch/listUserOrderHistory` (P2P — `tradeType=BUY` es `IN`, `SELL` es `OUT`; incluye `counterPartNickName`).
  - `GET /sapi/v1/fiat/orders` y `GET /sapi/v1/fiat/payments` (Peso alto 45,000; controlados por `ENABLE_FIAT_SYNC` en `.env`).
  - `GET /sapi/v1/asset/assetDividend` (Dividendos/distribuciones).
- **Cambios e internas (trazabilidad sin conteo doble):**
  - `GET /sapi/v1/convert/tradeFlow` (2 filas con mismo `correlation_id`: `OUT` + `IN`, `affects_net_cashflow = 0`, `affects_asset_balance = 1`).
  - `GET /sapi/v1/asset/transfer` (Transferencias internas entre Spot y Fondos: `direction = 'INTERNAL'`, `affects_net_cashflow = 0`, `affects_asset_balance = 0`, `net_delta = 0`).
- **Saldos actuales (fuente de verdad en `wallet_balances` y `wallet_summaries`):**
  - `GET /sapi/v1/asset/wallet/balance?quoteAsset=USDT`
  - `POST /sapi/v3/asset/getUserAsset` (Spot)
  - `POST /sapi/v1/asset/get-funding-asset` (Fondos: Pay y P2P)
  - `GET /sapi/v1/simple-earn/flexible/position` y `locked/position` (controlados por `ENABLE_EARN_SYNC`).

## 5. Reglas críticas de integridad contable y datos
1. **Anti-duplicación de transacciones:** Toda inserción en `transactions` debe usar `ON DUPLICATE KEY UPDATE` apoyado en `UNIQUE (account_id, source_channel, external_id)`.
2. **Anti-duplicación de saldo:** El saldo actual en el dashboard **nunca se suma desde `transactions`**, se lee directo de `wallet_balances` (reseteando previamente a 0 los activos liquidados en cada sync atómico).
3. **Retención histórica permanente:** Binance expira historiales vía API (6 meses P2P, 18 meses Pay). Siempre guardar la respuesta cruda en `transactions.raw_payload` y mantener `balance_snapshots` horarios.
4. **Identidad de quien efectúa el pago:** Binance Pay entrega nombre/ID y P2P entrega apodo; pero **depósitos blockchain NO traen nombre del cliente** (solo `txId` y opcionalmente `sourceAddress`). Por ello existe `attributed_entity` + `reconciliation_status` editables por rol `ADMIN` vía `POST /api/transactions/<id>/attribute`.
5. **Precisión numérica:** Usar siempre `Decimal` en Python y `DECIMAL(28,8)` en MySQL. Jamás usar `float`.

## 6. Requisitos de seguridad obligatorios
- Login con `werkzeug.security` (`generate_password_hash` / `check_password_hash`), cookies `HttpOnly`, `SameSite=Lax`, `Secure` (configurable vía `.env` para pruebas locales).
- Bloqueo por fuerza bruta usando la tabla `login_attempts` (5 fallos en 15 minutos).
- Protección CSRF en todos los `POST` (`/login`, `/logout`, `/api/transactions/<id>/attribute`).
- Escape HTML en todo renderizado dinámico en el frontend (sin inyección XSS) y consultas SQL 100% parametrizadas.
- Respetar subrutas de Passenger usando siempre `url_for(...)` en plantillas Jinja2.

## 7. Posibles mejoras futuras permitidas (si el usuario las solicita)
- Exportación a CSV/Excel filtrada por fecha y canal (respetando `affects_net_cashflow`).
- Paginación visual completa en `dashboard.html` (ya soportada por `page` y `per_page` en `/api/transactions`).
- Adaptación visual a la identidad gráfica de Grupo Nouma (`assets/images/brand/`), manteniendo el módulo autocontenido dentro de `API_Binance/`.
- Alerta diaria de cuadre contable comparando `balance_snapshots` contra la suma de `net_delta`.
