from __future__ import annotations

import argparse
import json

from api.config import Settings
from api.index_metrics import evaluate_index_metrics


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata-prefix", default="metadata")
    parser.add_argument("--segment-count", type=int, default=1)
    parser.add_argument("--max-results", type=int, default=1000)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings()
    metrics = evaluate_index_metrics(
        settings=settings,
        metadata_prefix=args.metadata_prefix,
        segment_count=args.segment_count,
        max_results=args.max_results,
    )
    print(json.dumps(metrics, ensure_ascii=True))


if __name__ == "__main__":
    main()
