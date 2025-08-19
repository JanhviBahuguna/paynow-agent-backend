import time
import threading
from typing import Dict, Tuple
from collections import defaultdict
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class TokenBucket:
    capacity : int
    token : int = field(init=False)
    refresh_window : int
    last_refill : float = field(init=False)

    def __post_init__(self):
        self.token = self.capacity
        self.last_refill = time.time()

class RateLimiter:
    def __init__(self, max_requests: int = 5, request_window: int = 1):
        self.max_requests = max_requests
        self.request_window = request_window
        self.last_bucket_clean_up = time.time()
        self.bucket_cleanup_interval = 300
        self.buckets : Dict[str, TokenBucket] = {}
        self._lock = threading.Lock()
    
    def allow_request(self, customer_id: str):
        with self._lock:
            self._cleanup_old_buckets()

            if customer_id not in self.buckets:
                self.buckets[customer_id] = TokenBucket(
                    capacity = self.max_requests,
                    refresh_window = self.request_window
                )
                self.buckets[customer_id].token-=1
                return True
            else:
                now = time.time()
                customer_bucket = self.buckets[customer_id]
                logger.info(customer_bucket.last_refill)
                logger.info(now - customer_bucket.last_refill)

                if(now - customer_bucket.last_refill < customer_bucket.refresh_window):
                    if(customer_bucket.token > 0):
                        customer_bucket.token -=1
                        return True
                    else:
                        return False
                else:
                    customer_bucket.last_refill = now
                    customer_bucket.token = customer_bucket.capacity
                    customer_bucket.token -=1
                    return True
    
    def _cleanup_old_buckets(self):
        """Clean up old, unused token buckets to prevent memory leaks."""
        now = time.time()
        
        if now - self.last_bucket_clean_up < self.bucket_cleanup_interval:
            return
        
        # Remove buckets that haven't been used recently
        buckets_to_remove = []
        for customer_id, bucket in self.buckets.items():
            if now - bucket.last_refill > self.request_window:
                buckets_to_remove.append(customer_id)
        
        for customer_id in buckets_to_remove:
            del self.buckets[customer_id]
        
        self.last_bucket_clean_up = now
        
        if buckets_to_remove:
            logger.info(f"Cleaned up {len(buckets_to_remove)} old rate limit buckets")