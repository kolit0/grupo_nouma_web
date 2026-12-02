import argparse
import fcntl
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from binance_client import BinanceClient
from db import db_cursor

ACCOUNT_ID = 1


def ms_to_dt(ms_val) -> datetime:
    return datetime.fromtimestamp(int(ms_val) / 1000.0, tz=timezone.utc).replace(tzinfo=None)


def dt_to_ms(dt: datetime) -> int:
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1000)


def parse_withdraw_time(val) -> datetime:
    if isinstance(val, (int, float)):
        return ms_to_dt(val)
    return datetime.strptime(str(val), "%Y-%m-%d %H:%M:%S")


def dec(val) -> Decimal:
    return Decimal(str(val or "0"))


def upsert_transaction(cur, tx: dict):
    sql = """
        INSERT INTO transactions (
            account_id, source_channel, external_id, correlation_id,
            direction, category, affects_net_cashflow, affects_asset_balance,
            asset, amount, fee, fee_asset, net_delta,
            confirmation_ref, network_or_method, wallet_from, wallet_to,
            counterparty_name, counterparty_identifier, counterparty_type,
            status, occurred_at, raw_payload
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            status = %s,
            confirmation_ref = IF(%s != '', %s, confirmation_ref),
            fee = %s,
            net_delta = %s,
            counterparty_name = COALESCE(%s, counterparty_name),
            counterparty_identifier = COALESCE(%s, counterparty_identifier),
            raw_payload = %s
    """
    raw = json.dumps(tx["raw_payload"], ensure_ascii=False)
    ref = str(tx["confirmation_ref"] or "")
    cur.execute(
        sql,
        (
            ACCOUNT_ID, tx["source_channel"], str(tx["external_id"]), tx.get("correlation_id"),
            tx["direction"], tx["category"], int(tx["affects_net_cashflow"]), int(tx["affects_asset_balance"]),
            tx["asset"], tx["amount"], tx["fee"], tx.get("fee_asset"), tx["net_delta"],
            ref, tx.get("network_or_method"), tx.get("wallet_from"), tx.get("wallet_to"),
            tx.get("counterparty_name"), tx.get("counterparty_identifier"), tx.get("counterparty_type", "UNKNOWN"),
            tx["status"], tx["occurred_at"], raw,
            # ON DUPLICATE KEY UPDATE
            tx["status"], ref, ref, tx["fee"], tx["net_delta"],
            tx.get("counterparty_name"), tx.get("counterparty_identifier"), raw,
        ),
    )


def get_window(cur, channel: str, default_days: int, overlap_minutes: int = 30):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cur.execute(
        "SELECT last_synced_at FROM sync_cursors WHERE account_id = %s AND channel = %s",
        (ACCOUNT_ID, channel),
    )
    row = cur.fetchone()
    if row and row["last_synced_at"]:
        start = row["last_synced_at"] - timedelta(minutes=overlap_minutes)
    else:
        start = now - timedelta(days=default_days)
    return start, now


def update_cursor(cur, channel: str, synced_at: datetime, error_msg: str | None = None):
    status = "ERROR" if error_msg else "IDLE"
    cur.execute(
        """
        INSERT INTO sync_cursors (account_id, channel, last_synced_at, status, last_error)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            last_synced_at = IF(%s IS NULL, %s, last_synced_at),
            status = %s,
            last_error = %s
        """,
        (ACCOUNT_ID, channel, synced_at, status, error_msg, error_msg, synced_at, status, error_msg),
    )


