from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import time
from typing import Dict, Any

from database import init_database, get_db_connection
from models import PaymentRequest, PaymentResponse
from services.payment_service import PaymentService
from services.rate_limiter import RateLimiter
from middleware.auth import verify_api_key
from middleware.logging import setup_logging, log_request
from metrics import MetricsCollector, get_metrics_response

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# Global instances
rate_limiter = RateLimiter(5,1)
metrics = MetricsCollector()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing PayNow Agent Assist API")
    init_database()
    yield
    # Shutdown
    logger.info("Shutting down PayNow Agent Assist API")

app = FastAPI(
    title="PayNow Agent Assist API",
    description="Banking payment decision system with AI agent assistance",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    # Record metrics
    metrics.record_request()
    metrics.record_latency(process_time)
    
    return response

@app.post("/payments/decide", response_model=PaymentResponse)
async def decide_payment(
    payment_request: PaymentRequest,
    request: Request,
    api_key: str = Depends(verify_api_key)
):
    """
    Main payment decision endpoint with agent assistance.
    """
    start_time = time.time()
    
    # Log request (with PII redaction)
    await log_request(request, payment_request)
    
    try:
        # Rate limiting
        if not rate_limiter.allow_request(payment_request.customerId):
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded. Maximum {rate_limiter.max_requests} requests per {rate_limiter.request_window} second per customer."
            )
        
        # Process payment decision
        with get_db_connection() as conn:
            payment_service = PaymentService(conn, metrics)
            response = await payment_service.process_payment_decision(payment_request)
            
        # Record decision metrics
        metrics.record_decision(response.decision)
        
        logger.info(
            f"Payment decision completed",
            extra={
                "request_id": response.requestId,
                "customer_id_redacted": f"c_****",
                "decision": response.decision,
                "processing_time": time.time() - start_time
            }
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Payment decision failed: {str(e)}",
            extra={
                "customer_id_redacted": f"c_****",
                "error": str(e)
            }
        )
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/metrics")
async def get_metrics(api_key: str = Depends(verify_api_key)):
    return get_metrics_response(metrics)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
