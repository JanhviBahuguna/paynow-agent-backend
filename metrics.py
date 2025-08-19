import time
import threading
from typing import Dict, List
from collections import defaultdict, deque
from decimal import Decimal

class MetricsCollector:
    """Collect and expose application metrics."""
    
    def __init__(self):
        self.lock = threading.Lock()
        self.total_requests = 0
        self.decision_counts = defaultdict(int)
        self.latencies = deque(maxlen=1000)  # Keep last 1000 latencies
        
    def record_request(self):
        """Record a new request."""
        with self.lock:
            self.total_requests += 1
    
    def record_decision(self, decision: str):
        """Record a payment decision."""
        with self.lock:
            self.decision_counts[decision] += 1
    
    
    def record_latency(self, latency_seconds: float):
        """Record request latency."""
        with self.lock:
            self.latencies.append(latency_seconds * 1000)  # Convert to milliseconds
    
    def get_stats(self) -> Dict[str, any]:
        """Get current metrics."""
        with self.lock:
            latencies_list = list(self.latencies)
            
            avg_latency = sum(latencies_list) / len(latencies_list) if latencies_list else 0
            
            # Calculate P95 (rough approximation)
            if latencies_list:
                sorted_latencies = sorted(latencies_list)
                p95_index = int(0.95 * len(sorted_latencies))
                p95_latency = sorted_latencies[p95_index] if p95_index < len(sorted_latencies) else sorted_latencies[-1]
            else:
                p95_latency = 0
            
            return {
                "total_requests": self.total_requests,
                "decisions": dict(self.decision_counts),
                "avg_latency_ms": round(avg_latency, 2),
                "p95_latency_ms": round(p95_latency, 2)
            }

def get_metrics_response(metrics: MetricsCollector) -> Dict[str, any]:
    """Format metrics for endpoint."""
    stats = metrics.get_stats()

    return {"stats": stats}