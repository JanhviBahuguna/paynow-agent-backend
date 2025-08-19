# Database Schema Diagram

Tables being used in this project and their relationships with each other

```text
+-------------------+
|   api_keys        |
+-------------------+
| PK key_id   TEXT  |
|    key_hash  TEXT |
|    name      TEXT |
|    is_active BOOL |
|    created_at TS  |
+-------------------+


+-----------------------+
|   customers           |
+-----------------------+
| PK customer_id  TEXT  |
|    name         TEXT  |
|    email        TEXT  |
|    created_at   TS    |
+-----------------------+
            │
            │ (FK)
            ▼
+---------------------------------+
|   customer_balances             |
+---------------------------------+
| PK/FK customer_id  TEXT        ────▶ customers.customer_id
|    balance         DECIMAL(10,2)|
|    daily_limit     DECIMAL(10,2)|
|    daily_spent     DECIMAL(10,2)|
|    last_reset_date DATE         |
|    version         INTEGER      |
|    updated_at      TS           |
+---------------------------------+


+------------------------------------+
|   payments                         |
+------------------------------------+
| PK id              INTEGER AUTOINC |
| FK customer_id     TEXT ──────────────▶ customers.customer_id
|    payee_id        TEXT            |
|    amount          DECIMAL(10,2)   |
|    currency        TEXT            |
|    status          TEXT            |
|    decision        TEXT            |
|    reasons         TEXT (JSON)     |
|    idempotency_key TEXT UNIQUE     |
|    agent_trace     TEXT (JSON)     |
|    request_id      TEXT            |
|    created_at      TS              |
+------------------------------------+
            │
            │ (FK)
            ▼
+--------------------------------------+
|   cases                              |
+--------------------------------------+
| PK id            TEXT                |
| FK payment_id    INTEGER ──────────────▶ payments.id
| FK customer_id   TEXT ─────────────────▶ customers.customer_id
|    reason        TEXT                |
|    status        TEXT DEFAULT 'open' |
|    created_at    TS                  |
+--------------------------------------+


+----------------------------------+
|   risk_signals                   |
+----------------------------------+
| PK id            INTEGER AUTOINC |
| FK customer_id   TEXT ─────────────▶ customers.customer_id
|    signal_type   TEXT            |
|    signal_value  TEXT            |
|    created_at    TS              |
+----------------------------------+

```
## Initial Sample Data

Given below is the data that is initialised on running the project

### API Keys
| key_id         | key_hash          | name                | is_active | created_at (auto) |
|----------------|------------------|---------------------|-----------|-------------------|
| api_test_key_1 | test_key_primary | Primary Test Key    | TRUE      | CURRENT_TIMESTAMP |
| api_test_key_2 | test_key_secondary | Secondary Test Key | TRUE      | CURRENT_TIMESTAMP |
| api_prod_key_1 | prod_key_main    | Production Main Key | TRUE      | CURRENT_TIMESTAMP |

---

### Customers
| customer_id | name           | email              | created_at (auto) |
|-------------|----------------|--------------------|-------------------|
| c_123       | Alice Johnson  | alice@example.com  | CURRENT_TIMESTAMP |
| c_456       | Bob Smith      | bob@example.com    | CURRENT_TIMESTAMP |
| c_789       | Charlie Brown  | charlie@example.com| CURRENT_TIMESTAMP |
| c_999       | Diana Prince   | diana@example.com  | CURRENT_TIMESTAMP |

---

### Customer Balances
| customer_id | balance | daily_limit | daily_spent | last_reset_date (auto) | version | updated_at (auto) |
|-------------|---------|-------------|-------------|-------------------------|---------|------------------|
| c_123       | 500.00  | 200.00      | 50.00       | CURRENT_DATE            | 1       | CURRENT_TIMESTAMP |
| c_456       | 150.00  | 200.00      | 180.00      | CURRENT_DATE            | 1       | CURRENT_TIMESTAMP |
| c_789       | 25.00   | 200.00      | 10.00       | CURRENT_DATE            | 1       | CURRENT_TIMESTAMP |
| c_999       | 1000.00 | 200.00      | 0.00        | CURRENT_DATE            | 1       | CURRENT_TIMESTAMP |

---

### Risk Signals
| id (auto) | customer_id | signal_type     | signal_value | created_at (auto) |
|-----------|-------------|-----------------|--------------|-------------------|
| 1         | c_123       | recent_disputes | 2            | CURRENT_TIMESTAMP |
| 2         | c_123       | device_change   | true         | CURRENT_TIMESTAMP |
| 3         | c_456       | recent_disputes | 0            | CURRENT_TIMESTAMP |
| 4         | c_456       | device_change   | false        | CURRENT_TIMESTAMP |
| 5         | c_789       | recent_disputes | 1            | CURRENT_TIMESTAMP |
| 6         | c_789       | device_change   | true         | CURRENT_TIMESTAMP |
| 7         | c_999       | recent_disputes | 0            | CURRENT_TIMESTAMP |
| 8         | c_999       | device_change   | false        | CURRENT_TIMESTAMP |

---

Note:
- `created_at`, `last_reset_date`, and `updated_at` are **auto-populated** by SQLite (`CURRENT_TIMESTAMP` / `CURRENT_DATE`).  
- `id` in `risk_signals` is auto-incremented.  
- Tables `payments` and `cases` start **empty** until actual transactions and manual reviews are inserted.

