# rate-limiter

A small but interview-ready **rate limiter prototype** in Python.

This repository is designed for two purposes:
- as a runnable **local MVP** for a rate limiter system design discussion
- as a clean foundation for upgrading to a **Redis + Lua distributed rate limiter**

Current implementation includes:
- **Token Bucket** — primary implementation
- **Sliding Window** — comparison implementation
- per-key limiting (`user_id`, `api_key`, `tenant_id`, etc.)
- consistent decision output: `allowed`, `remaining`, `retry_after_seconds`
- unit tests and a CLI demo

> Repo name: `rate-limiter`
> 
> Python package path remains `rate_limiter_demo` for this prototype to keep imports simple.

---

## Project overview

When an interviewer asks “design a distributed rate limiter”, the most convincing path is usually:

1. define the API contract first
2. implement a correct single-node version first
3. explain how to move state into shared storage
4. discuss atomicity, hot keys, observability, and scaling trade-offs

That is exactly what this project demonstrates.

---

## Supported algorithms

### 1) Token Bucket

File: `src/rate_limiter_demo/token_bucket.py`

Why it is the primary implementation:
- supports burst traffic naturally
- small per-key state
- simple refill model
- easy to migrate to Redis + Lua
- a practical default for APIs, gateways, and backend services

Per-key state:
- `tokens`
- `updated_at`

Config:
- `capacity`: max tokens in the bucket
- `refill_rate_per_second`: refill speed

### 2) Sliding Window

File: `src/rate_limiter_demo/sliding_window.py`

Why it is included:
- easier to explain semantically: “at most N requests in the last T seconds”
- useful as a comparison point in interviews

Trade-off:
- exact implementation stores timestamp history per key
- heavier state than token bucket under high QPS
- distributed implementation is usually more expensive

---

## Decision contract

Both implementations return the same `RateLimitDecision` structure:

```python
{
  "key": "user_123",
  "algorithm": "token_bucket",
  "allowed": True,
  "remaining": 4,
  "retry_after_seconds": 0.0,
  "limit": 5,
  "metadata": {...}
}
```

Field meaning:
- `allowed`: whether the request is accepted
- `remaining`: remaining quota after this decision
- `retry_after_seconds`: how long to wait before retrying when denied
- `limit`: configured limit or capacity
- `metadata`: debug/observability fields

---

## Project structure

```text
rate-limiter-demo/
├── README.md
├── pyproject.toml
├── src/
│   └── rate_limiter_demo/
│       ├── __init__.py
│       ├── demo.py
│       ├── models.py
│       ├── sliding_window.py
│       └── token_bucket.py
└── tests/
    └── test_rate_limiters.py
```

---

## How to run the demo

### Option A: run directly with `PYTHONPATH`

```bash
cd /Users/suyu/.openclaw/workspace-coder/coder/projects/rate-limiter-demo
PYTHONPATH=src python3 -m rate_limiter_demo.demo --algorithm token_bucket --key user_123 --requests 8 --interval 0.2
```

Run the sliding window demo:

```bash
PYTHONPATH=src python3 -m rate_limiter_demo.demo --algorithm sliding_window --key user_123 --requests 8 --interval 0.2
```

### Option B: install editable package first

```bash
cd /Users/suyu/.openclaw/workspace-coder/coder/projects/rate-limiter-demo
python3 -m pip install -e .
python3 -m rate_limiter_demo.demo --algorithm token_bucket
```

---

## How to run tests

### Standard library only

```bash
cd /Users/suyu/.openclaw/workspace-coder/coder/projects/rate-limiter-demo
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### After editable install

```bash
python3 -m unittest discover -s tests -v
```

---

## Example usage

### Token Bucket

```python
from rate_limiter_demo import TokenBucketRateLimiter

limiter = TokenBucketRateLimiter(capacity=5, refill_rate_per_second=2.0)
result = limiter.allow("api_key_abc")
print(result.to_dict())
```

### Sliding Window

```python
from rate_limiter_demo import SlidingWindowRateLimiter

