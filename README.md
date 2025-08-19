# PayNow + Agent Assist Backend

A demo-ready FastAPI backend for banking payment decisions with AI agent assistance.

## Architecture Overview

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   API Gateway   │───▶│   FastAPI App    │───▶│   SQLite DB     │
│  (Rate Limit)   │    │  (Auth/Routing)  │     │  (Persistence)  │
└─────────────────┘    └──────────────────┘     └─────────────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │  Agent System    │
                       │ ┌──────────────┐ │
                       │ │ Orchestrator │ │
                       │ └──────────────┘ │
                       │ ┌──────────────┐ │
                       │ │    Tools     │ │
                       │ │ - getBalance │ │
                       │ │ - getRisk    │ │
                       │ │ - createCase │ │
                       │ └──────────────┘ │
                       └──────────────────┘
```
### Agent Flow

```
Plan → getBalance → getRiskSignals → Decision Logic → createCase (if needed)
  ↓        ↓           ↓               ↓                ↓
Trace    Trace      Trace            Trace            Trace
```

## Project Structure
```
app/
├── main.py              # FastAPI application setup
├── database.py          # SQLite database and models  
├── models.py            # Pydantic request/response models
├── services/            # Business logic services
├── tools/               # Agent tools (balance, risk, case)
├── middleware/          # Auth and logging middleware
├── metrics.py           # Metrics collection and exposure
└── tests/               # Unit test suite
```

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Application
```bash
python main.py
```

### 3. Test the API
```bash
curl -X POST "http://localhost:8000/payments/decide" \
  -H "X-API-Key: test_key_primary" \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": "c_123",
    "amount": 125.50,
    "currency": "USD",
    "payeeId": "p_789",
    "idempotencyKey": "test_001"
  }'
```

### 4. Get Metrics
```bash
curl -X 'GET' \
  'http://localhost:8000/metrics' \
  -H 'accept: application/json' \
  -H 'x-api-key: test_key_primary'
```

### 5. Check Test Coverage
```bash
pytest tests/ -v
```

## API Endpoints

### POST /payments/decide
Main payment decision endpoint with agent assistance.

**Headers:**
- `X-API-Key`: Required API key for authentication

**Sample Request:**
```bash
curl -X 'POST' \
  'http://localhost:8000/payments/decide' \
  -H 'accept: application/json' \
  -H 'x-api-key: test_key_primary' \
  -H 'Content-Type: application/json' \
  -d '{
  "customerId": "c_123",
  "amount": 125.50,
  "currency": "USD",
  "payeeId": "p_789",
  "idempotencyKey": "uuid-1"
}'
```

**Sample Response:**
```json
{
  "decision": "review",
  "reasons": ["recent_disputes", "amount_above_daily_threshold"],
  "agentTrace": [
    {"step": "plan", "detail": "Check balance, risk, and limits"},
    {"step": "tool:getBalance", "detail": "balance=300.00, daily_spent=150.00/200.00"},
    {"step": "tool:getRiskSignals", "detail": "recent_disputes=2, device_change=true"},
    {"step": "decision", "detail": "Final decision: review"}
  ],
  "requestId": "req_abc123"
}
```

### GET /metrics
Metrics endpoint that displays total requests, decision counts, p95 latency, average latency

**Headers:**
- `X-API-Key`: Required API key for authentication

**Sample Request:**
```bash
curl -X 'GET' \
  'http://localhost:8000/metrics' \
  -H 'accept: application/json' \
  -H 'x-api-key: test_key_primary'