def sync_balances(client: BinanceClient, take_snapshot: bool = False):
    wallet_rows = []

    for item in client.get_spot_assets() or []:
        wallet_rows.append(("SPOT", item["asset"], dec(item.get("free")), dec(item.get("locked")), dec(item.get("freeze"))))

    for item in client.get_funding_assets() or []:
        wallet_rows.append(("FUNDING", item["asset"], dec(item.get("free")), dec(item.get("locked")), dec(item.get("freeze"))))

    if os.environ.get("ENABLE_EARN_SYNC", "true").lower() == "true":
        for item in client.get_earn_flexible() or []:
            wallet_rows.append(("EARN_FLEXIBLE", item["asset"], dec(item.get("totalAmount")), Decimal("0"), Decimal("0")))
        for item in client.get_earn_locked() or []:
            wallet_rows.append(("EARN_LOCKED", item["asset"], Decimal("0"), dec(item.get("amount")), Decimal("0")))

    summaries = client.get_wallet_summary_usdt() or []
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    snap_time = now.replace(minute=0, second=0, microsecond=0)

    with db_cursor() as cur:
        cur.execute(
            "UPDATE wallet_balances SET free_amount = 0, locked_amount = 0, freeze_amount = 0 WHERE account_id = %s",
            (ACCOUNT_ID,),
        )
        for wtype, asset, free_a, locked_a, freeze_a in wallet_rows:
            cur.execute(
                """
                INSERT INTO wallet_balances (account_id, wallet_type, asset, free_amount, locked_amount, freeze_amount)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    free_amount = %s, locked_amount = %s, freeze_amount = %s
                """,
                (ACCOUNT_ID, wtype, asset, free_a, locked_a, freeze_a, free_a, locked_a, freeze_a),
            )
            if take_snapshot and (free_a + locked_a + freeze_a) > 0:
                cur.execute(
                    """
                    INSERT INTO balance_snapshots (account_id, snapshot_at, wallet_type, asset, total_amount)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE total_amount = %s
                    """,
                    (ACCOUNT_ID, snap_time, wtype, asset, free_a + locked_a + freeze_a, free_a + locked_a + freeze_a),
                )

        for s in summaries:
            cur.execute(
                """
                INSERT INTO wallet_summaries (account_id, wallet_name, usdt_balance, is_active)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE usdt_balance = %s, is_active = %s
                """,
                (
                    ACCOUNT_ID, s["walletName"], dec(s.get("balance")), int(bool(s.get("activate"))),
                    dec(s.get("balance")), int(bool(s.get("activate"))),
                ),
            )
        update_cursor(cur, "BALANCES", now)


def sync_fast_channels(client: BinanceClient, days_override: int | None = None):
    """Depósitos cripto, Retiros cripto y Binance Pay (cada 2 min)."""
    # --- Depósitos Cripto ---
    with db_cursor() as cur:
        start, end = get_window(cur, "CRYPTO_DEPOSIT", default_days=days_override or 7)
    try:
        items = client.get_crypto_deposits(dt_to_ms(start), dt_to_ms(end)) or []
        status_map = {0: "PENDING", 1: "COMPLETED", 6: "PENDING", 7: "FAILED", 8: "PENDING"}
        with db_cursor() as cur:
            for it in items:
                amt = dec(it.get("amount"))
                st = status_map.get(it.get("status"), "PENDING")
                ext_id = it.get("id") or f"{it.get('txId')}_{it.get('insertTime')}"
                upsert_transaction(cur, {
                    "source_channel": "CRYPTO_DEPOSIT",
                    "external_id": ext_id,
                    "direction": "IN",
                    "category": "EXTERNAL_FLOW",
                    "affects_net_cashflow": True,
                    "affects_asset_balance": True,
                    "asset": it["coin"],
                    "amount": amt,
                    "fee": Decimal("0"),
                    "fee_asset": it["coin"],
                    "net_delta": amt,
                    "confirmation_ref": it.get("txId") or str(ext_id),
                    "network_or_method": it.get("network") or ("INTERNAL" if it.get("transferType") == 1 else "CRYPTO"),
                    "wallet_from": "EXTERNAL",
                    "wallet_to": "SPOT",
                    "counterparty_name": None,
                    "counterparty_identifier": it.get("sourceAddress") or it.get("address"),
                    "counterparty_type": "BLOCKCHAIN_WALLET",
                    "status": st,
                    "occurred_at": ms_to_dt(it["insertTime"]),
                    "raw_payload": it,
                })
            update_cursor(cur, "CRYPTO_DEPOSIT", end)
    except Exception as exc:
        with db_cursor() as cur:
            update_cursor(cur, "CRYPTO_DEPOSIT", end, str(exc))

    # --- Retiros Cripto ---
    with db_cursor() as cur:
        start, end = get_window(cur, "CRYPTO_WITHDRAW", default_days=days_override or 7)
    try:
        items = client.get_crypto_withdrawals(dt_to_ms(start), dt_to_ms(end)) or []
        w_status = {0: "PENDING", 1: "CANCELLED", 2: "PENDING", 3: "FAILED", 4: "PENDING", 5: "FAILED", 6: "COMPLETED"}
        with db_cursor() as cur:
            for it in items:
                amt = dec(it.get("amount"))
                fee = dec(it.get("transactionFee"))
                upsert_transaction(cur, {
                    "source_channel": "CRYPTO_WITHDRAW",
                    "external_id": it["id"],
                    "direction": "OUT",
                    "category": "EXTERNAL_FLOW",
                    "affects_net_cashflow": True,
                    "affects_asset_balance": True,
                    "asset": it["coin"],
                    "amount": amt,
                    "fee": fee,
                    "fee_asset": it["coin"],
                    "net_delta": -(amt + fee),
                    "confirmation_ref": it.get("txId") or str(it["id"]),
                    "network_or_method": it.get("network") or "CRYPTO",
                    "wallet_from": "SPOT",
                    "wallet_to": "EXTERNAL",
                    "counterparty_name": None,
                    "counterparty_identifier": it.get("address"),
                    "counterparty_type": "BLOCKCHAIN_WALLET",
                    "status": w_status.get(it.get("status"), "PENDING"),
                    "occurred_at": parse_withdraw_time(it["applyTime"]),
                    "raw_payload": it,
                })
            update_cursor(cur, "CRYPTO_WITHDRAW", end)
    except Exception as exc:
        with db_cursor() as cur:
            update_cursor(cur, "CRYPTO_WITHDRAW", end, str(exc))

    # --- Binance Pay (Entradas y Salidas con identidad) ---
    with db_cursor() as cur:
        start, end = get_window(cur, "BINANCE_PAY", default_days=days_override or 7)
    try:
        items = client.get_binance_pay(dt_to_ms(start), dt_to_ms(end)) or []
        with db_cursor() as cur:
            for it in items:
                signed_amt = dec(it.get("amount"))
                is_in = signed_amt >= 0
                abs_amt = abs(signed_amt)
                fee = dec(it.get("totalPaymentFee"))
                party = it.get("payerInfo") if is_in else it.get("receiverInfo")
                party = party or {}
                cp_name = party.get("name")
                cp_id = party.get("binanceId") or party.get("email") or party.get("accountId")

                upsert_transaction(cur, {
                    "source_channel": "BINANCE_PAY",
                    "external_id": it.get("orderId") or it.get("transactionId"),
                    "direction": "IN" if is_in else "OUT",
                    "category": "EXTERNAL_FLOW",
                    "affects_net_cashflow": True,
                    "affects_asset_balance": True,
                    "asset": it.get("currency", "USDT"),
                    "amount": abs_amt,
                    "fee": fee,
                    "fee_asset": it.get("currency", "USDT"),
                    "net_delta": abs_amt if is_in else -(abs_amt + fee),
                    "confirmation_ref": it.get("transactionId") or it.get("orderId"),
                    "network_or_method": f"BINANCE_PAY ({it.get('orderType', 'PAY')})",
                    "wallet_from": "EXTERNAL" if is_in else "FUNDING",
                    "wallet_to": "FUNDING" if is_in else "EXTERNAL",
                    "counterparty_name": cp_name,
                    "counterparty_identifier": str(cp_id) if cp_id else None,
                    "counterparty_type": "BINANCE_PAY",
                    "status": "COMPLETED",
                    "occurred_at": ms_to_dt(it["transactionTime"]),
                    "raw_payload": it,
                })
            update_cursor(cur, "BINANCE_PAY", end)
    except Exception as exc:
        with db_cursor() as cur:
            update_cursor(cur, "BINANCE_PAY", end, str(exc))


