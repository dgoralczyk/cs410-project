# ###########################################################################
#
# Filename: format_dataset.py
#
# Purpose:  Ingests the raw DIY dataset CSV, normalizes and stems text tokens,
#           extracts canonical required tools using the tool ontology and
#           synonym mappings, generates descriptive fallback titles, and
#           exports the structured BM25 corpus JSON.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
from typing import Any

try:
    from nltk.stem import PorterStemmer

    _PORTER = PorterStemmer()
except Exception:
    _PORTER = None

from project_paths import (
    DIY_CORPUS_JSON_PATH,
    DIY_DATASET_CSV_PATH,
    TOOL_ONTOLOGY_PATH,
    TOOL_SYNONYMS_PATH,
)

DOMAIN_STOP_WORDS: set[str] = {
    "how",
    "to",
    "a",
    "an",
    "the",
    "and",
    "or",
    "for",
    "with",
    "in",
    "on",
    "of",
    "diy",
    "project",
    "guide",
    "step",
    "steps",
    "easy",
    "quick",
    "make",
    "build",
    "using",
    "use",
}

ENGLISH_STOP_WORDS: set[str] = {
    "i",
    "me",
    "my",
    "myself",
    "we",
    "our",
    "ours",
    "ourselves",
    "you",
    "your",
    "yours",
    "yourself",
    "yourselves",
    "he",
    "him",
    "his",
    "himself",
    "she",
    "her",
    "hers",
    "herself",
    "it",
    "its",
    "itself",
    "they",
    "them",
    "their",
    "theirs",
    "themselves",
    "what",
    "which",
    "who",
    "whom",
    "this",
    "that",
    "these",
    "those",
    "am",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "have",
    "has",
    "had",
    "having",
    "do",
    "does",
    "did",
    "doing",
    "would",
    "should",
    "could",
    "ought",
    "will",
    "shall",
    "can",
    "may",
    "might",
    "must",
    "not",
    "no",
    "nor",
    "so",
    "than",
    "too",
    "very",
    "just",
    "now",
    "also",
    "about",
    "after",
    "again",
    "against",
    "all",
    "any",
    "as",
    "at",
    "because",
    "before",
    "below",
    "between",
    "both",
    "but",
    "by",
    "down",
    "during",
    "each",
    "few",
    "from",
    "further",
    "here",
    "if",
    "into",
    "more",
    "most",
    "off",
    "once",
    "only",
    "other",
    "out",
    "over",
    "own",
    "same",
    "some",
    "such",
    "then",
    "there",
    "through",
    "under",
    "until",
    "up",
    "when",
    "where",
    "while",
    "why",
    "get",
    "got",
    "go",
    "going",
    "gone",
    "know",
    "like",
    "look",
    "okay",
    "ok",
    "one",
    "two",
    "three",
    "really",
    "right",
    "see",
    "something",
    "thing",
    "things",
    "think",
    "time",
    "want",
    "way",
    "well",
    "yeah",
    "yes",
    "music",
    "applause",
    "laughter",
    # Contraction fragments after punctuation removal
    "s",
    "t",
    "m",
    "d",
    "ll",
    "ve",
    "re",
    "don",
    "didn",
    "doesn",
    "isn",
    "aren",
    "wasn",
    "weren",
    "won",
    "wouldn",
    "couldn",
    "shouldn",
    "haven",
    "hasn",
    "hadn",
    "gonna",
    "gotta",
    "cuz",
}

ALL_STOP_WORDS: set[str] = DOMAIN_STOP_WORDS | ENGLISH_STOP_WORDS


def stem_token(token: str) -> str:
    t = str(token).strip().lower()
    if not t or t.isdigit() or len(t) <= 2:
        return t
    if _PORTER is not None:
        return _PORTER.stem(t)

    # Lightweight general English suffix fallback
    if len(t) > 5 and t.endswith("ing"):
        base = t[:-3]
        if len(base) >= 3 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if len(t) > 4 and t.endswith("ed"):
        base = t[:-2]
        if len(base) >= 3 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith("es") and not t.endswith(("aes", "ees", "oes")):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
        return t[:-1]
    return t


def tokenize_text(text: str, filter_stop_words: bool = False) -> list[str]:
    if not text:
        return []
    tokens = re.findall(r"[a-z0-9]+", str(text).lower())
    if not filter_stop_words:
        return tokens
    cleaned: list[str] = []
    for tok in tokens:
        if tok in ALL_STOP_WORDS:
            continue
        if len(tok) == 1 and not tok.isdigit():
            continue
        cleaned.append(tok)
    return cleaned


