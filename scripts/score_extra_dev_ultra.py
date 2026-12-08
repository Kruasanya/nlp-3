#!/usr/bin/env python3
"""Grade saved economy Rerank and Decomposition dev runs with Ultra."""
import sys

import score_dev_ultra


if __name__ == '__main__':
    # Keep the original five-system scorer and its resumable manifest unchanged.
    score_dev_ultra.SOURCES = {
        'rerank': ('results/rag_extra/dev131_economy/rerank', False),
        'decomposition': ('results/rag_extra/dev131_economy/decomposition', False),
    }
    try:
        raise SystemExit(score_dev_ultra.main())
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)