def sync_medium_channels(client: BinanceClient, days_override: int | None = None):
    """P2P (BUY/SELL), Convert, Transferencias Internas y Dividendos (cada 5 min)."""
    for trade_type in ("BUY", "SELL"):
        ch_key = f"P2P_{trade_type}"
        with db_cursor() as cur:
            start, end = get_window(cur, ch_key, default_days=min(days_override or 7, 29), overlap_minutes=60)
        try:
            items = client.get_p2p_orders(trade_type, dt_to_ms(start), dt_to_ms(end)) or []
            with db_cursor() as cur:
                for it in items:
                    amt = dec(it.get("amount"))
                    fee = dec(it.get("commission"))
                    is_in = trade_type == "BUY"
                    raw_status = str(it.get("orderStatus", "")).upper()
                    norm_status = "COMPLETED" if raw_status == "COMPLETED" else ("CANCELLED" if "CANCEL" in raw_status else "PENDING")
                    upsert_transaction(cur, {
                        "source_channel": "P2P",
                        "external_id": it["orderNumber"],
                        "direction": "IN" if is_in else "OUT",
                        "category": "EXTERNAL_FLOW",
                        "affects_net_cashflow": True,
                        "affects_asset_balance": True,
                        "asset": it["asset"],
                        "amount": amt,
                        "fee": fee,
                        "fee_asset": it["asset"],
                        "net_delta": (amt - fee) if is_in else -(amt + fee),
                        "confirmation_ref": it["orderNumber"],
                        "network_or_method": f"P2P_{trade_type} ({it.get('fiat', '')})",
                        "wallet_from": "EXTERNAL" if is_in else "FUNDING",
                        "wallet_to": "FUNDING" if is_in else "EXTERNAL",
                        "counterparty_name": it.get("counterPartNickName"),
                        "counterparty_identifier": it.get("counterPartNickName"),
                        "counterparty_type": "P2P_USER",
                        "status": norm_status,
                        "occurred_at": ms_to_dt(it["createTime"]),
                        "raw_payload": it,
                    })
                update_cursor(cur, ch_key, end)
        except Exception as exc:
            with db_cursor() as cur:
                update_cursor(cur, ch_key, end, str(exc))

    with db_cursor() as cur:
        start, end = get_window(cur, "CONVERT", default_days=min(days_override or 7, 29), overlap_minutes=60)
    try:
        items = client.get_convert_history(dt_to_ms(start), dt_to_ms(end)) or []
        with db_cursor() as cur:
            for it in items:
                oid = str(it["orderId"])
                st = "COMPLETED" if it.get("orderStatus") == "SUCCESS" else "PENDING"
                occurred = ms_to_dt(it["createTime"])
                from_amt = dec(it.get("fromAmount"))
                to_amt = dec(it.get("toAmount"))
                for suffix, direction, asset, amt, delta in (
                    ("_OUT", "OUT", it["fromAsset"], from_amt, -from_amt),
                    ("_IN", "IN", it["toAsset"], to_amt, to_amt),
                ):
                    upsert_transaction(cur, {
                        "source_channel": "CONVERT",
                        "external_id": f"{oid}{suffix}",
                        "correlation_id": oid,
                        "direction": direction,
                        "category": "CONVERSION",
                        "affects_net_cashflow": False,
                        "affects_asset_balance": True,
                        "asset": asset,
                        "amount": amt,
                        "fee": Decimal("0"),
                        "fee_asset": asset,
                        "net_delta": delta,
                        "confirmation_ref": oid,
                        "network_or_method": f"CONVERT {it['fromAsset']}->{it['toAsset']}",
                        "wallet_from": "SPOT",
                        "wallet_to": "SPOT",
                        "counterparty_name": "Binance Convert",
                        "counterparty_identifier": oid,
                        "counterparty_type": "INTERNAL",
                        "status": st,
                        "occurred_at": occurred,
                        "raw_payload": it,
                    })
            update_cursor(cur, "CONVERT", end)
    except Exception as exc:
        with db_cursor() as cur:
            update_cursor(cur, "CONVERT", end, str(exc))

    for ttype, w_from, w_to in (("FUNDING_MAIN", "FUNDING", "SPOT"), ("MAIN_FUNDING", "SPOT", "FUNDING")):
        ch_key = f"TRANSFER_{ttype}"
        with db_cursor() as cur:
            start, end = get_window(cur, ch_key, default_days=min(days_override or 7, 29), overlap_minutes=60)
        try:
            items = client.get_internal_transfers(ttype, dt_to_ms(start), dt_to_ms(end)) or []
            with db_cursor() as cur:
                for it in items:
                    amt = dec(it.get("amount"))
                    st = "COMPLETED" if it.get("status") == "CONFIRMED" else "PENDING"
                    upsert_transaction(cur, {
                        "source_channel": "INTERNAL_TRANSFER",
                        "external_id": str(it["tranId"]),
                        "direction": "INTERNAL",
                        "category": "INTERNAL_TRANSFER",
                        "affects_net_cashflow": False,
                        "affects_asset_balance": False,
                        "asset": it["asset"],
                        "amount": amt,
                        "fee": Decimal("0"),
                        "fee_asset": it["asset"],
                        "net_delta": Decimal("0"),
                        "confirmation_ref": str(it["tranId"]),
                        "network_or_method": f"{w_from} -> {w_to}",
                        "wallet_from": w_from,
                        "wallet_to": w_to,
                        "counterparty_name": "Transferencia Interna",
                        "counterparty_identifier": f"{w_from}->{w_to}",
                        "counterparty_type": "INTERNAL",
                        "status": st,
                        "occurred_at": ms_to_dt(it["timestamp"]),
                        "raw_payload": it,
                    })
                update_cursor(cur, ch_key, end)
        except Exception as exc:
            with db_cursor() as cur:
                update_cursor(cur, ch_key, end, str(exc))

    with db_cursor() as cur:
        start, end = get_window(cur, "DIVIDEND", default_days=min(days_override or 7, 89), overlap_minutes=60)
    try:
        items = client.get_dividends(dt_to_ms(start), dt_to_ms(end)) or []
        with db_cursor() as cur:
            for it in items:
                amt = dec(it.get("amount"))
                upsert_transaction(cur, {
                    "source_channel": "DIVIDEND",
                    "external_id": str(it.get("tranId") or it.get("id")),
                    "direction": "IN",
                    "category": "REWARD",
                    "affects_net_cashflow": True,
                    "affects_asset_balance": True,
                    "asset": it["asset"],
                    "amount": amt,
                    "fee": Decimal("0"),
                    "fee_asset": it["asset"],
                    "net_delta": amt,
                    "confirmation_ref": str(it.get("tranId") or it.get("id")),
                    "network_or_method": it.get("enInfo") or "DISTRIBUTION",
                    "wallet_from": "EXTERNAL",
                    "wallet_to": "SPOT",
                    "counterparty_name": it.get("enInfo") or "Binance Distribution",
                    "counterparty_identifier": "BINANCE",
                    "counterparty_type": "INTERNAL",
                    "status": "COMPLETED",
                    "occurred_at": ms_to_dt(it["divTime"]),
                    "raw_payload": it,
                })
            update_cursor(cur, "DIVIDEND", end)
    except Exception as exc:
        with db_cursor() as cur:
            update_cursor(cur, "DIVIDEND", end, str(exc))


