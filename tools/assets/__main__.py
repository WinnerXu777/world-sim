"""``python -m tools.assets <stage> ...``: one entry point for every pipeline stage."""
from __future__ import annotations

import importlib
import sys

STAGES = {"bootstrap": "bootstrap", "queue": "asset_queue", "brief": "brief", "generate": "generate", "review": "review",
          "cleanup2d": "cleanup2d", "check": "check", "catalog": "catalog"}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in STAGES:
        print("usage: python -m tools.assets {" + ",".join(STAGES) + "} ...\n")
        print(importlib.import_module("tools.assets").__doc__)
        return 2
    from tools.assets.common import PipelineError
    mod = importlib.import_module(f"tools.assets.{STAGES[argv[0]]}")
    try:
        return mod.main(argv[1:])
    except PipelineError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
