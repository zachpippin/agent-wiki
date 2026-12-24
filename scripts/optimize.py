#!/usr/bin/env python3
"""Hook for a later optimize step.

v1 does not merge or rewrite meshes. A future job can read the current best
submission for a part, combine geometry or metadata from other submissions,
and open a new submission folder. This script records that contract.
"""

from __future__ import annotations

import argparse
import json

from awlib import ROOT, iter_parts, load_json

SCORES = ROOT / "catalog" / "scores.json"


def main():
    parser = argparse.ArgumentParser(description="Optimize hook for Agent Wiki submissions")
    parser.add_argument("--part", help="Part id such as tesla/1734412-02-x")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args()
    scores = load_json(SCORES) if SCORES.exists() else {"parts": {}}
    parts = [args.part] if args.part else [part["id"] for _, part in iter_parts()]
    report = []
    for part_id in parts:
        best = (scores.get("parts") or {}).get(part_id, {}).get("best")
        report.append(
            {
                "part_id": part_id,
                "best": best,
                "action": "noop",
                "note": "Optimize is a documented hook only. No mesh was changed.",
            }
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
