# ###########################################################################
#
# Filename: generate_20_user_test_suite.py
#
# Purpose:  Deterministically generates 20 simulated user profile JSON files
#           pairing diverse garage tool inventories (with ontology-resolved
#           dependencies) and sampled DIY project queries for repeatable
#           system evaluation.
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
import random
from typing import Any

from format_dataset import load_tool_dependencies
from project_paths import TOOL_ONTOLOGY_PATH

DEFAULT_INVENTORIES: list[tuple[str, list[str]]] = [
    ("minimal_hand_tools", ["screwdriver", "level"]),
    ("cordless_drill_kit", ["drill"]),
    ("saw_and_clamp_shop", ["circular saw", "clamps"]),
    ("metal_and_grind_kit", ["angle grinder", "drill"]),
    ("pocket_hole_woodworker", ["pocket hole jig", "circular saw"]),
    ("tile_and_bath_kit", ["tiling trowel", "level", "drill"]),
    ("framing_and_stud_kit", ["circular saw", "stud finder", "level"]),
    ("pneumatic_finish_kit", ["pneumatic nailer", "clamps"]),
    ("broad_diy_garage", ["drill", "circular saw", "angle grinder", "level", "clamps", "screwdriver"]),
    ("empty_garage", []),
]

DEFAULT_QUERY_POOL: list[str] = [
    "build workbench",
    "install shelf bracket",
    "cut framing lumber",
    "tile backsplash wall",
    "hang drywall studs",
    "trim molding corners",
    "sand metal weld",
    "pocket hole cabinet",
    "level floor joists",
    "mount tv wall",
    "repair wooden chair",
    "install cabinet hinges",
    "build garage shelving",
    "cut plywood panels",
    "grout ceramic tile",
    "attach metal brackets",
    "frame basement wall",
    "finish baseboard trim",
    "drill anchor holes",
    "clamp glued boards",
    "plumbing pipe repair",
    "water heater maintenance",
    "build planter box",
    "level deck posts",
    "install utility hooks",
]

DEFAULT_20_USER_DIR = Path(__file__).resolve().parent.parent / "data" / "sim_20_users"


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


def resolve_dependencies(
    explicit_tools: list[str],
    dependencies: dict[str, list[str]],
) -> list[str]:
    resolved: list[str] = []
    seen: set[str] = set()
    stack = list(reversed(_dedupe_str_list(explicit_tools)))

    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        resolved.append(current)
        for dep in reversed(dependencies.get(current, [])):
            if dep not in seen:
                stack.append(dep)

    return resolved


def generate_20_user_test_suite(
    output_dir: str | Path = DEFAULT_20_USER_DIR,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    inventories: list[tuple[str, list[str]]] = DEFAULT_INVENTORIES,
    query_pool: list[str] = DEFAULT_QUERY_POOL,
    seed: int = 42,
    num_users: int = 20,
    queries_per_user: int = 10,
) -> list[Path]:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    dependencies = load_tool_dependencies(ontology_path)
    rng = random.Random(seed)
    written: list[Path] = []

    sample_k = min(queries_per_user, len(query_pool))
    for user_idx in range(1, num_users + 1):
        user_id = f"sim_user_{user_idx:02d}"
        case_name = f"sim_user_{user_idx:02d}_eval"
        inv_profile, explicit_tools = rng.choice(inventories)
        sampled_queries = rng.sample(query_pool, k=sample_k)

        effective_tools = resolve_dependencies(explicit_tools, dependencies)
        explicit_set = set(explicit_tools)
        added_tools = [t for t in effective_tools if t not in explicit_set]

        payload = {
            "user_id": user_id,
            "case_name": case_name,
            "inventory_profile": inv_profile,
            "explicitly_selected_tools": list(explicit_tools),
            "dependency_added_tools": added_tools,
            "effective_tools": effective_tools,
            "selected_tools": effective_tools,
            "queries": sampled_queries,
        }
        file_path = out_path / f"{user_id}.json"
        file_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        written.append(file_path)

    return written


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate deterministic 20-user JSON test suite for DIY search"
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_20_USER_DIR),
        help="Output folder for sim_user_01.json..sim_user_20.json",
    )
    parser.add_argument(
        "--ontology",
        default=str(TOOL_ONTOLOGY_PATH),
        help="Path to tool_ontology.json",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic random seed",
    )
    parser.add_argument(
        "--users",
        type=int,
        default=20,
        help="Number of simulated user files to generate",
    )
    parser.add_argument(
        "--queries-per-user",
        type=int,
        default=10,
        help="Number of queries sampled per user",
    )
    args = parser.parse_args()

    files = generate_20_user_test_suite(
        output_dir=args.out_dir,
        ontology_path=args.ontology,
        seed=args.seed,
        num_users=args.users,
        queries_per_user=args.queries_per_user,
    )
    print(f"Generated {len(files)} JSON test files in {Path(args.out_dir).resolve()} (seed={args.seed})")


if __name__ == "__main__":
    main()
