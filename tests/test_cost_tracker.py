import httpx
from fastapi.testclient import TestClient

from ai_cost_tracker import UsageStore, create_app, estimate_cost
from ai_cost_tracker.app import Settings
from ai_cost_tracker.cli import build_parser


def test_cost_math():
    assert abs(estimate_cost("gpt-4o-mini", 1000, 1000) - 0.00075) < 1e-12
    assert estimate_cost("unknown-model", 1000, 0) > 0


def test_store_stats():
    s = UsageStore()
    s.record("app", "m", 10, 5, 0.001, 12.5, 200)
    s.record("app", "m", 20, 5, 0.002, 17.5, 200)
    st = s.stats("app")
    assert st["requests"] == 2 and st["total_tokens"] == 40
    assert abs(st["avg_latency_ms"] - 15) < 1e-9


def handler(request):
    return httpx.Response(
        200,
        json={
            "choices": [],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
        },
    )


def test_proxy_logs_usage():
    store = UsageStore()
    settings = Settings(upstream_base_url="https://upstream.test/v1", db_path=":memory:")
    app = create_app(settings, store=store, transport=httpx.MockTransport(handler))
    with TestClient(app) as c:
        r = c.post(
            "/v1/chat/completions",
            headers={"x-project": "support"},
            json={"model": "gpt-4o-mini", "messages": []},
        )
        assert r.status_code == 200 and r.headers["x-project"] == "support"
        st = c.get("/stats", params={"project": "support"}).json()
        assert st["totals"]["requests"] == 1 and st["totals"]["total_tokens"] == 20
        assert st["totals"]["estimated_cost"] > 0


def test_proxy_upstream_error_logged():
    def bad(request):
        raise httpx.ConnectError("down", request=request)

    store = UsageStore()
    app = create_app(Settings(db_path=":memory:"), store=store, transport=httpx.MockTransport(bad))
    with TestClient(app) as c:
        assert (
            c.post("/v1/chat/completions", json={"model": "m", "messages": []}).status_code == 502
        )
    assert store.stats()["requests"] == 1


def test_cli_defaults():
    a = build_parser().parse_args([])
    assert a.port == 8081 and a.db_path.endswith("cost_tracker.db")
