import logging
import json
import uuid
from fastapi import Request
from models import PaymentRequest

def setup_logging():
    """Configure structured logging."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Set up structured logging for JSON output
    class StructuredFormatter(logging.Formatter):
        def format(self, record):
            log_data = {
                "timestamp": self.formatTime(record),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage()
            }
            
            # Add extra fields if present
            if hasattr(record, 'request_id'):
                log_data["request_id"] = record.request_id
            if hasattr(record, 'customer_id_redacted'):
                log_data["customer_id"] = record.customer_id_redacted
            
            return json.dumps(log_data)
    
    # Apply to root logger
    root_logger = logging.getLogger()
    if root_logger.handlers:
        root_logger.handlers[0].setFormatter(StructuredFormatter())

async def log_request(request: Request, payment_request: PaymentRequest):
    """Log incoming request with PII redaction."""
    logger = logging.getLogger(__name__)
    
    # Redact customer ID for privacy
    redacted_customer_id = f"c_****"
    
    logger.info(
        f"Payment decision request received",
        extra={
            "customer_id_redacted": redacted_customer_id,
            "amount": float(payment_request.amount),
            "currency": payment_request.currency,
            "payee_id": payment_request.payeeId,
            "method": request.method,
            "url": str(request.url),
            "user_agent": request.headers.get("user-agent", "unknown")
        }
    )