def _normalize_phrase_key(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def load_tool_dependencies(ontology_path: str | Path = TOOL_ONTOLOGY_PATH) -> dict[str, list[str]]:
    path = Path(ontology_path)
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}

    raw_deps = raw.get("dependencies") if isinstance(raw.get("dependencies"), dict) else raw
    deps_map: dict[str, list[str]] = {}
    for parent, children in raw_deps.items():
        p_clean = str(parent).strip().lower()
        if not p_clean:
            continue
        if isinstance(children, list):
            seen: set[str] = set()
            clean_children: list[str] = []
            for child in children:
                c_clean = str(child).strip().lower()
                if c_clean and c_clean not in seen:
                    seen.add(c_clean)
                    clean_children.append(c_clean)
            deps_map[p_clean] = clean_children
    return deps_map


def load_tool_synonyms(synonyms_path: str | Path = TOOL_SYNONYMS_PATH) -> dict[str, str]:
    syn_map: dict[str, str] = {}
    path = Path(synonyms_path)
    if not path.exists():
        return syn_map
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return syn_map

    for key, val in raw.items():
        k_clean = str(key).strip().lower()
        if not k_clean:
            continue
        if isinstance(val, list):
            syn_map[k_clean] = k_clean
            syn_map[_normalize_phrase_key(k_clean)] = k_clean
            for alias in val:
                a_clean = str(alias).strip().lower()
                if a_clean:
                    syn_map[a_clean] = k_clean
                    syn_map[_normalize_phrase_key(a_clean)] = k_clean
        elif isinstance(val, str) and val.strip():
            canonical = val.strip().lower()
            syn_map[k_clean] = canonical
            syn_map[_normalize_phrase_key(k_clean)] = canonical
    return syn_map


def canonicalize_tool_name(name: str, syn_map: dict[str, str]) -> str:
    raw = str(name).strip().lower()
    if not raw:
        return ""
    if raw in syn_map:
        return syn_map[raw]
    norm = _normalize_phrase_key(raw)
    if norm in syn_map:
        return syn_map[norm]
    return raw


def _known_tool_vocab(
    deps_map: dict[str, list[str]],
    syn_map: dict[str, str],
) -> dict[str, str]:
    vocab: dict[str, str] = {}
    for parent, children in deps_map.items():
        p_norm = _normalize_phrase_key(parent)
        if p_norm:
            vocab[p_norm] = canonicalize_tool_name(parent, syn_map)
        for child in children:
            c_norm = _normalize_phrase_key(child)
            if c_norm:
                vocab[c_norm] = canonicalize_tool_name(child, syn_map)
    for alias, canonical in syn_map.items():
        a_norm = _normalize_phrase_key(alias)
        if a_norm and canonical:
            vocab[a_norm] = canonical
    return vocab


def _extract_required_tools(
    raw_tools: Any,
    content: str,
    deps_map: dict[str, list[str]],
    syn_map: dict[str, str],
) -> list[str]:
    explicit_items: list[str] = []
    if isinstance(raw_tools, list):
        explicit_items = [str(x).strip() for x in raw_tools if str(x).strip()]
    elif isinstance(raw_tools, str) and raw_tools.strip():
        text = raw_tools.strip()
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    explicit_items = [str(x).strip() for x in parsed if str(x).strip()]
            except json.JSONDecodeError:
                explicit_items = [part.strip() for part in text.split(",") if part.strip()]
        else:
            explicit_items = [part.strip() for part in text.split(",") if part.strip()]

    seen: set[str] = set()
    normalized: list[str] = []

    if explicit_items:
        for tool in explicit_items:
            canonical = canonicalize_tool_name(tool, syn_map)
            if canonical and canonical not in seen:
                seen.add(canonical)
                normalized.append(canonical)
        return normalized

    vocab = _known_tool_vocab(deps_map, syn_map)
    normalized_content = " ".join(tokenize_text(re.sub(r"\[[^\]]*\]", " ", str(content or ""))))
    for phrase in sorted(vocab.keys(), key=len, reverse=True):
        if len(phrase) < 3:
            continue
        pattern = r"\b" + r"\s+".join(re.escape(w) for w in phrase.split()) + r"(?:s|es)?\b"
        if re.search(pattern, normalized_content):
            canonical = vocab[phrase]
            if canonical not in seen:
                seen.add(canonical)
                normalized.append(canonical)

    return normalized