```

**Sample Response:**
```json
{
  "stats": {
    "total_requests": 3,
    "decisions": {
      "review": 1
    },
    "avg_latency_ms": 10.25,
    "p95_latency_ms": 16.61
  }
}
```

## Features Implemented

### ✅ Core Requirements
- **Agent System**: Full orchestrator with planning, tool calls, and retry logic
- **Decision Logic**: allow/review/block based on balance, daily limits ($200), and risk signals
- **Idempotency**: Duplicate requests return identical responses
- **Rate Limiting**: 5 requests/second per customer (hard block)
- **Security**: API key validation, PII redaction in logs
- **Concurrency**: Safe balance reservation with optimistic locking
- **Observability**: Structured logging, metrics, correlation IDs

### ✅ Data Stores
- **SQLite Database**: Customers, balances, payments, cases, risk signals
- **Real Data**: Pre-populated with sample customers and risk profiles

### ✅ Agent Tools
- **getBalance**: Check customer balance and daily spending
- **getRiskSignals**: Assess device changes and recent disputes
- **createCase**: Create manual review cases

### ✅ Security & Privacy
- **API Key Management**: Multiple valid keys in database
- **PII Redaction**: Customer IDs redacted in all logs
- **Input Validation**: Comprehensive request validation
- **Rate Limiting**: Token bucket with cleanup

### ✅ Unit Test Coverage

**Test Cases:**
- Idempotency validation
- Rate limiting (5 req/sec enforcement)
- Payment decision paths (allow/review/block)
- Authentication and input validation
- Metrics collection

## Sample Data

For a comprehensive overview of the database schema and initial sample data, see [DatabaseSchema.md](./DatabaseSchema.md).


### Valid API Keys
- `test_key_primary` - Primary test key
- `test_key_secondary` - Secondary test key  
- `prod_key_main` - Production main key

### Sample Customers
- `c_123` - Alice (has disputes, device change)
- `c_456` - Bob (near daily limit)
- `c_789` - Charlie (low balance)
- `c_999` - Diana (good standing)



## Notes on

### Performance
Numerous performance-oriented optimizations have been systematically integrated across the project to ensure efficient and reliable execution. Connection pooling is handled via context managers to eliminate unnecessary overhead, while asynchronous programming with async/await ensures non-blocking execution of internal tools. Input validation is performed upfront using Pydantic, allowing business logic to operate on clean, structured data. For rate limiting, the system uses a token bucket algorithm with constant-time operations per request, backed by in-memory storage to avoid database hits. A periodic cleanup mechanism runs every five minutes to remove stale buckets and maintain efficiency. Metrics are collected using a deque-based latency tracker that retains the last 1000 requests for accurate P95 calculations, all with minimal overhead.


### Security
The system incorporates multiple layers of security to safeguard sensitive data and ensure robust access control. Personally identifiable information (PII) is protected through structured logging that isolates PII fields for easy redaction, and all logs automatically redact customer identifiers. Agent traces are designed to exclude PII by using generic, descriptive steps, while request-level logging in middleware ensures that sensitive fields are consistently redacted. Authentication is enforced via header-based API key validation, with keys stored in the database and marked as active or inactive. The system supports multiple keys for different environments, including primary, secondary, and production use cases. Input security is maintained through strict Pydantic validation, which enforces type safety and boundary checks, and currency inputs are restricted to a whitelist—currently allowing only USD—to prevent misuse or unexpected values.



### Observability
The observability system is designed to provide clear, structured insights into application behavior during runtime. Logs are currently emitted in structured JSON format and are visible on stdout, enabling real-time monitoring. Each incoming request is assigned a unique request ID, which propagates consistently across all components to maintain traceability.


### Agent
The agent system is designed with a suite of tools and robust decision-making logic to support secure and efficient transaction evaluation. It includes three core tools: `getBalance`, which checks account balance and enforces a $200 default daily spending limit; `getRiskSignals`, which evaluates recent disputes and device changes by querying a live risk signals table; and `createCase`, which initiates manual review cases linked to payment records for potential block or review actions. Each tool supports up to two retries with exponential backoff to ensure reliability. Guardrails are in place to handle tool failures and all agent actions are logged for auditability. Decisions are made using a structured matrix: transactions are allowed if the balance is sufficient, fewer than two risk factors are present, and spending is within the daily limit; flagged for review if one or two risk factors are detected; and blocked if the balance is insufficient or three or more risk factors are identified. Every decision is accompanied by detailed reasoning in the `agentTrace` to maintain transparency and support debugging.
