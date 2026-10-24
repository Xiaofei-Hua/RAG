#!/usr/bin/env python3
"""Verify the locked FlagEmbedding install without loading model weights."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models.flagembedding_dependency import (
    FlagEmbeddingDependencyError,
    require_flagembedding,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify FlagEmbedding metadata, payload, and optional runtime API contract."
    )
    parser.add_argument(
        "--runtime-import",
        action="store_true",
        help="Import BGEM3FlagModel and validate adapter signatures without instantiating it.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use offline-only repair guidance; verification itself never downloads packages.",
    )
    args = parser.parse_args()
    try:
        status = require_flagembedding(
            runtime_import=args.runtime_import,
            offline=args.offline,
        )
    except FlagEmbeddingDependencyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if args.offline:
            print(
                "Rebuild the checksum-verified offline bundle on a compatible online host; "
                "for an upgrade failure, restore the validated backup before retrying.",
                file=sys.stderr,
            )
        return 1

    level = "runtime" if args.runtime_import else "metadata"
    print(f"FlagEmbedding verification passed: version={status.version}, level={level}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
