-- =========================================================================
-- Esquema MySQL / MariaDB para cPanel - Módulo API_Binance (Grupo Nouma)
-- Importar desde phpMyAdmin en la base de datos creada en cPanel.
-- =========================================================================

CREATE TABLE IF NOT EXISTS binance_users (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(64) NOT NULL UNIQUE,
    full_name       VARCHAR(120) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            ENUM('ADMIN', 'VIEWER') NOT NULL DEFAULT 'VIEWER',
    is_active       TINYINT(1) NOT NULL DEFAULT 1,
    last_login_at   DATETIME NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS login_attempts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(64) NOT NULL,
    ip_address      VARCHAR(45) NOT NULL,
    succeeded       TINYINT(1) NOT NULL DEFAULT 0,
    attempted_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_attempts_ip_time (ip_address, attempted_at),
    INDEX idx_attempts_user_time (username, attempted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS binance_accounts (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    label           VARCHAR(100) NOT NULL,
    binance_uid     VARCHAR(64) NULL UNIQUE,
    is_active       TINYINT(1) NOT NULL DEFAULT 1,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO binance_accounts (id, label) VALUES (1, 'Cuenta Corporativa Grupo Nouma');

CREATE TABLE IF NOT EXISTS transactions (
    id                      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    account_id              INT UNSIGNED NOT NULL,

    -- Idempotencia y origen (evita duplicados entre sincronizaciones)
    source_channel          VARCHAR(30) NOT NULL, -- CRYPTO_DEPOSIT, CRYPTO_WITHDRAW, BINANCE_PAY, P2P, FIAT_ORDER, FIAT_PAYMENT, CONVERT, INTERNAL_TRANSFER, DIVIDEND
    external_id             VARCHAR(128) NOT NULL,
    correlation_id          VARCHAR(128) NULL,

    -- Clasificación anti-duplicación de flujo y saldo
    direction               ENUM('IN', 'OUT', 'INTERNAL') NOT NULL,
    category                ENUM('EXTERNAL_FLOW', 'CONVERSION', 'INTERNAL_TRANSFER', 'REWARD') NOT NULL,
    affects_net_cashflow    TINYINT(1) NOT NULL DEFAULT 1,
    affects_asset_balance   TINYINT(1) NOT NULL DEFAULT 1,

    -- Montos exactos (8 decimales cripto, sin FLOAT)
    asset                   VARCHAR(20) NOT NULL,
    amount                  DECIMAL(28, 8) NOT NULL,
    fee                     DECIMAL(28, 8) NOT NULL DEFAULT 0.00000000,
    fee_asset               VARCHAR(20) NULL,
    net_delta               DECIMAL(28, 8) NOT NULL, -- +amount (IN), -(amount+fee) (OUT), 0 (INTERNAL)

    -- Confirmación y trazabilidad
    confirmation_ref        VARCHAR(180) NOT NULL,
    network_or_method       VARCHAR(60) NULL,
    wallet_from             VARCHAR(32) NULL,
    wallet_to               VARCHAR(32) NULL,

    -- Quién efectuó la transacción (dato directo de Binance + atribución editable)
    counterparty_name       VARCHAR(160) NULL,
    counterparty_identifier VARCHAR(180) NULL,
    counterparty_type       VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN',
    attributed_entity       VARCHAR(160) NULL,
    reconciliation_status   ENUM('UNMATCHED', 'AUTO_MATCHED', 'MANUALLY_MATCHED') NOT NULL DEFAULT 'UNMATCHED',

    -- Estado, fechas UTC y retención histórica permanente
    status                  VARCHAR(24) NOT NULL, -- PENDING, COMPLETED, FAILED, CANCELLED, REFUNDED
    occurred_at             DATETIME(3) NOT NULL,
    synced_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    raw_payload             LONGTEXT NOT NULL,

    CONSTRAINT fk_tx_account FOREIGN KEY (account_id) REFERENCES binance_accounts(id),
    UNIQUE KEY uq_tx_account_channel_ext (account_id, source_channel, external_id),
    INDEX idx_tx_account_occurred (account_id, occurred_at DESC, id DESC),
    INDEX idx_tx_asset_status_time (account_id, asset, status, occurred_at DESC, id DESC),
    INDEX idx_tx_confirmation (confirmation_ref),
    INDEX idx_tx_direction (account_id, direction, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS wallet_balances (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    account_id      INT UNSIGNED NOT NULL,
    wallet_type     VARCHAR(24) NOT NULL, -- SPOT, FUNDING, EARN_FLEXIBLE, EARN_LOCKED
    asset           VARCHAR(20) NOT NULL,
    free_amount     DECIMAL(28, 8) NOT NULL DEFAULT 0.00000000,
    locked_amount   DECIMAL(28, 8) NOT NULL DEFAULT 0.00000000,
    freeze_amount   DECIMAL(28, 8) NOT NULL DEFAULT 0.00000000,
    total_amount    DECIMAL(28, 8) AS (free_amount + locked_amount + freeze_amount) STORED,
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_wb_account FOREIGN KEY (account_id) REFERENCES binance_accounts(id),
    UNIQUE KEY uq_wallet_balance (account_id, wallet_type, asset)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS wallet_summaries (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    account_id      INT UNSIGNED NOT NULL,
    wallet_name     VARCHAR(40) NOT NULL,
    usdt_balance    DECIMAL(28, 8) NOT NULL DEFAULT 0.00000000,
    is_active       TINYINT(1) NOT NULL DEFAULT 1,
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_ws_account FOREIGN KEY (account_id) REFERENCES binance_accounts(id),
    UNIQUE KEY uq_wallet_summary (account_id, wallet_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS balance_snapshots (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    account_id      INT UNSIGNED NOT NULL,
    snapshot_at     DATETIME NOT NULL,
    wallet_type     VARCHAR(24) NOT NULL,
    asset           VARCHAR(20) NOT NULL,
    total_amount    DECIMAL(28, 8) NOT NULL,

    CONSTRAINT fk_bs_account FOREIGN KEY (account_id) REFERENCES binance_accounts(id),
    UNIQUE KEY uq_balance_snapshot (account_id, snapshot_at, wallet_type, asset),
    INDEX idx_snapshots_lookup (account_id, asset, snapshot_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sync_cursors (
    id                      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    account_id              INT UNSIGNED NOT NULL,
    channel                 VARCHAR(40) NOT NULL,
    last_synced_at          DATETIME(3) NULL,
    oldest_backfilled_at    DATETIME(3) NULL,
    status                  ENUM('IDLE', 'RUNNING', 'ERROR') NOT NULL DEFAULT 'IDLE',
    last_error              TEXT NULL,
    updated_at              DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_sc_account FOREIGN KEY (account_id) REFERENCES binance_accounts(id),
    UNIQUE KEY uq_sync_cursor (account_id, channel)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
