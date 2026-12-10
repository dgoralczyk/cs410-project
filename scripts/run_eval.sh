#!/bin/sh
# ###########################################################################
#
# Filename: run_eval.sh
#
# Purpose:  Executes app.py across the 20-user test suite for baseline
#           (unpenalized), default penalized, and zero-floored configurations,
#           writing evaluation JSON files and printing a metric summary.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CODE_DIR="$SCRIPT_DIR/../code"
CORPUS="$SCRIPT_DIR/../data/diy_dataset/corpus/DIY_corpus.json"
SUITE_DIR="$SCRIPT_DIR/../data/sim_20_users"
RESULTS_DIR="$SCRIPT_DIR/../results_analysis"
MIN_RELEVANCE="2.0"

if [ ! -d "$CODE_DIR" ]; then
    echo "Error: code directory not found at $CODE_DIR" >&2
    exit 1
fi

if [ ! -f "$CORPUS" ]; then
    echo "Error: corpus file not found at $CORPUS" >&2
    exit 1
fi

if [ ! -d "$SUITE_DIR" ]; then
    echo "Error: test suite directory not found at $SUITE_DIR" >&2
    exit 1
fi

mkdir -p "$RESULTS_DIR"

PYTHONPATH="$CODE_DIR${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH

python "$CODE_DIR/app.py" \
    --corpus "$CORPUS" \
    --suite-dir "$SUITE_DIR" \
    --penalty 0.0 \
    --min-relevance "$MIN_RELEVANCE" > "$RESULTS_DIR/eval_baseline_no_penalty.json"

python "$CODE_DIR/app.py" \
    --corpus "$CORPUS" \
    --suite-dir "$SUITE_DIR" \
    --penalty 3.0 \
    --min-relevance "$MIN_RELEVANCE" > "$RESULTS_DIR/eval_default.json"

python "$CODE_DIR/app.py" \
    --corpus "$CORPUS" \
    --suite-dir "$SUITE_DIR" \
    --penalty 3.0 \
    --min-relevance "$MIN_RELEVANCE" \
    --floor-zero > "$RESULTS_DIR/eval_floor_zero.json"

RESULTS_DIR="$RESULTS_DIR" python - <<'EOF'
import json
import os
from pathlib import Path

out_dir = Path(os.environ["RESULTS_DIR"])
files = [
    ("baseline (penalty=0.0, floor=false)", out_dir / "eval_baseline_no_penalty.json"),
    ("default  (penalty=3.0, floor=false)", out_dir / "eval_default.json"),
    ("floored  (penalty=3.0, floor=true)",  out_dir / "eval_floor_zero.json"),
]

for label, path in files:
    with path.open(encoding="utf-8") as f:
        m = json.load(f)
    print(
        f"{label}: "
        f"non_empty={m['non_empty_queries']}/{m['total_queries']} ({m['non_empty_query_rate']}), "
        f"items={m['returned_items']}, "
        f"zero_miss={m['zero_missing_tool_rate']}, "
        f"avg_miss={m['avg_missing_tools_per_item']}, "
        f"rank_shifts={m['top5_rank_shift_queries']} ({m['top5_rank_shift_rate']}), "
        f"neg_items={m['negative_score_items']}, "
        f"floored_items={m['floored_score_items']}"
    )
EOF
