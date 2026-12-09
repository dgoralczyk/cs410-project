# ###########################################################################
#
# Filename: project_paths.py
#
# Purpose:  Centralizes project root path discovery, defines file/directory
#           path constants, provides for user ID sanitization, and provides
#           other helper routines for ensuring existence of required data
#           directories, ontology files, and corpus artifacts.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################
import getpass
import json
import re
import subprocess
import sys
from pathlib import Path


def _resolve_project_root() -> Path:
    here = Path(__file__).resolve()
    # Determine if running from code directory or parent directory.
    if here.parent.name == "code" and (here.parent.parent / "data").exists():
        return here.parent.parent
    if (here.parent / "data").exists():
        return here.parent
    cwd = Path.cwd().resolve()
    if cwd.name == "code" and (cwd.parent / "data").exists():
        return cwd.parent
    if (cwd / "data").exists():
        return cwd
    return here.parent.parent if here.parent.name == "code" else here.parent


PROJECT_ROOT = _resolve_project_root()
CODE_ROOT = PROJECT_ROOT / "code"
DATA_ROOT = PROJECT_ROOT / "data"

ONTOLOGIES_DIR = DATA_ROOT / "ontologies"
TOOL_ONTOLOGY_PATH = ONTOLOGIES_DIR / "tool_ontology.json"
TOOL_SYNONYMS_PATH = ONTOLOGIES_DIR / "tool_synonyms.json"

DIY_DATASET_DIR = DATA_ROOT / "diy_dataset"
INPUT_CSV_DIR = DIY_DATASET_DIR / "input_csv"
CORPUS_DIR = DIY_DATASET_DIR / "corpus"
DIY_DATASET_CSV_PATH = INPUT_CSV_DIR / "DIY_dataset.csv"
DIY_CORPUS_JSON_PATH = CORPUS_DIR / "DIY_corpus.json"

USER_TOOLS_DIR = DATA_ROOT / "user_tools"
DEFAULT_SUITE_DIR = DATA_ROOT / "sim_20_users"


def ensure_project_dirs() -> None:
    for directory in (
        CODE_ROOT,
        DATA_ROOT,
        ONTOLOGIES_DIR,
        DIY_DATASET_DIR,
        INPUT_CSV_DIR,
        CORPUS_DIR,
        USER_TOOLS_DIR,
        DEFAULT_SUITE_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def sanitize_user_id(user_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", user_id.strip())
    return cleaned.strip("._-") or "default_user"


def get_default_user_id() -> str:
    try:
        raw_user = getpass.getuser()
    except Exception:
        raw_user = ""
    return sanitize_user_id(raw_user)


def get_user_selection_dir(
    user_id: str | None = None,
    base_dir: str | Path = USER_TOOLS_DIR,
    ensure_exists: bool = True,
) -> Path:
    safe_name = sanitize_user_id(user_id) if user_id is not None else get_default_user_id()
    user_dir = Path(base_dir) / f"{safe_name}_tool_selections"
    if ensure_exists:
        user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


def get_user_selection_path(
    user_id: str | None = None,
    selections_dir: str | Path | None = None,
    ensure_exists: bool = True,
) -> Path:
    safe_name = sanitize_user_id(user_id) if user_id is not None else get_default_user_id()
    target_dir = (
        Path(selections_dir)
        if selections_dir is not None
        else get_user_selection_dir(safe_name, ensure_exists=ensure_exists)
    )
    if ensure_exists:
        target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / f"{safe_name}_tools.json"


def ensure_ontology_file(ontology_path: str | Path = TOOL_ONTOLOGY_PATH) -> Path:
    path = Path(ontology_path)
    if not path.exists():
        raise FileNotFoundError(f"Ontology file not found at '{path}'.")
    return path


def ensure_synonyms_file(synonyms_path: str | Path = TOOL_SYNONYMS_PATH) -> Path:
    path = Path(synonyms_path)
    if not path.exists():
        raise FileNotFoundError(f"Synonyms file not found at '{path}'.")
    return path


def ensure_selection_file(
    selection_path: str | Path,
    user_id: str | None = None,
    selected_tools: list[str] | None = None,
    effective_tools: list[str] | None = None,
    queries: list[str] | None = None,
) -> Path:
    resolved_user = sanitize_user_id(user_id) if user_id is not None else get_default_user_id()
    path = Path(selection_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tools_list = selected_tools or []
        eff_list = effective_tools if effective_tools is not None else tools_list
        payload = {
            "user_id": resolved_user,
            "case_name": path.stem,
            "selected_tools": tools_list,
            "effective_tools": eff_list,
            "queries": queries or [],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    return path


def ensure_corpus_file(
    corpus_path: str | Path = DIY_CORPUS_JSON_PATH,
    csv_path: str | Path = DIY_DATASET_CSV_PATH,
    ontology_path: str | Path = TOOL_ONTOLOGY_PATH,
    synonyms_path: str | Path = TOOL_SYNONYMS_PATH,
) -> Path:
    target_corpus = Path(corpus_path)
    if target_corpus.exists():
        return target_corpus

    source_csv = Path(csv_path)
    if not source_csv.exists():
        raise FileNotFoundError(
            f"Cannot generate corpus '{target_corpus}': input CSV not found at '{source_csv}'."
        )

    ensure_ontology_file(ontology_path)
    ensure_synonyms_file(synonyms_path)

    target_corpus.parent.mkdir(parents=True, exist_ok=True)
    formatter_code = CODE_ROOT / "format_dataset.py"
    if not formatter_code.exists():
        raise FileNotFoundError(
            f"Cannot generate corpus '{target_corpus}': formatter code not found at '{formatter_code}'."
        )

    # Run format_dataset.py with the required input/output/ontology/synonyms parameters.
    subprocess.run(
        [
            sys.executable,
            str(formatter_code),
            "--input-csv",
            str(source_csv),
            "--output-json",
            str(target_corpus),
            "--ontology",
            str(ontology_path),
            "--synonyms",
            str(synonyms_path),
        ],
        check=True,
    )
    return target_corpus
