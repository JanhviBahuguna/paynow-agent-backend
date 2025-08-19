import pytest
import json
import time
from fastapi.testclient import TestClient
from decimal import Decimal
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))


from main import app
from database import init_database

client = TestClient(app)

# Test API key
TEST_API_KEY = "test_key_primary"

@pytest.fixture(scope="module")
def setup_database():
    """Setup test database."""
    init_database()
    yield
    # Cleanup would go here

class TestPaymentDecisions:
    """Test payment decision functionality."""
    
    def test_idempotency(self, setup_database):
        """Test that identical idempotency keys return same response."""
        payment_data = {
            "customerId": "c_123",
            "amount": 50.00,
            "currency": "USD",
            "payeeId": "p_789",
            "idempotencyKey": "test_idempotency_001"
        }
        
        # First request
        response1 = client.post(
            "/payments/decide",
            json=payment_data,
            headers={"X-API-Key": TEST_API_KEY}
        )
        
        # Second request with same idempotency key
        response2 = client.post(
            "/payments/decide",
            json=payment_data,
            headers={"X-API-Key": TEST_API_KEY}
        )
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        assert response1.json() == response2.json()
    
    def test_rate_limiting(self, setup_database):
        """Test rate limiting functionality."""
        customer_id = "c_789"
        
        # Make 6 rapid requests (should hit rate limit on 6th)
        responses = []
        for i in range(6):
            payment_data = {
                "customerId": customer_id,
                "amount": 10.00,
                "currency": "USD",
                "payeeId": "p_test",
                "idempotencyKey": f"rate_test_{i}"
            }
            
            response = client.post(
                "/payments/decide",
                json=payment_data,
                headers={"X-API-Key": TEST_API_KEY}
            )
            responses.append(response)
        
        # First 5 should succeed
        for i in range(5):
            assert responses[i].status_code == 200, f"Request {i} should succeed"
        
        # 6th should be rate limited
        assert responses[5].status_code == 429
        assert "rate limit" in responses[5].json()["detail"].lower()
    
    def test_payment_decision_allow(self, setup_database):
        """Test payment decision that should be allowed."""
        payment_data = {
            "customerId": "c_999",  # High balance customer
            "amount": 25.00,        # Small amount
            "currency": "USD",
            "payeeId": "p_test",
            "idempotencyKey": "test_allow_001"
        }
        
        response = client.post(
            "/payments/decide",
            json=payment_data,
            headers={"X-API-Key": TEST_API_KEY}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["decision"] == "allow"
        assert len(data["agentTrace"]) >= 3  # plan + at least 2 tool calls
        assert any("getBalance" in step["step"] for step in data["agentTrace"])
        assert any("getRiskSignals" in step["step"] for step in data["agentTrace"])
    
    def test_payment_decision_review(self, setup_database):
        """Test payment decision that should go to review."""
        payment_data = {
            "customerId": "c_123",  # Customer with disputes and device change
            "amount": 75.00,        # Moderate amount
            "currency": "USD",
            "payeeId": "p_test",
            "idempotencyKey": "test_review_001"
        }
        
        response = client.post(
            "/payments/decide",
            json=payment_data,
            headers={"X-API-Key": TEST_API_KEY}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["decision"] in ["review", "block"]  # Could be either based on risk
        assert len(data["reasons"]) > 0
        assert any(["recent_disputes" in data["reasons"], "device_change_detected" in data["reasons"]])
    
    def test_invalid_api_key(self):
        """Test authentication with invalid API key."""
        payment_data = {
            "customerId": "c_123",
            "amount": 50.00,
            "currency": "USD",
            "payeeId": "p_789",
            "idempotencyKey": "test_auth_001"
        }
        
        response = client.post(
            "/payments/decide",
            json=payment_data,
            headers={"X-API-Key": "invalid_key"}
        )
        
        assert response.status_code == 401

class TestMetrics:
    """Test metrics endpoint."""
    
    def test_metrics_endpoint(self):
        """Test metrics are properly exposed."""
        response = client.get("/metrics", headers={"X-API-Key": TEST_API_KEY})
        assert response.status_code == 200
        
        data = response.json()
        assert "stats" in data
        assert "total_requests" in data["stats"]
        assert "decisions" in data["stats"]
        assert "avg_latency_ms" in data["stats"]
        assert "p95_latency_ms" in data["stats"]

if __name__ == "__main__":
    pytest.main([__file__, "-v"])