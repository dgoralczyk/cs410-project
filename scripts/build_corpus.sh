#!/bin/sh
# ###########################################################################
#
# Filename: build_corpus.sh
#
# Purpose:  Validates input paths and runs format_dataset.py to build
#           DIY_corpus.json from DIY_dataset.csv, tool_ontology.json, and
#           tool_synonyms.json.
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
FORMATTER="$CODE_DIR/format_dataset.py"
INPUT_CSV="$SCRIPT_DIR/../data/diy_dataset/input_csv/DIY_dataset.csv"
OUTPUT_JSON="$SCRIPT_DIR/../data/diy_dataset/corpus/DIY_corpus.json"
ONTOLOGY="$SCRIPT_DIR/../data/ontologies/tool_ontology.json"
SYNONYMS="$SCRIPT_DIR/../data/ontologies/tool_synonyms.json"

if [ ! -f "$FORMATTER" ]; then
    echo "Error: formatter script not found at $FORMATTER" >&2
    exit 1
fi

if [ ! -f "$INPUT_CSV" ]; then
    echo "Error: input CSV not found at $INPUT_CSV" >&2
    exit 1
fi

if [ ! -f "$ONTOLOGY" ]; then
    echo "Error: ontology file not found at $ONTOLOGY" >&2
    exit 1
fi

if [ ! -f "$SYNONYMS" ]; then
    echo "Error: synonyms file not found at $SYNONYMS" >&2
    exit 1
fi

mkdir -p "$(dirname -- "$OUTPUT_JSON")"

PYTHONPATH="$CODE_DIR${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH

python "$FORMATTER" \
    --input-csv "$INPUT_CSV" \
    --output-json "$OUTPUT_JSON" \
    --ontology "$ONTOLOGY" \
    --synonyms "$SYNONYMS"

