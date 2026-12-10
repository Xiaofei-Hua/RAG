"""Run the production chat app with evaluation-only scopes and evidence receipts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def source_names(evidence):
    return sorted(
        {
            source
            for row in evidence or []
            if (source := row.get("source") or (row.get("metadata") or {}).get("source"))
        }
    )


class ScopedHarness:
    """Inject only the frozen benchmark scope, preserving normal graph behavior."""

    def __init__(self, harness, cases):
        self.harness = harness
        self.scopes = {case["query"]: case["allowed_sources"] for case in cases}
        self.receipts = {}

    def __getattr__(self, name):
        return getattr(self.harness, name)

    def _arguments(self, query, kwargs):
        sources = self.scopes.get(query)
        if sources:
            kwargs["shared_state"] = {
                **kwargs.get("shared_state", {}),
                "filter_expr": "source in " + json.dumps(sources, ensure_ascii=False),
            }
        return kwargs

    def _record(self, session, shared):
        self.receipts[session] = {
            "generation_sources": source_names(shared.get("generation_evidence")),
            "retrieved_sources": source_names(shared.get("retrieval_evidence")),
            "grounding": shared.get("grounding_assessment"),
        }

    async def ainvoke(self, query, **kwargs):
        result = await self.harness.ainvoke(query, **self._arguments(query, kwargs))
        self._record(kwargs.get("thread_id"), result.get("shared_state") or {})
        return result

    async def astream(self, query, **kwargs):
        shared = {}
        async for event in self.harness.astream(query, **self._arguments(query, kwargs)):
            if isinstance(event, tuple) and len(event) == 2 and event[0] == "updates":
                for update in event[1].values():
                    if isinstance(update, dict):
                        shared.update(update.get("shared_state") or {})
            yield event
        self._record(kwargs.get("thread_id"), shared)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    cases = json.loads(args.bundle.read_text())["cases"]
    from scripts.acceptance_runtime import configure, install_identity_probe

    configure(args.root)
    from scripts.model_profile import install_public_input_capture

    install_public_input_capture(args.root / "public-model-inputs.jsonl")
    import uvicorn
    from fastapi.routing import APIRoute

    import agent.harness as harness_module
    from api.main import app

    original_getter = harness_module.get_agent_harness
    proxy = None

    def getter():
        nonlocal proxy
        if proxy is None:
            proxy = ScopedHarness(original_getter(), cases)
        return proxy

    def receipt(session: str):
        return proxy.receipts.get(session, {}) if proxy is not None else {}

    harness_module.get_agent_harness = getter
    install_identity_probe(app)
    app.router.routes.insert(
        0,
        APIRoute(
            "/_benchmark/receipt/{session}", receipt, methods=["GET"], include_in_schema=False
        ),
    )
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
