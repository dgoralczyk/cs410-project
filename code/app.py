# ###########################################################################
#
# Filename: app.py
#
# Purpose:  Implements the core BM25 lexical retrieval and inventory-aware
#           ranking engine, including implicit tool dependency resolution,
#           missing-tool penalty scoring, score-invariant checks, and CLI
#           evaluation across multi-user test suites.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################
import argparse
import json
from pathlib import Path
import re
from typing import Any

from rank_bm25 import BM25Okapi

from format_dataset import (
    ALL_STOP_WORDS,
    DOMAIN_STOP_WORDS,
    canonicalize_tool_name,
    generate_descriptive_title,
    load_tool_dependencies,
    load_tool_synonyms,
    stem_token,
    tokenize_text,
)
from project_paths import (
    DIY_CORPUS_JSON_PATH,
    TOOL_ONTOLOGY_PATH,
    TOOL_SYNONYMS_PATH,
)

DEFAULT_SUITE_DIR = Path(__file__).resolve().parent.parent / "data" / "sim_20_users"


def _dedupe_str_list(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in values:
        text = str(item).strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _normalize_tokens(tokens: list[str], syn_map: dict[str, str]) -> list[str]:
    normalized: list[str] = []
    for tok in tokens:
        t = str(tok).strip().lower()
        if not t or t in ALL_STOP_WORDS:
            continue
        if len(t) == 1 and not t.isdigit():
            continue
        mapped = canonicalize_tool_name(t, syn_map)
        for piece in tokenize_text(mapped, filter_stop_words=True):
            st = stem_token(piece)
            if st and st not in ALL_STOP_WORDS:
                normalized.append(st)
    return normalized


def resolve_implicit_dependencies(
    explicit_tools: list[str],
    dependencies: dict[str, list[str]] | None = None,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
) -> list[str]:
    deps_map = dependencies if dependencies is not None else load_tool_dependencies(ontology_path)
    resolved: list[str] = []
    seen: set[str] = set()
    stack = list(reversed([t.lower() for t in _dedupe_str_list(explicit_tools)]))

    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        resolved.append(current)
        for dep in reversed(deps_map.get(current, [])):
            dep_clean = str(dep).strip().lower()
            if dep_clean and dep_clean not in seen:
                stack.append(dep_clean)

    return resolved


def score_candidate(
    base_score: float,
    required_tools: list[str],
    effective_tools: list[str],
    penalty_weight: float,
    floor_zero: bool = False,
) -> dict[str, Any]:
    req_ordered = [t.lower() for t in _dedupe_str_list(required_tools)]
    eff_set = {t.lower() for t in _dedupe_str_list(effective_tools)}

    matching_tools = [t for t in req_ordered if t in eff_set]
    missing_tools = [t for t in req_ordered if t not in eff_set]

    penalty = len(missing_tools) * float(penalty_weight)
    raw_final = float(base_score) - penalty
    final_score = max(0.0, raw_final) if floor_zero else raw_final

    assert set(matching_tools).issubset(eff_set), "matching_tools must be subset of effective_tools"
    assert set(missing_tools).isdisjoint(eff_set), "missing_tools must not overlap effective_tools"
    assert set(matching_tools) | set(missing_tools) == set(req_ordered), "partition invariant violated"
    if floor_zero:
        assert final_score >= 0.0, "floored score must be non-negative"

    return {
        "base_bm25": round(float(base_score), 4),
        "matching_tools": matching_tools,
        "missing_tools": missing_tools,
        "penalty": round(penalty, 4),
        "raw_final_score": round(raw_final, 4),
        "final_score": round(final_score, 4),
    }


def load_corpus_records(
    corpus_path: str | Path = DIY_CORPUS_JSON_PATH,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
) -> list[dict[str, Any]]:
    _ = load_tool_dependencies(ontology_path)
    syn_map = load_tool_synonyms(synonyms_path)

    c_path = Path(corpus_path)
    if not c_path.exists():
        return []
    raw = json.loads(c_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []

    records: list[dict[str, Any]] = []
    used_titles: set[str] = set()

    for idx, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue

        doc_id = str(item.get("doc_id") or f"proj_{idx:03d}")
        req_tools = _dedupe_str_list(
            [canonicalize_tool_name(t, syn_map) for t in (item.get("required_tools") or [])]
        )

        raw_title = str(item.get("title") or doc_id).strip()
        if not raw_title or re.fullmatch(r"project\s+\d+", raw_title.lower()):
            title = generate_descriptive_title(
                content,
                req_tools,
                raw_title or doc_id,
                used_titles=used_titles,
            )
        else:
            title = raw_title
            used_titles.add(title.lower())

        existing_doc_tokens = item.get("doc_tokens")
        if isinstance(existing_doc_tokens, list) and existing_doc_tokens:
            doc_tokens = _normalize_tokens(existing_doc_tokens, syn_map)
        else:
            base_tokens = tokenize_text(
                f"{title} {content} {' '.join(req_tools)}",
                filter_stop_words=True,
            )
            doc_tokens = _normalize_tokens(base_tokens, syn_map)

        records.append(
            {
                "doc_id": doc_id,
                "source_row": item.get("source_row"),
                "title": title,
                "content": content,
                "category": str(item.get("category") or ""),
                "required_tools": req_tools,
                "doc_tokens": doc_tokens,
            }
        )
    return records


class InventoryAwareSearchEngine:
    def __init__(
        self,
        records: list[dict[str, Any]],
        penalty_weight: float = 3.0,
        min_relevance_score: float = 2.0,
        floor_zero: bool = False,
        synonyms: dict[str, str] | None = None,
        synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
    ):
        self.records = records
        self.penalty_weight = float(penalty_weight)
        self.min_relevance_score = float(min_relevance_score)
        self.floor_zero = bool(floor_zero)
        self.syn_map = synonyms if synonyms is not None else load_tool_synonyms(synonyms_path)
        self._stemmed_records_tokens = [
            _normalize_tokens(r.get("doc_tokens") or [], self.syn_map)
            for r in self.records
        ]
        self.bm25 = BM25Okapi(self._stemmed_records_tokens) if self._stemmed_records_tokens else None

    def _prepare_query_tokens(self, query: str) -> list[str]:
        raw_tokens = tokenize_text(query, filter_stop_words=True)
        return _normalize_tokens(raw_tokens, self.syn_map)

    def _passes_relevance_guardrail(self, query_tokens: list[str], doc_tokens: list[str]) -> bool:
        meaningful_q = {
            stem_token(t)
            for t in query_tokens
            if t and stem_token(t) not in (DOMAIN_STOP_WORDS | ALL_STOP_WORDS)
        }
        if not meaningful_q:
            return False
        doc_set = set(doc_tokens)
        overlap = sum(1 for t in meaningful_q if t in doc_set)
        if len(meaningful_q) >= 2:
            return overlap >= 2
        return overlap >= 1

    def rank_unpenalized(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        if not self.bm25 or not self.records:
            return []
        q_tokens = self._prepare_query_tokens(query)
        if not q_tokens:
            return []

        raw_scores = self.bm25.get_scores(q_tokens)
        candidates: list[dict[str, Any]] = []
        for idx, (rec, base_score) in enumerate(zip(self.records, raw_scores)):
            score_val = float(base_score)
            if score_val < self.min_relevance_score:
                continue
            d_tokens = self._stemmed_records_tokens[idx]
            if not self._passes_relevance_guardrail(q_tokens, d_tokens):
                continue
            candidates.append(
                {
                    **rec,
                    "base_bm25": round(score_val, 4),
                    "score": round(score_val, 4),
                }
            )

        candidates.sort(key=lambda x: (-x["base_bm25"], x["doc_id"]))
        return candidates[:top_k]

    def search(
        self,
        query: str,
        effective_tools: list[str],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if not self.bm25 or not self.records:
            return []
        q_tokens = self._prepare_query_tokens(query)
        if not q_tokens:
            return []

        raw_scores = self.bm25.get_scores(q_tokens)
        candidates: list[dict[str, Any]] = []

        for idx, (rec, base_score) in enumerate(zip(self.records, raw_scores)):
            score_val = float(base_score)
            if score_val < self.min_relevance_score:
                continue
            d_tokens = self._stemmed_records_tokens[idx]
            if not self._passes_relevance_guardrail(q_tokens, d_tokens):
                continue

            breakdown = score_candidate(
                base_score=score_val,
                required_tools=rec.get("required_tools") or [],
                effective_tools=effective_tools,
                penalty_weight=self.penalty_weight,
                floor_zero=self.floor_zero,
            )
            candidates.append(
                {
                    **rec,
                    **breakdown,
                    "score": breakdown["final_score"],
                }
            )

        candidates.sort(
            key=lambda x: (
                -x["final_score"],
                len(x["missing_tools"]),
                -x["base_bm25"],
                x["doc_id"],
            )
        )
        return candidates[:top_k]


def evaluate_suite_directory(
    suite_dir: str | Path,
    records: list[dict[str, Any]],
    dependencies: dict[str, list[str]] | None = None,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    penalty_weight: float = 3.0,
    min_relevance_score: float = 2.0,
    top_k: int = 5,
    floor_zero: bool = False,
) -> dict[str, Any]:
    suite_path = Path(suite_dir)
    if not suite_path.exists() or not suite_path.is_dir():
        raise FileNotFoundError(f"Test suite directory not found: {suite_path}")

    user_files = sorted(p for p in suite_path.glob("*.json") if p.is_file())
    deps_map = dependencies if dependencies is not None else load_tool_dependencies(ontology_path)
    engine = InventoryAwareSearchEngine(
        records=records,
        penalty_weight=penalty_weight,
        min_relevance_score=min_relevance_score,
        floor_zero=floor_zero,
    )

    total_queries = 0
    non_empty_queries = 0
    rank_shifts = 0
    all_items: list[dict[str, Any]] = []
    zero_missing_items = 0
    total_missing_count = 0
    negative_score_items = 0
    floored_score_items = 0

    for user_file in user_files:
        payload = json.loads(user_file.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            continue

        seed_tools = (
            payload.get("explicitly_selected_tools")
            if payload.get("explicitly_selected_tools") is not None
            else payload.get("selected_tools")
        )
        effective_tools = resolve_implicit_dependencies(
            _dedupe_str_list(seed_tools or payload.get("effective_tools") or []),
            deps_map,
        )
        queries = _dedupe_str_list(payload.get("queries") or [])

        for q in queries:
            total_queries += 1
            base_top = engine.rank_unpenalized(q, top_k=top_k)
            pen_top = engine.search(q, effective_tools=effective_tools, top_k=top_k)
            if not pen_top:
                continue

            non_empty_queries += 1
            if [x["doc_id"] for x in base_top] != [x["doc_id"] for x in pen_top]:
                rank_shifts += 1

            for item in pen_top:
                all_items.append(item)
                missing = item.get("missing_tools") or []
                if len(missing) == 0:
                    zero_missing_items += 1
                total_missing_count += len(missing)
                raw_score = float(item.get("raw_final_score", item["final_score"]))
                final_score = float(item["final_score"])
                if raw_score < 0.0:
                    negative_score_items += 1
                if final_score == 0.0 and raw_score < 0.0:
                    floored_score_items += 1

    item_count = len(all_items)
    return {
        "suite_dir": str(suite_path.resolve()),
        "user_files_evaluated": len(user_files),
        "penalty_weight": penalty_weight,
        "min_relevance_score": min_relevance_score,
        "floor_zero": floor_zero,
        "total_queries": total_queries,
        "non_empty_queries": non_empty_queries,
        "non_empty_query_rate": round(non_empty_queries / total_queries, 4) if total_queries else 0.0,
        "returned_items": item_count,
        "zero_missing_tool_rate": round(zero_missing_items / item_count, 4) if item_count else 0.0,
        "avg_missing_tools_per_item": round(total_missing_count / item_count, 4) if item_count else 0.0,
        "top5_rank_shift_queries": rank_shifts,
        "top5_rank_shift_rate": round(rank_shifts / non_empty_queries, 4) if non_empty_queries else 0.0,
        "negative_score_items": negative_score_items,
        "negative_score_rate": round(negative_score_items / item_count, 4) if item_count else 0.0,
        "floored_score_items": floored_score_items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="DIY Inventory-Aware Search CLI & Suite Evaluation")
    parser.add_argument("--corpus", default=str(DIY_CORPUS_JSON_PATH), help="Path to DIY_corpus.json")
    parser.add_argument("--suite-dir", default=str(DEFAULT_SUITE_DIR), help="Directory of user JSON files")
    parser.add_argument("--ontology", default=str(TOOL_ONTOLOGY_PATH), help="Path to tool_ontology.json")
    parser.add_argument("--synonyms", default=str(TOOL_SYNONYMS_PATH), help="Path to tool_synonyms.json")
    parser.add_argument("--penalty", type=float, default=3.0, help="Missing tool penalty weight")
    parser.add_argument("--min-relevance", type=float, default=2.0, help="Minimum BM25 score")
    parser.add_argument("--top-k", type=int, default=5, help="Top-K results per query")
    parser.add_argument("--floor-zero", action="store_true", help="Floor final_score at 0.0")
    args = parser.parse_args()

    records = load_corpus_records(
        corpus_path=args.corpus,
        ontology_path=args.ontology,
        synonyms_path=args.synonyms,
    )
    deps_map = load_tool_dependencies(args.ontology)
    metrics = evaluate_suite_directory(
        suite_dir=args.suite_dir,
        records=records,
        dependencies=deps_map,
        ontology_path=args.ontology,
        penalty_weight=args.penalty,
        min_relevance_score=args.min_relevance,
        top_k=args.top_k,
        floor_zero=args.floor_zero,
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()

