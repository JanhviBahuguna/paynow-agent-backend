import sqlite3
import json
import uuid
import logging
from decimal import Decimal
from typing import Dict, Any, List, Optional

from models import PaymentRequest, PaymentResponse, AgentTraceStep
from services.agent_service import AgentService
from metrics import MetricsCollector
from datetime import date

logger = logging.getLogger(__name__)

class PaymentService:
    """Main service for processing payment decisions."""
    
    def __init__(self, db_conn: sqlite3.Connection, metrics: MetricsCollector):
        self.db_conn = db_conn
        self.metrics = metrics
        self.agent_service = AgentService(db_conn)
    
    async def process_payment_decision(self, request: PaymentRequest) -> PaymentResponse:
        """
        Process a payment decision request with agent assistance.
        """        
        # Check for existing idempotent response
        existing_response = self._get_idempotent_response( request.idempotencyKey)
        if existing_response:
            logger.info(f"Returning idempotent response", extra={"request_id": existing_response.requestId})
            return existing_response
        
        # Create new request_id for request
        request_id = f"req_{uuid.uuid4().hex[:8]}"
        
        logger.info(
            f"Processing payment decision",
            extra={
                "request_id": request_id,
                "customer_id_redacted": "c_****",
                "amount": float(request.amount),
                "currency": request.currency
            }
        )

        # Run agent decision process
        decision_result = await self.agent_service.make_payment_decision(
            request, request_id
        )
        
        # Store payment record
        payment_id = self._store_payment_record(request, decision_result, request_id)
        
        # Create case if needed
        if decision_result["decision"] in ["review", "block"]:
            await self.agent_service.create_case(payment_id, request.customerId, decision_result["reasons"])
            self._update_payment_record(payment_id, decision_result)
        
        # Reserve balance if allowed
        if decision_result["decision"] == "allow":
            self._reserve_balance(request.customerId, request.amount)
        
        response = PaymentResponse(
            decision=decision_result["decision"],
            reasons=decision_result["reasons"],
            agentTrace=decision_result["agent_trace"],
            requestId=request_id
        )
        
        logger.info(
            f"Payment decision completed successfully",
            extra={
                "request_id": request_id,
                "decision": response.decision,
                "reasons_count": len(response.reasons)
            }
        )
        
        return response
    
    def _get_idempotent_response(self, idempotency_key: str) -> PaymentResponse:
        # Add in try catch block here
        cursor = self.db_conn.execute("""
            SELECT decision, reasons, agent_trace, request_id 
            FROM payments 
            WHERE idempotency_key = ?
        """, (idempotency_key,))
        row = cursor.fetchone()
        if row:
            # Return as dict to avoid model dependency

            return PaymentResponse(
                decision=row["decision"],
                reasons=json.loads(row["reasons"]),
                agentTrace=[AgentTraceStep(**item) for item in json.loads(row["agent_trace"])],
                requestId=row["request_id"]
            )
        return None

    def _store_payment_record(self, request, decision_result, request_id) -> int:
        cursor = self.db_conn.execute("""
            INSERT INTO payments (
                customer_id, payee_id, amount, currency, status, decision, 
                reasons, idempotency_key, agent_trace, request_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            request.customerId,
            request.payeeId,
            float(request.amount),
            request.currency,
            "processed",
            decision_result["decision"],
            json.dumps(decision_result["reasons"]),
            request.idempotencyKey,
            json.dumps([step.model_dump() for step in decision_result["agent_trace"]]),
            request_id
        ))
        return cursor.lastrowid
    
    def _update_payment_record(self, payment_id, decision_result) -> int:
        cursor = self.db_conn.execute("""
            UPDATE payments
            SET agent_trace = ?
            WHERE id = ?
        """, (
            json.dumps([step.model_dump() for step in decision_result["agent_trace"]]),
            payment_id
        ))

    def _reserve_balance(self, customer_id: str, amount: Decimal):
        cursor = self.db_conn.execute("""
            SELECT balance, daily_spent, daily_limit, version 
            FROM customer_balances 
            WHERE customer_id = ?
        """, (customer_id,))
        row = cursor.fetchone()
        if not row:
            raise ValueError(f"Customer balance not found: {customer_id}")

        current_balance = Decimal(str(row["balance"]))
        daily_spent = Decimal(str(row["daily_spent"]))
        current_version = row["version"]

        new_balance = current_balance - amount
        new_daily_spent = daily_spent + amount

        cursor = self.db_conn.execute("""
            UPDATE customer_balances 
            SET balance = ?, daily_spent = ?, version = version + 1, updated_at = CURRENT_TIMESTAMP
            WHERE customer_id = ? AND version = ?
        """, (float(new_balance), float(new_daily_spent), customer_id, current_version))

        if cursor.rowcount == 0:
            raise Exception("Balance reservation failed due to concurrent modification")

        return True
