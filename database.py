import sqlite3
import logging
from contextlib import contextmanager
from typing import Generator
import os
from decimal import Decimal

logger = logging.getLogger(__name__)

DATABASE_PATH = "paynow.db"

@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    """Context manager for database connections."""
    conn = sqlite3.connect(DATABASE_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_database():
    """Initialize database with tables and sample data."""
    with get_db_connection() as conn:
        # Create tables
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.executescript("""
            DROP TABLE IF EXISTS payments;
            DROP TABLE IF EXISTS risk_signals;
            DROP TABLE IF EXISTS customer_balances;
            DROP TABLE IF EXISTS cases;
            DROP TABLE IF EXISTS api_keys;
            DROP TABLE IF EXISTS customers;
        """)
        conn.execute("PRAGMA foreign_keys = ON;")

        conn.commit()

        conn.executescript("""
            -- API Keys table
            CREATE TABLE IF NOT EXISTS api_keys (
                key_id TEXT PRIMARY KEY,
                key_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- Customers table
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- Customer balances with optimistic locking
            CREATE TABLE IF NOT EXISTS customer_balances (
                customer_id TEXT PRIMARY KEY,
                balance DECIMAL(10,2) NOT NULL DEFAULT 0.0,
                daily_limit DECIMAL(10,2) NOT NULL DEFAULT 200.0,
                daily_spent DECIMAL(10,2) NOT NULL DEFAULT 0.0,
                last_reset_date DATE DEFAULT CURRENT_DATE,
                version INTEGER NOT NULL DEFAULT 1,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            );
            
            -- Payment transactions
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                payee_id TEXT NOT NULL,
                amount DECIMAL(10,2) NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                decision TEXT NOT NULL,
                reasons TEXT, -- JSON array of reasons
                idempotency_key TEXT NOT NULL UNIQUE,
                agent_trace TEXT, -- JSON array of trace steps
                request_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            );
            
            -- Risk signals tracking
            CREATE TABLE IF NOT EXISTS risk_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                signal_type TEXT NOT NULL,
                signal_value TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            );
            
            -- Cases for manual review
            CREATE TABLE IF NOT EXISTS cases (
                id TEXT PRIMARY KEY,
                payment_id INTEGER NOT NULL,
                customer_id TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (payment_id) REFERENCES payments(id),
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            );
            
            -- Indexes for performance
            CREATE INDEX IF NOT EXISTS idx_payments_customer_id ON payments(customer_id);
            CREATE INDEX IF NOT EXISTS idx_payments_idempotency ON payments(idempotency_key);
            CREATE INDEX IF NOT EXISTS idx_risk_signals_customer ON risk_signals(customer_id, signal_type);
            CREATE INDEX IF NOT EXISTS idx_cases_customer ON cases(customer_id, status);
        """)
        
        # Insert sample data
        insert_sample_data(conn)
        
    logger.info("Database initialized successfully")

def insert_sample_data(conn: sqlite3.Connection):
    """Insert sample data for testing."""
    
    # Sample API keys (in production, these would be hashed)
    api_keys_data = [
        ("api_test_key_1", "test_key_primary", "Primary Test Key"),
        ("api_test_key_2", "test_key_secondary", "Secondary Test Key"),
        ("api_prod_key_1", "prod_key_main", "Production Main Key"),
    ]
    
    conn.executemany(
        "INSERT OR IGNORE INTO api_keys (key_id, key_hash, name) VALUES (?, ?, ?)",
        api_keys_data
    )
    
    # Sample customers
    customers_data = [
        ("c_123", "Alice Johnson", "alice@example.com"),
        ("c_456", "Bob Smith", "bob@example.com"),
        ("c_789", "Charlie Brown", "charlie@example.com"),
        ("c_999", "Diana Prince", "diana@example.com"),
    ]
    
    conn.executemany(
        "INSERT OR IGNORE INTO customers (customer_id, name, email) VALUES (?, ?, ?)",
        customers_data
    )
    
    # Sample balances
    balances_data = [
        ("c_123", 500.00, 200.00, 50.00),  # Good customer
        ("c_456", 150.00, 200.00, 180.00), # Near daily limit
        ("c_789", 25.00, 200.00, 10.00),   # Low balance
        ("c_999", 1000.00, 200.00, 0.00),  # High balance customer
    ]
    
    conn.executemany(
        "INSERT OR IGNORE INTO customer_balances (customer_id, balance, daily_limit, daily_spent) VALUES (?, ?, ?, ?)",
        balances_data
    )
    
    # Sample risk signals
    risk_signals_data = [
        ("c_123", "recent_disputes", "2"),
        ("c_123", "device_change", "true"),
        ("c_456", "recent_disputes", "0"),
        ("c_456", "device_change", "false"),
        ("c_789", "recent_disputes", "1"),
        ("c_789", "device_change", "true"),
        ("c_999", "recent_disputes", "0"),
        ("c_999", "device_change", "false"),
    ]
    
    conn.executemany(
        "INSERT OR IGNORE INTO risk_signals (customer_id, signal_type, signal_value) VALUES (?, ?, ?)",
        risk_signals_data
    )
