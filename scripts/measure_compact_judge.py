#!/usr/bin/env python3
"""Measure compact prompt sizes against saved first requests without using the API."""
import argparse
import json

from compact_judge_input import ARCHIVE, MAX_COMPLETION_TOKENS, encode, load_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", help="Archived case IDs, e.g. A002 A005 A032.")
    parser.add_argument("--per-case", action="store_true", help="Include case-level sizes and saved usage.")
    args = parser.parse_args()
    rows = []
    for case in load_archive(ARCHIVE, args.cases):
        if case["record"]["status"] != "ok":
            continue
        row = {
            "case": case["code"],
            "dataset": case["reference"]["dataset"],
            "original_prompt_bytes": sum(len(message["content"].encode("utf-8"))
                                         for message in case["original_messages"]),
            "compact_prompt_bytes": len(case["prompt"].encode("utf-8"))
                                    + len(encode(case["payload"]).encode("utf-8")),
            "original_prompt_tokens": case["original_usage"].get("prompt_tokens"),
        }
        rows.append(row)
    if not rows:
        parser.error("No model responses to measure in this selection.")
    old_bytes = sum(row["original_prompt_bytes"] for row in rows)
    new_bytes = sum(row["compact_prompt_bytes"] for row in rows)
    token_counts = [row["original_prompt_tokens"] for row in rows
                    if row["original_prompt_tokens"] is not None]
    summary = {
        "cases": len(rows),
        "original_prompt_bytes": old_bytes,
        "compact_prompt_bytes": new_bytes,
        "prompt_bytes_reduction_percent": round(100 * (1 - new_bytes / old_bytes), 1),
        "largest_compact_prompt_bytes": max(row["compact_prompt_bytes"] for row in rows),
        "original_first_call_prompt_tokens": sum(token_counts),
        "original_first_calls_with_usage": len(token_counts),
        "compact_max_completion_tokens_per_case": MAX_COMPLETION_TOKENS,
    }
    if args.per_case:
        summary["per_case"] = rows
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
