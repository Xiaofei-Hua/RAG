"""Evaluate local model allocation, real filled context and deterministic tasks."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.model_capacity.backend import OllamaBackend
from scripts.model_capacity.runner import run_matrix


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--contexts", nargs="+", type=int, default=[8192, 16384, 32768, 65536])
    parser.add_argument(
        "--phases",
        nargs="+",
        choices=["allocation", "long", "tools"],
        default=["allocation", "long", "tools"],
    )
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:11434")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--thinking", action="store_true")
    parser.add_argument("--policy", choices=["baseline", "strict"], default="baseline")
    parser.add_argument("--scenario", choices=["isolated", "shared-rag"], default="isolated")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if (
        url.scheme != "http"
        or url.hostname != "127.0.0.1"
        or url.username
        or url.path
        or url.query
        or url.fragment
    ):
        parser.error("url must be a literal loopback HTTP origin")
    if any(c not in [8192, 16384, 32768, 65536, 131072, 262144] for c in args.contexts):
        parser.error("unsupported context gradient")
    tokenizer, digest = None, None
    if args.tokenizer:
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(str(args.tokenizer))
        digest = hashlib.sha256(args.tokenizer.read_bytes()).hexdigest()
    backend = OllamaBackend(args.url, args.timeout)
    try:
        run_matrix(
            backend,
            args.models,
            args.contexts,
            args.output,
            phases=args.phases,
            seeds=args.seeds,
            tokenizer=tokenizer,
            tokenizer_sha256=digest,
            thinking=args.thinking,
            temperature=args.temperature,
            policy=args.policy,
            scenario=args.scenario,
        )
    finally:
        backend.close()


if __name__ == "__main__":
    main()
