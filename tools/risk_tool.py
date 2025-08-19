import sqlite3
import logging
from typing import Dict, Any
import asyncio

logger = logging.getLogger(__name__)

class RiskTool:
    """Tool for assessing customer risk signals."""
    
    def __init__(self, db_conn: sqlite3.Connection):
        self.db_conn = db_conn
    
    async def get_risk_signals(self, customer_id: str) -> Dict[str, Any]:
        """
        Get risk signals for customer.
        """
        
        cursor = self.db_conn.execute("""
            SELECT signal_type, signal_value 
            FROM risk_signals 
            WHERE customer_id = ? 
            ORDER BY created_at DESC
        """, (customer_id,))
        
        signals = cursor.fetchall()
        
        # Parse signals into structured format
        risk_data = {
            "recent_disputes": 0,
            "device_change": False
        }
        
        for signal in signals:
            if signal["signal_type"] == "recent_disputes":
                risk_data["recent_disputes"] = int(signal["signal_value"])
            elif signal["signal_type"] == "device_change":
                risk_data["device_change"] = signal["signal_value"].lower() == "true"
        
        # Add trace detail
        trace_parts = []
        for key, value in risk_data.items():
            trace_parts.append(f"{key}={value}")
        
        result = {
            **risk_data,
            "trace_detail": ", ".join(trace_parts)
        }
        
        logger.debug(
            f"Risk assessment completed",
            extra={
                "customer_id_redacted": "c_****",
                "risk_signals": len(signals),
                "recent_disputes": risk_data["recent_disputes"],
                "device_change": risk_data["device_change"]
            }
        )
        
        return result