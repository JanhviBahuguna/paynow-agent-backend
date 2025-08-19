import sqlite3
import logging
import asyncio
from decimal import Decimal
from typing import Dict, Any, List
import uuid

from models import PaymentRequest, AgentTraceStep
from tools.balance_tool import BalanceTool
from tools.risk_tool import RiskTool
from tools.case_tool import CaseTool

logger = logging.getLogger(__name__)

class AgentService:
    """Agent orchestrator for payment decisions."""
    
    def __init__(self, db_conn: sqlite3.Connection):
        self.db_conn = db_conn
        self.balance_tool = BalanceTool(db_conn)
        self.risk_tool = RiskTool(db_conn)
        self.case_tool = CaseTool(db_conn)
        self.agent_trace: List[AgentTraceStep] = []
    
    async def make_payment_decision(self, request: PaymentRequest, request_id: str) -> Dict[str, Any]:
        """
        Main agent decision flow with planning and tool execution.
        """
        self.agent_trace = []
        
        # Step 1: Plan
        self._add_trace_step("plan", "Check balance, risk signals, and spending limits")
        
        # Step 2: Gather information using tools
        balance_info = await self._call_tool_with_retry("getBalance", request.customerId)
        risk_info = await self._call_tool_with_retry("getRiskSignals", request.customerId)
        
        # Step 3: Make decision
        decision_result = self._make_decision(request, balance_info, risk_info)
        
        self._add_trace_step("decision", f"Final decision: {decision_result['decision']}")
        
        return {
            "decision": decision_result["decision"],
            "reasons": decision_result["reasons"],
            "agent_trace": self.agent_trace
        }
    
    async def _call_tool_with_retry(self, tool_name: str, *args, max_retries: int = 2) -> Dict[str, Any]:
        """Call a tool with retry logic and trace logging."""
        for attempt in range(max_retries + 1):
            try:
                if tool_name == "getBalance":
                    result = await self.balance_tool.get_balance(*args)
                elif tool_name == "getRiskSignals":
                    result = await self.risk_tool.get_risk_signals(*args)
                else:
                    raise ValueError(f"Unknown tool: {tool_name}")
                
                self._add_trace_step(f"tool:{tool_name}", result["trace_detail"])
                return result
                
            except Exception as e:
                if attempt < max_retries:
                    self._add_trace_step(f"tool:{tool_name}:retry", f"Attempt {attempt + 1} failed: {str(e)}")
                    await asyncio.sleep(0.1 * (attempt + 1))  # Exponential backoff
                else:
                    self._add_trace_step(f"tool:{tool_name}:failed", f"All retries exhausted: {str(e)}")
                    # Return safe fallback
                    return self._get_tool_fallback(tool_name)
    
    def _get_tool_fallback(self, tool_name: str) -> Dict[str, Any]:
        """Provide safe fallback data when tools fail."""
        if tool_name == "getBalance":
            return {
                "balance": Decimal("0.00"),
                "daily_spent": Decimal("999.00"),  # Conservative fallback
                "daily_limit": Decimal("200.00"),
                "trace_detail": "balance=0.00 (fallback)"
            }
        elif tool_name == "getRiskSignals":
            return {
                "recent_disputes": 3,  # Conservative fallback
                "device_change": True,
                "trace_detail": "recent_disputes=3, device_change=true (fallback)"
            }
        return {}
    
    def _make_decision(self, request: PaymentRequest, balance_info: Dict, risk_info: Dict) -> Dict[str, Any]:
        """Core decision logic based on gathered information."""
        reasons = []
        
        # Check balance
        if balance_info["balance"] < request.amount:
            reasons.append("insufficient_balance")
        
        # Check daily limit
        remaining_daily = balance_info["daily_limit"] - balance_info["daily_spent"]
        if request.amount > remaining_daily:
            reasons.append("amount_above_daily_threshold")
        
        # Check risk signals
        if risk_info.get("recent_disputes", 0) >= 2:
            reasons.append("recent_disputes")
        
        if risk_info.get("device_change", False):
            reasons.append("device_change_detected")
        
        # Large amount check
        if request.amount > Decimal("100.00"):
            reasons.append("large_amount")
        
        # Decision logic
        if "insufficient_balance" in reasons:
            decision = "block"
        elif len(reasons) >= 2:
            decision = "review"
        elif len(reasons) == 1 and "large_amount" not in reasons:
            decision = "review"
        else:
            decision = "allow"
        
        self._add_trace_step("analysis", f"Found {len(reasons)} risk factors: {', '.join(reasons)}")
        
        return {
            "decision": decision,
            "reasons": reasons
        }
    
    async def create_case(self, payment_id: int, customer_id: str, reasons: List[str]):
        """Create a case for manual review."""
        case_reason = ", ".join(reasons)
        await self.case_tool.create_case(payment_id, customer_id, case_reason)
        self._add_trace_step("tool:createCase", f"Case created for manual review: {case_reason}")
    
    def _add_trace_step(self, step: str, detail: str):
        """Add a step to the agent trace."""
        self.agent_trace.append(AgentTraceStep(step=step, detail=detail))