def sync_fiat_channels(client: BinanceClient):
    """Fiat Orders y Payments (peso alto: solo si ENABLE_FIAT_SYNC=true)."""
    if os.environ.get("ENABLE_FIAT_SYNC", "false").lower() != "true":
        return
    for tx_type, direction in ((0, "IN"), (1, "OUT")):
        for label, fetcher in (("FIAT_ORDER", client.get_fiat_orders), ("FIAT_PAYMENT", client.get_fiat_payments)):
            ch_key = f"{label}_{direction}"
            with db_cursor() as cur:
                start, end = get_window(cur, ch_key, default_days=30, overlap_minutes=120)
            try:
                items = fetcher(tx_type, dt_to_ms(start), dt_to_ms(end)) or []
                with db_cursor() as cur:
                    for it in items:
                        amt = dec(it.get("amount") or it.get("obtainAmount") or it.get("indicatedAmount"))
                        fee = dec(it.get("totalFee"))
                        asset = it.get("cryptoCurrency") or it.get("fiatCurrency") or "USD"
                        raw_st = str(it.get("status", "")).lower()
                        st = "COMPLETED" if raw_st in ("successful", "completed") else ("FAILED" if "fail" in raw_st else "PENDING")
                        upsert_transaction(cur, {
                            "source_channel": label,
                            "external_id": it["orderNo"],
                            "direction": direction,
                            "category": "EXTERNAL_FLOW",
                            "affects_net_cashflow": True,
                            "affects_asset_balance": True,
                            "asset": asset,
                            "amount": amt,
                            "fee": fee,
                            "fee_asset": asset,
                            "net_delta": amt if direction == "IN" else -(amt + fee),
                            "confirmation_ref": it["orderNo"],
                            "network_or_method": it.get("method") or label,
                            "wallet_from": "EXTERNAL" if direction == "IN" else "SPOT",
                            "wallet_to": "SPOT" if direction == "IN" else "EXTERNAL",
                            "counterparty_name": it.get("method") or "Banco / Tarjeta",
                            "counterparty_identifier": it.get("fiatCurrency"),
                            "counterparty_type": "BANK",
                            "status": st,
                            "occurred_at": ms_to_dt(it["createTime"]),
                            "raw_payload": it,
                        })
                    update_cursor(cur, ch_key, end)
            except Exception as exc:
                with db_cursor() as cur:
                    update_cursor(cur, ch_key, end, str(exc))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["fast", "medium", "fiat", "snapshot", "backfill"], default="fast")
    args = parser.parse_args()

    lock_path = os.path.join(BASE_DIR, f".sync_{args.mode}.lock")
    with open(lock_path, "w") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"[SKIP] Ya existe una ejecución '{args.mode}' en curso.")
            sys.exit(0)

        client = BinanceClient(os.environ["BINANCE_API_KEY"], os.environ["BINANCE_API_SECRET"])

        if args.mode == "fast":
            sync_balances(client, take_snapshot=False)
            sync_fast_channels(client)
        elif args.mode == "medium":
            sync_medium_channels(client)
        elif args.mode == "fiat":
            sync_fiat_channels(client)
        elif args.mode == "snapshot":
            sync_balances(client, take_snapshot=True)
        elif args.mode == "backfill":
            sync_balances(client, take_snapshot=True)
            sync_fast_channels(client, days_override=89)
            sync_medium_channels(client, days_override=29)
            sync_fiat_channels(client)


if __name__ == "__main__":
    main()