def generate_descriptive_title(
    content: str,
    required_tools: list[str],
    fallback_label: str,
    used_titles: set[str] | None = None,
) -> str:
    cleaned = re.sub(r"\[[^\]]*\]", " ", str(content or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return fallback_label

    tokens = [
        tok
        for tok in tokenize_text(cleaned, filter_stop_words=True)
        if not tok.isdigit() and len(tok) >= 3
    ]
    counts = Counter(tokens)

    parts: list[str] = []
    covered_stems: set[str] = set()

    for tok, _ in counts.most_common(8):
        st = stem_token(tok)
        if st in covered_stems:
            continue
        parts.append(tok.capitalize())
        covered_stems.add(st)
        if len(parts) >= 2:
            break

    for tool in required_tools[:2]:
        t_label = " ".join(w.capitalize() for w in tool.split())
        tool_stems = {stem_token(w) for w in tokenize_text(t_label)}
        if not tool_stems.issubset(covered_stems):
            parts.append(t_label)
            covered_stems.update(tool_stems)
        if len(parts) >= 3:
            break

    if len(parts) < 3:
        for tok, _ in counts.most_common(12):
            st = stem_token(tok)
            if st in covered_stems:
                continue
            parts.append(tok.capitalize())
            covered_stems.add(st)
            if len(parts) >= 3:
                break

    title = " - ".join(parts[:3]) if parts else fallback_label

    if used_titles is not None and title.lower() in used_titles:
        for tok, _ in counts.most_common(16):
            st = stem_token(tok)
            if st in covered_stems:
                continue
            candidate = f"{title} ({tok.capitalize()})"
            if candidate.lower() not in used_titles:
                title = candidate
                covered_stems.add(st)
                break

    if used_titles is not None:
        used_titles.add(title.lower())

    return title


def _tokens_to_stemmed_terms(tokens: list[str], syn_map: dict[str, str]) -> list[str]:
    out: list[str] = []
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
                out.append(st)
    return out


def build_corpus_records(
    csv_path: str | Path = DIY_DATASET_CSV_PATH,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
    drop_empty_content: bool = True,
) -> list[dict[str, Any]]:
    deps_map = load_tool_dependencies(ontology_path)
    syn_map = load_tool_synonyms(synonyms_path)

    source = Path(csv_path)
    if not source.exists():
        raise FileNotFoundError(f"Input CSV not found: {source}")

    records: list[dict[str, Any]] = []
    used_titles: set[str] = set()

    with source.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            if not isinstance(row, dict):
                continue

            raw_id = str(row.get("doc_id") or row.get("id") or "").strip()
            doc_id = raw_id or f"proj_{idx:03d}"

            raw_row_num = row.get("source_row") or row.get("row") or idx
            try:
                source_row = int(str(raw_row_num).strip())
            except ValueError:
                source_row = idx

            content = str(
                row.get("content")
                or row.get("transcript")
                or row.get("description")
                or row.get("text")
                or ""
            ).strip()

            if drop_empty_content and not content:
                continue

            raw_tools_field = (
                row.get("required_tools")
                or row.get("tools")
                or row.get("tool_list")
                or []
            )
            req_tools = _extract_required_tools(raw_tools_field, content, deps_map, syn_map)

            existing_title = str(row.get("title") or "").strip()
            fallback_label = existing_title or f"Project {source_row}"
            if not existing_title or re.fullmatch(r"project\s+\d+", existing_title.lower()):
                title = generate_descriptive_title(
                    content,
                    req_tools,
                    fallback_label,
                    used_titles=used_titles,
                )
            else:
                title = existing_title
                used_titles.add(title.lower())

            category = str(row.get("category") or "").strip()
            title_terms = _tokens_to_stemmed_terms(tokenize_text(title, filter_stop_words=True), syn_map)
            body_terms = _tokens_to_stemmed_terms(tokenize_text(content, filter_stop_words=True), syn_map)
            tool_terms = _tokens_to_stemmed_terms(tokenize_text(" ".join(req_tools), filter_stop_words=True), syn_map)

            doc_tokens = title_terms + body_terms + tool_terms

            records.append(
                {
                    "doc_id": doc_id,
                    "source_row": source_row,
                    "title": title,
                    "category": category,
                    "content": content,
                    "required_tools": req_tools,
                    "doc_tokens": doc_tokens,
                }
            )

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Format DIY dataset CSV into BM25 corpus JSON")
    parser.add_argument(
        "--input-csv",
        default=str(DIY_DATASET_CSV_PATH),
        help="Path to input DIY CSV file",
    )
    parser.add_argument(
        "--output-json",
        default=str(DIY_CORPUS_JSON_PATH),
        help="Path to output DIY_corpus.json",
    )
    parser.add_argument(
        "--ontology",
        default=str(TOOL_ONTOLOGY_PATH),
        help="Path to tool_ontology.json",
    )
    parser.add_argument(
        "--synonyms",
        default=str(TOOL_SYNONYMS_PATH),
        help="Path to tool_synonyms.json",
    )
    parser.add_argument(
        "--keep-empty",
        action="store_true",
        help="Keep records that have empty content",
    )
    args = parser.parse_args()

    records = build_corpus_records(
        csv_path=args.input_csv,
        ontology_path=args.ontology,
        synonyms_path=args.synonyms,
        drop_empty_content=not args.keep_empty,
    )
    out_path = Path(args.output_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} corpus records to {out_path}")


if __name__ == "__main__":
    main()
