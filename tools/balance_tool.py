import sqlite3
import logging
from decimal import Decimal
from typing import Dict, Any
import asyncio
from datetime import date

logger = logging.getLogger(__name__)

class BalanceTool:
    """Tool for checking customer balance and spending limits."""
    
    def __init__(self, db_conn: sqlite3.Connection):
        self.db_conn = db_conn
    
    async def get_balance(self, customer_id: str) -> Dict[str, Any]:
        """
        Get customer balance and daily spending information.
        Simulates async operation for realistic tool behavior.
        """
        cursor = self.db_conn.execute("""
            SELECT balance, daily_spent, daily_limit, last_reset_date, version
            FROM customer_balances 
            WHERE customer_id = ?
        """, (customer_id,))
        
        row = cursor.fetchone()
        if not row:
            logger.warning(f"Balance not found for customer: {customer_id}")
            raise Exception(f"Customer balance not found: {customer_id}")
        
        balance = Decimal(str(row["balance"]))
        daily_spent = Decimal(str(row["daily_spent"]))
        daily_limit = Decimal(str(row["daily_limit"]))
        last_reset_date = row["last_reset_date"]
        
        # Check if daily spending needs reset
        current_date = date.today().isoformat()
        if last_reset_date != current_date:
            daily_spent = Decimal("0.00")
            self._reset_daily_spending(customer_id)
            logger.info(
                f"Daily spending reset for customer",
                extra={
                    "customer_id_redacted": "c_****",
                    "reset_date": current_date
                }
            )
        
        # Calculate remaining daily limit
        remaining_daily = daily_limit - daily_spent
        
        result = {
            "balance": balance,
            "daily_spent": daily_spent,
            "daily_limit": daily_limit,
            "remaining_daily": remaining_daily,
            "trace_detail": f"balance={balance}, daily_spent={daily_spent}/{daily_limit}, remaining={remaining_daily}"
        }
        
        logger.debug(
            f"Balance check completed",
            extra={
                "customer_id_redacted": "c_****",
                "balance": float(balance),
                "daily_spent": float(daily_spent),
                "remaining_daily": float(remaining_daily)
            }
        )
        
        return result
    
    def _reset_daily_spending(self, customer_id: str):
        """Reset daily spending for customer."""
        self.db_conn.execute("""
            UPDATE customer_balances 
            SET daily_spent = 0.0, last_reset_date = CURRENT_DATE 
            WHERE customer_id = ?
        """, (customer_id,))
        
        logger.info(
            f"Daily spending reset",
            extra={"customer_id_redacted": "c_****"}
        )
    
    def reserve_balance(self, customer_id: str, amount: Decimal) -> bool:
        """
        Reserve balance for a payment with optimistic locking.
        Returns True if successful, False if insufficient funds or concurrent modification.
        """
        try:
            # Get current state with version for optimistic locking
            cursor = self.db_conn.execute("""
                SELECT balance, daily_spent, daily_limit, version 
                FROM customer_balances 
                WHERE customer_id = ?
            """, (customer_id,))
            
            row = cursor.fetchone()
            if not row:
                logger.error(f"Customer not found for balance reservation: {customer_id}")
                return False
            
            current_balance = Decimal(str(row["balance"]))
            daily_spent = Decimal(str(row["daily_spent"]))
            daily_limit = Decimal(str(row["daily_limit"]))
            current_version = row["version"]
            
            # Check if reservation is possible
            if current_balance < amount:
                logger.warning(
                    f"Insufficient balance for reservation",
                    extra={
                        "customer_id_redacted": "c_****",
                        "requested": float(amount),
                        "available": float(current_balance)
                    }
                )
                return False
            
            if (daily_spent + amount) > daily_limit:
                logger.warning(
                    f"Daily limit exceeded for reservation",
                    extra={
                        "customer_id_redacted": "c_****",
                        "requested": float(amount),
                        "daily_spent": float(daily_spent),
                        "daily_limit": float(daily_limit)
                    }
                )
                return False
            
            # Perform the reservation with optimistic locking
            new_balance = current_balance - amount
            new_daily_spent = daily_spent + amount
            
            cursor = self.db_conn.execute("""
                UPDATE customer_balances 
                SET balance = ?, daily_spent = ?, version = version + 1, updated_at = CURRENT_TIMESTAMP
                WHERE customer_id = ? AND version = ?
            """, (float(new_balance), float(new_daily_spent), customer_id, current_version))
            
            if cursor.rowcount == 0:
                logger.warning(
                    f"Balance reservation failed due to concurrent modification",
                    extra={"customer_id_redacted": "c_****"}
                )
                return False
            
            logger.info(
                f"Balance reserved successfully",
                extra={
                    "customer_id_redacted": "c_****",
                    "amount": float(amount),
                    "new_balance": float(new_balance),
                    "new_daily_spent": float(new_daily_spent)
                }
            )
            
            return True
            
        except Exception as e:
            logger.error(
                f"Balance reservation error: {str(e)}",
                extra={"customer_id_redacted": "c_****"}
            )
            return False