limiter = SlidingWindowRateLimiter(limit=5, window_seconds=2.0)
result = limiter.allow("user_42")
print(result.to_dict())
```

---

## Interview talking points

A concise way to explain this project in an interview:

### Why Token Bucket as the main implementation?
- good engineering default for request limiting
- supports bursts without allowing unlimited spikes
- low state overhead
- straightforward `retry_after` calculation
- easy to convert to shared-state Redis logic

### Why also include Sliding Window?
- the semantics are intuitive
- it shows algorithm comparison ability
- it helps explain state/accuracy/performance trade-offs

### Good trade-off summary
- **Token Bucket**: more practical as the default implementation
- **Sliding Window**: more intuitive rule expression, often heavier in production

### Strong system-design answer flow
1. define the request/response contract
2. choose token bucket as the default algorithm
3. store `tokens + updated_at` per key
4. move state from process memory to Redis for distributed sharing
5. use Lua for atomic refill + check + deduct
6. discuss TTL, hot keys, config storage, metrics, and multi-level limiting

---

## Upgrading to a distributed Redis + Lua version

The core idea is simple:

> move limiter state from in-process memory to shared storage.

### Recommended architecture

```text
Client
  -> API Gateway / Service
  -> Rate Limiter middleware/library
  -> Redis (shared state)
```

All application instances read and update the same Redis state.

### Token Bucket state in Redis

Per key, store:
- `tokens`
- `updated_at_ms`

A typical Redis key shape:

```text
rate_limit:{key}
```

Use a Redis hash or compact serialized value.

### Why Lua is needed

A single limit decision is not just one operation. It includes:
- read current state
- compute refill based on elapsed time
- decide allow/deny
- deduct tokens if allowed
- write new state
- set TTL

If these are split across multiple normal Redis commands, concurrent requests can race.

Lua lets Redis execute the full decision atomically.

### Redis + Lua pseudo flow

```lua
-- input: key, now_ms, capacity, refill_rate_per_sec, requested_tokens
-- load tokens and updated_at
-- initialize if absent
-- compute elapsed time
-- refill tokens up to capacity
-- if enough tokens:
--   deduct and allow
-- else:
--   deny and compute retry_after
-- save updated state
-- set TTL for idle-key cleanup
-- return allowed, remaining, retry_after
```

### Production concerns to mention

#### 1. TTL / idle-key cleanup
Inactive keys should expire automatically.

#### 2. Hot keys
A very hot user or tenant may overload one Redis shard.
Possible mitigations:
- accept it for MVP
- add sharding / hashing strategy
- use hierarchical limiting
- add local protective limits in front

#### 3. Time source
The in-memory version uses `time.monotonic()`.
For distributed systems, prefer:
- Redis server time inside Lua, or
- application-supplied timestamps with awareness of clock skew

#### 4. Config management
Real systems often need different quotas by:
- user tier
- endpoint
- tenant
- environment

Typical design:
- store policy in DB/config service
- cache in app layer
- refresh asynchronously

#### 5. Multi-level limiting
Production systems often combine multiple layers:
- per-user
- per-api-key
- per-IP
- per-endpoint
- global protection limiter

---

## What this MVP intentionally does not include

To keep the prototype focused, it does **not** include yet:
- Redis integration
- Lua script implementation
- FastAPI or HTTP middleware
- Prometheus metrics
- load testing scripts
- dynamic policy configuration
- distributed clock handling
- multi-level composed limiters

That is intentional: for an interview prototype, this keeps the core clean and explainable.

---

## Potential next steps

A natural upgrade path:

1. introduce a `StateStore` abstraction
2. keep `InMemoryStateStore` for local tests
3. add `RedisStateStore`
4. move token-bucket critical section into Lua
5. add FastAPI middleware demo
6. expose metrics (`allow`, `deny`, `retry_after`, active keys)
7. add simple benchmark / load-test scripts

---

## License

No license has been added yet. Add one before broader public reuse if needed.
