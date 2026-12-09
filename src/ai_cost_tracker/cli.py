"""CLI for ai-cost-tracker."""

from __future__ import annotations

import argparse

import uvicorn

from . import __version__
from .app import Settings, create_app


def build_parser():
    p = argparse.ArgumentParser(
        prog="ai-cost-tracker", description="Track token usage, latency, and estimated LLM cost."
    )
    p.add_argument("--upstream-base-url", default="http://localhost:11434/v1")
    p.add_argument("--upstream-api-key", default="")
    p.add_argument("--db-path", default="./data/cost_tracker.db")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8081)
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    settings = Settings(
        upstream_base_url=a.upstream_base_url,
        upstream_api_key=a.upstream_api_key,
        db_path=a.db_path,
    )
    uvicorn.run(create_app(settings), host=a.host, port=a.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
