# ECom AI Agent Chat Support

AI-powered e-commerce customer support agent built with FastAPI and pydantic-ai, backed by a locally hosted Ollama instance.

---

## Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com) running locally with `qwen3:8b` pulled

```bash
ollama pull qwen3:8b
ollama serve
```

---

## Quickstart

### 1. Clone and create a virtual environment

```bash
cd PydanticAI-Ecom

python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -e ".[dev]"
```

### 3. Configure Ollama URL (if not running on localhost)

```bash
# Windows
set OLLAMA_BASE_URL=http://<your-ollama-ip>:11434/v1

# macOS / Linux
export OLLAMA_BASE_URL=http://<your-ollama-ip>:11434/v1
```

Default is `http://localhost:11434/v1`. Skip this step if Ollama is on the same machine.

### 4. Start the API

```bash
uvicorn main:app --reload
```

API is now live at `http://localhost:8000`.  
Swagger docs at `http://localhost:8000/docs`.

---

## Running Tests

Tests use fake runners and do **not** require Ollama to be running.

```bash
python -m pytest -v
```

---

## Example Requests

**Check order status**

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "cust_123", "session_id": "s1", "message": "What is the status of my order order_789?"}'
```

**Follow-up in the same session**

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "cust_123", "session_id": "s1", "message": "When exactly will it arrive?"}'
```

**Cancel an order**

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "cust_456", "session_id": "s2", "message": "Cancel order order_790, found it cheaper elsewhere"}'
```

---

## Docker

Make sure Ollama is running on your host with `qwen3:8b` pulled before starting the container.

### Build and run

```bash
docker build -t bifrost-api .
docker run -p 8000:8000 -e OLLAMA_BASE_URL=http://host.docker.internal:11434/v1 bifrost-api
```

### Docker Compose

```bash
docker compose up
```

`host.docker.internal` is how the container reaches Ollama on your host machine. On Linux, the `extra_hosts` entry in `docker-compose.yml` maps it to the host gateway automatically — no extra config needed.

---

## Project Structure

```
PydanticAI-Ecom/
├── main.py                        # FastAPI app entry point
├── pyproject.toml                 # Dependencies and project config
├── conftest.py                    # Pytest root anchor
├── Dockerfile
├── docker-compose.yml
└── app/
    ├── core/
    │   ├── config.py              # Settings (reads env vars)
    │   └── exceptions/
    │       ├── base.py            # Domain exception hierarchy
    │       └── handler.py         # Maps exceptions → HTTP status codes
    ├── domain/
    │   ├── models.py              # Product, Order, Customer
    │   ├── security.py            # ThreatLevel, SecurityAlert
    │   └── chat_session.py        # ChatSession domain model
    ├── infrastructure/
    │   ├── database.py            # In-memory mock database
    │   └── security_monitor.py    # Process / resource monitoring
    ├── repositories/
    │   ├── ecommerce_repo.py      # Data access — ecommerce
    │   └── chat_session_repo.py   # Data access — session history
    ├── services/
    │   ├── agent_service.py       # pydantic-ai agent + SecureAgentRunner
    │   └── security_service.py    # RateLimiter, SecurityValidator
    ├── tests/
    │   ├── test_chat_api.py
    │   └── test_chat_api_extended.py
    └── v1/
        ├── schema/chat.py         # ChatRequest (input)
        ├── response/chat.py       # ChatResponse (output)
        └── routes/chat.py         # POST /v1/chat
```

---

## Environment Variables

| Variable          | Default                     | Description         |
| ----------------- | --------------------------- | ------------------- |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama API base URL |
| `OLLAMA_MODEL`    | `qwen3:8b`                  | Model name to use   |
