# ai-cost-tracker

OpenAI-compatible proxy that logs token usage, latency, status, and estimated cost per project and model in SQLite.

Built in Python for local AI, LLM, and RAG engineering workflows—designed to run offline with deterministic tests and zero paid API dependencies.

## Problem

Teams need visibility into LLM spend before a surprising invoice arrives. This proxy forwards chat completions unchanged while recording usage to a local database and exposing aggregate statistics.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Start the tracker against Ollama:

```bash
ai-cost-tracker --upstream-base-url http://localhost:11434/v1 --port 8081
```

3. Send a request with a project header and inspect stats:

```bash
curl -s http://localhost:8081/v1/chat/completions -H "x-project: support" -H "Content-Type: application/json" -d '{"model":"llama3.1","messages":[{"role":"user","content":"Hello"}]}'
curl -s "http://localhost:8081/stats?project=support"
```

## Architecture

`app.py` proxies `/v1/chat/completions`, measures elapsed time, reads provider `usage`, and writes one row through `store.py`. `pricing.py` contains USD-per-1K-token defaults and a fallback price used when a model is absent from the table.

## Usage

```python
from ai_cost_tracker import UsageStore, estimate_cost

print(estimate_cost("gpt-4o-mini", 1000, 500))
store = UsageStore("data/cost_tracker.db")
print(store.stats("support"))
```

Endpoints: `POST /v1/chat/completions`, `GET /stats?project=NAME`, `GET /usage?limit=50`, and `GET /health`.

CLI flags: `--upstream-base-url`, `--upstream-api-key`, `--db-path`, `--host`, and `--port`.

## License

Apache-2.0. See [LICENSE](LICENSE).
