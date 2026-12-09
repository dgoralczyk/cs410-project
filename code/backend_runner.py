# ###########################################################################
#
# Filename: backend_runner.py
#
# Purpose:  Provides the backend execution and persistence bridge between the
#           search engine and the PyQt5 UI, handling tool-selection JSON
#           storage, single-user runs, and batch file/folder test runs.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################
import json
from pathlib import Path
from typing import Any

from app import (
    InventoryAwareSearchEngine,
    load_corpus_records,
    resolve_implicit_dependencies,
)
from format_dataset import load_tool_dependencies, load_tool_synonyms
from project_paths import (
    DIY_CORPUS_JSON_PATH,
    TOOL_ONTOLOGY_PATH,
    TOOL_SYNONYMS_PATH,
    USER_TOOLS_DIR,
    get_user_selection_path,
    sanitize_user_id,
)


def load_available_tools(ontology_path: str | Path = TOOL_ONTOLOGY_PATH) -> list[str]:
    deps = load_tool_dependencies(ontology_path)
    tools: set[str] = set()
    for parent, children in deps.items():
        if str(parent).strip():
            tools.add(str(parent).strip().lower())
        if isinstance(children, list):
            for dep in children:
                if str(dep).strip():
                    tools.add(str(dep).strip().lower())
    return sorted(tools)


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


