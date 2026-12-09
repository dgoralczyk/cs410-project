#!/bin/sh
# ###########################################################################
#
# Filename: verify_invariants.sh
#
# Purpose:  Validates ranking sort order, missing-tool penalty math, run-to-run
#           determinism, and consistency with archived evaluation outputs,
#           writing invariant_verification.json to results_analysis.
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
PENALTY="3.0"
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

PYTHONPATH="$CODE_DIR${PYTHONPATH:+:$PYTHONPATH}" \
CORPUS="$CORPUS" \
SUITE_DIR="$SUITE_DIR" \
RESULTS_DIR="$RESULTS_DIR" \
PENALTY="$PENALTY" \
MIN_RELEVANCE="$MIN_RELEVANCE" \
python - <<'EOF'
import json
import os
from pathlib import Path

from app import (
    InventoryAwareSearchEngine,
    _dedupe_str_list,
    evaluate_suite_directory,
    load_corpus_records,
    resolve_implicit_dependencies,
)
from format_dataset import load_tool_dependencies, load_tool_synonyms
from project_paths import TOOL_ONTOLOGY_PATH, TOOL_SYNONYMS_PATH

corpus_file = Path(os.environ["CORPUS"])
suite_dir = Path(os.environ["SUITE_DIR"])
results_dir = Path(os.environ["RESULTS_DIR"])
penalty_weight = float(os.environ["PENALTY"])
min_relevance = float(os.environ["MIN_RELEVANCE"])

records = load_corpus_records(corpus_file, TOOL_ONTOLOGY_PATH, TOOL_SYNONYMS_PATH)
deps = load_tool_dependencies(TOOL_ONTOLOGY_PATH)
syns = load_tool_synonyms(TOOL_SYNONYMS_PATH)
engine = InventoryAwareSearchEngine(
    records,
    penalty_weight=penalty_weight,
    min_relevance_score=min_relevance,
    synonyms=syns,
)

violations = 0
checked_queries = 0

for uf in sorted(suite_dir.glob("*.json")):
    payload = json.loads(uf.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        continue
    seed = (
        payload.get("explicitly_selected_tools")
        if payload.get("explicitly_selected_tools") is not None
        else payload.get("selected_tools")
    )
    eff = resolve_implicit_dependencies(
        _dedupe_str_list(seed or payload.get("effective_tools") or []),
        deps,
    )
    for q in _dedupe_str_list(payload.get("queries") or []):
        checked_queries += 1
        res = engine.search(q, effective_tools=eff, top_k=5)
        for prev, curr in zip(res, res[1:]):
            k_prev = (-prev["final_score"], len(prev["missing_tools"]), -prev["base_bm25"], prev["doc_id"])
            k_curr = (-curr["final_score"], len(curr["missing_tools"]), -curr["base_bm25"], curr["doc_id"])
            if k_prev > k_curr:
                violations += 1
        for item in res:
            expected_pen = round(len(item["missing_tools"]) * penalty_weight, 4)
            if (
                item["penalty"] != expected_pen
                or round(item["base_bm25"] - item["penalty"], 4) != item["raw_final_score"]
            ):
                violations += 1

m1 = evaluate_suite_directory(
    suite_dir, records, deps, TOOL_ONTOLOGY_PATH,
    penalty_weight=penalty_weight, min_relevance_score=min_relevance,
)
m2 = evaluate_suite_directory(
    suite_dir, records, deps, TOOL_ONTOLOGY_PATH,
    penalty_weight=penalty_weight, min_relevance_score=min_relevance,
)

# Optional cross-check against archived evaluation JSONs in results_analysis
archived_mismatches = []
for fname in ("eval_baseline_no_penalty.json", "eval_default.json", "eval_floor_zero.json"):
    fpath = results_dir / fname
    if fpath.exists():
        archived = json.loads(fpath.read_text(encoding="utf-8"))
        p = float(archived.get("penalty_weight", penalty_weight))
        r = float(archived.get("min_relevance_score", min_relevance))
        fz = bool(archived.get("floor_zero", False))
        fresh = evaluate_suite_directory(
            suite_dir, records, deps, TOOL_ONTOLOGY_PATH,
            penalty_weight=p, min_relevance_score=r, floor_zero=fz,
        )
        if archived != fresh:
            archived_mismatches.append(fname)

summary = {
    "checked_queries": checked_queries,
    "violations": violations,
    "deterministic_match": m1 == m2,
    "archived_mismatches": archived_mismatches,
    "metrics": m1,
}

out_file = results_dir / "invariant_verification.json"
out_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
EOF


