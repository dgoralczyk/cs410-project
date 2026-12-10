#!/bin/sh
# ###########################################################################
#
# Filename: generate_analysis.sh
#
# Purpose:  Master pipeline script that sequentially rebuilds the corpus,
#           runs the evaluation suite, and verifies scoring invariants and
#           determinism across the workspace.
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

BUILD_CORPUS_SCRIPT="build_corpus.sh"
RUN_EVAL_SCRIPT="run_eval.sh"
VERIFY_INVARIANTS_SCRIPT="verify_invariants.sh"

for script_path in "$SCRIPT_DIR/$BUILD_CORPUS_SCRIPT" "$SCRIPT_DIR/$RUN_EVAL_SCRIPT" "$SCRIPT_DIR/$VERIFY_INVARIANTS_SCRIPT"; do
    if [ ! -f "$script_path" ]; then
        echo "Error: required script not found at $script_path" >&2
        exit 1
    fi
done

echo "Generating Analysis..."
echo ""
echo "[1/3 ${BUILD_CORPUS_SCRIPT}] Rebuilding corpus..."
sh "$SCRIPT_DIR/$BUILD_CORPUS_SCRIPT"

echo ""
echo "[2/3 ${RUN_EVAL_SCRIPT}] Running evaluation suite..."
sh "$SCRIPT_DIR/$RUN_EVAL_SCRIPT"

echo ""
echo "[3/3 ${VERIFY_INVARIANTS_SCRIPT}] Verifying invariants and determinism..."
sh "$SCRIPT_DIR/$VERIFY_INVARIANTS_SCRIPT"

echo ""
echo "Analysis generation complete."