def save_user_tool_selection(
    user_id: str,
    selected_tools: list[str],
    queries: list[str],
    output_dir: str | Path = USER_TOOLS_DIR,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
) -> Path:
    safe_user = sanitize_user_id(user_id)
    explicit_tools = [t.lower() for t in _dedupe_str_list(selected_tools)]
    deps_map = load_tool_dependencies(ontology_path)
    effective_tools = resolve_implicit_dependencies(explicit_tools, deps_map)
    explicit_set = set(explicit_tools)
    added_tools = [t for t in effective_tools if t not in explicit_set]

    base_path = Path(output_dir)
    if base_path.name == f"{safe_user}_tool_selections":
        target = base_path / f"{safe_user}_tools.json"
        target.parent.mkdir(parents=True, exist_ok=True)
    else:
        target = get_user_selection_path(
            user_id=safe_user,
            selections_dir=base_path / f"{safe_user}_tool_selections",
            ensure_exists=True,
        )

    payload = {
        "user_id": safe_user,
        "explicitly_selected_tools": explicit_tools,
        "dependency_added_tools": added_tools,
        "effective_tools": effective_tools,
        "selected_tools": effective_tools,
        "queries": _dedupe_str_list(queries),
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def _run_queries_for_payload(
    payload: dict[str, Any],
    engine: InventoryAwareSearchEngine,
    deps_map: dict[str, list[str]],
    fallback_queries: list[str],
    source_label: str,
    top_k: int = 5,
) -> dict[str, Any]:
    raw_user = payload.get("user_id") or payload.get("case_name") or Path(source_label).stem
    user_id = sanitize_user_id(str(raw_user))
    case_name = str(payload.get("case_name") or user_id).strip()

    explicit_tools = [
        t.lower()
        for t in _dedupe_str_list(
            payload.get("explicitly_selected_tools")
            if payload.get("explicitly_selected_tools") is not None
            else payload.get("selected_tools") or []
        )
    ]
    effective_tools = resolve_implicit_dependencies(
        explicit_tools or [t.lower() for t in _dedupe_str_list(payload.get("effective_tools") or [])],
        deps_map,
    )
    explicit_set = set(explicit_tools)
    added_tools = [t for t in effective_tools if t not in explicit_set]

    queries = _dedupe_str_list(payload.get("queries"))
    if not queries:
        queries = _dedupe_str_list(fallback_queries)

    query_results: list[dict[str, Any]] = []
    for q in queries:
        matches = engine.search(q, effective_tools=effective_tools, top_k=top_k)
        query_results.append(
            {
                "query": q,
                "matches": matches,
            }
        )

    return {
        "user_id": user_id,
        "case_name": case_name,
        "source_file": source_label,
        "explicitly_selected_tools": explicit_tools,
        "dependency_added_tools": added_tools,
        "effective_tools": effective_tools,
        "selected_tools": effective_tools,
        "results": query_results,
    }


def process_selected_tools(
    user_id: str,
    selected_tools: list[str],
    queries: list[str],
    corpus_path: str | Path = DIY_CORPUS_JSON_PATH,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
    penalty_weight: float = 3.0,
    min_relevance_score: float = 2.0,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    syn_map = load_tool_synonyms(synonyms_path)
    deps_map = load_tool_dependencies(ontology_path)
    records = load_corpus_records(
        corpus_path=corpus_path,
        ontology_path=ontology_path,
        synonyms_path=synonyms_path,
    )
    engine = InventoryAwareSearchEngine(
        records=records,
        penalty_weight=penalty_weight,
        min_relevance_score=min_relevance_score,
        synonyms=syn_map,
    )

    safe_user = sanitize_user_id(user_id)
    explicit_tools = [t.lower() for t in _dedupe_str_list(selected_tools)]
    effective_tools = resolve_implicit_dependencies(explicit_tools, deps_map)
    explicit_set = set(explicit_tools)
    added_tools = [t for t in effective_tools if t not in explicit_set]

    query_results: list[dict[str, Any]] = []
    for q in _dedupe_str_list(queries):
        matches = engine.search(q, effective_tools=effective_tools, top_k=int(top_k))
        query_results.append(
            {
                "query": q,
                "matches": matches,
            }
        )

    return [
        {
            "user_id": safe_user,
            "case_name": safe_user,
            "source_file": "UI selection",
            "explicitly_selected_tools": explicit_tools,
            "dependency_added_tools": added_tools,
            "effective_tools": effective_tools,
            "selected_tools": effective_tools,
            "results": query_results,
        }
    ]


def process_input_path(
    input_path: str | Path,
    corpus_path: str | Path = DIY_CORPUS_JSON_PATH,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
    penalty_weight: float = 3.0,
    min_relevance_score: float = 2.0,
    top_k: int = 5,
    fallback_queries: list[str] | None = None,
) -> list[dict[str, Any]]:
    target = Path(input_path)
    if not target.exists():
        raise FileNotFoundError(f"Input path does not exist: {target}")

    if target.is_dir():
        json_files = sorted(p for p in target.glob("*.json") if p.is_file())
    elif target.is_file():
        json_files = [target]
    else:
        raise ValueError(f"Unsupported path type: {target}")

    syn_map = load_tool_synonyms(synonyms_path)
    deps_map = load_tool_dependencies(ontology_path)
    records = load_corpus_records(
        corpus_path=corpus_path,
        ontology_path=ontology_path,
        synonyms_path=synonyms_path,
    )
    engine = InventoryAwareSearchEngine(
        records=records,
        penalty_weight=penalty_weight,
        min_relevance_score=min_relevance_score,
        synonyms=syn_map,
    )

    reports: list[dict[str, Any]] = []
    for jf in json_files:
        raw = json.loads(jf.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            for idx, entry in enumerate(raw, start=1):
                if isinstance(entry, dict):
                    reports.append(
                        _run_queries_for_payload(
                            payload=entry,
                            engine=engine,
                            deps_map=deps_map,
                            fallback_queries=fallback_queries or [],
                            source_label=f"{jf.name}#{idx}",
                            top_k=int(top_k),
                        )
                    )
        elif isinstance(raw, dict):
            reports.append(
                _run_queries_for_payload(
                    payload=raw,
                    engine=engine,
                    deps_map=deps_map,
                    fallback_queries=fallback_queries or [],
                    source_label=jf.name,
                    top_k=int(top_k),
                )
            )

    return reports
