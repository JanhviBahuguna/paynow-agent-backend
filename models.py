from pydantic import BaseModel, Field
from typing import List, Dict, Any, Literal
from decimal import Decimal
import uuid

class PaymentRequest(BaseModel):
    customerId: str = Field(..., min_length=1, max_length=50)
    amount: Decimal = Field(..., gt=0, le=10000)
    # currency: str = Field(..., pattern="^[A-Z]{3}$")
    currency: Literal["USD"]
    payeeId: str = Field(..., min_length=1, max_length=50)
    idempotencyKey: str = Field(..., min_length=1)

class AgentTraceStep(BaseModel):
    step: str
    detail: str

class PaymentResponse(BaseModel):
    decision: Literal["allow", "review", "block"]
    reasons: List[str]
    agentTrace: List[AgentTraceStep]
    requestId: str
