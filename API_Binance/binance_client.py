import hashlib
import hmac
import time
from urllib.parse import urlencode
import requests


class BinanceAPIError(Exception):
    pass


class BinanceClient:
    BASE_URL = "https://api.binance.com"

    def __init__(self, api_key: str, api_secret: str, timeout: int = 20):
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})
        self.time_offset_ms = 0
        self.sync_server_time()

    def sync_server_time(self):
        """Evita errores -1021 ajustando desfase horario con el servidor de Binance."""
        try:
            resp = self.session.get(f"{self.BASE_URL}/api/v3/time", timeout=10)
            resp.raise_for_status()
            server_time = resp.json()["serverTime"]
            self.time_offset_ms = server_time - int(time.time() * 1000)
        except Exception:
            self.time_offset_ms = 0

    def _signed_request(self, method: str, endpoint: str, params: dict | None = None):
        payload = {k: v for k, v in (params or {}).items() if v is not None}
        payload["timestamp"] = int(time.time() * 1000) + self.time_offset_ms
        payload["recvWindow"] = 10000

        query_string = urlencode(payload)
        signature = hmac.new(
            self.api_secret,
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        url = f"{self.BASE_URL}{endpoint}?{query_string}&signature={signature}"
        resp = self.session.request(method, url, timeout=self.timeout)

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "60")
            raise BinanceAPIError(f"Rate limit alcanzado (429). Reintentar en {retry_after}s.")
        if resp.status_code == 451:
            raise BinanceAPIError("HTTP 451: Restricción geográfica en la IP del servidor cPanel.")
        if resp.status_code >= 400:
            raise BinanceAPIError(f"HTTP {resp.status_code} en {endpoint}: {resp.text}")

        return resp.json()

    # --- Entradas y Salidas ---
    def get_crypto_deposits(self, start_ms: int, end_ms: int):
        return self._signed_request(
            "GET",
            "/sapi/v1/capital/deposit/hisrec",
            {"startTime": start_ms, "endTime": end_ms, "limit": 1000},
        )

    def get_crypto_withdrawals(self, start_ms: int, end_ms: int):
        return self._signed_request(
            "GET",
            "/sapi/v1/capital/withdraw/history",
            {"startTime": start_ms, "endTime": end_ms, "limit": 1000},
        )

    def get_binance_pay(self, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/pay/transactions",
            {"startTime": start_ms, "endTime": end_ms, "limit": 100},
        )
        return res.get("data", []) if isinstance(res, dict) else []

    def get_p2p_orders(self, trade_type: str, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/c2c/orderMatch/listUserOrderHistory",
            {
                "tradeType": trade_type,  # 'BUY' o 'SELL'
                "startTimestamp": start_ms,
                "endTimestamp": end_ms,
                "rows": 100,
                "page": 1,
            },
        )
        return res.get("data", []) if isinstance(res, dict) else []

    def get_convert_history(self, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/convert/tradeFlow",
            {"startTime": start_ms, "endTime": end_ms, "limit": 1000},
        )
        return res.get("list", []) if isinstance(res, dict) else []

    def get_internal_transfers(self, transfer_type: str, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/asset/transfer",
            {"type": transfer_type, "startTime": start_ms, "endTime": end_ms, "size": 100},
        )
        return res.get("rows", []) if isinstance(res, dict) else []

    def get_dividends(self, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/asset/assetDividend",
            {"startTime": start_ms, "endTime": end_ms, "limit": 500},
        )
        return res.get("rows", []) if isinstance(res, dict) else []

    def get_fiat_orders(self, tx_type: int, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/fiat/orders",
            {"transactionType": tx_type, "beginTime": start_ms, "endTime": end_ms, "rows": 500},
        )
        return res.get("data", []) if isinstance(res, dict) else []

    def get_fiat_payments(self, tx_type: int, start_ms: int, end_ms: int):
        res = self._signed_request(
            "GET",
            "/sapi/v1/fiat/payments",
            {"transactionType": tx_type, "beginTime": start_ms, "endTime": end_ms, "rows": 500},
        )
        return res.get("data", []) if isinstance(res, dict) else []

    # --- Saldos actuales ---
    def get_wallet_summary_usdt(self):
        return self._signed_request("GET", "/sapi/v1/asset/wallet/balance", {"quoteAsset": "USDT"})

    def get_spot_assets(self):
        return self._signed_request("POST", "/sapi/v3/asset/getUserAsset", {})

    def get_funding_assets(self):
        return self._signed_request("POST", "/sapi/v1/asset/get-funding-asset", {})

    def get_earn_flexible(self):
        res = self._signed_request("GET", "/sapi/v1/simple-earn/flexible/position", {"size": 100})
        return res.get("rows", []) if isinstance(res, dict) else []

    def get_earn_locked(self):
        res = self._signed_request("GET", "/sapi/v1/simple-earn/locked/position", {"size": 100})
        return res.get("rows", []) if isinstance(res, dict) else []
