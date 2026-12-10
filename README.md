# Inventory-Aware DIY Project Search & Ranking System

An inventory-aware information retrieval and project ranking system for DIY tutorials. Built on BM25 lexical retrieval, relevance guardrails, and a domain tool ontology, the application penalizes projects that require tools missing from a user's personal inventory while preserving relevance, enforcing deterministic tie-breaking, and providing transparent score breakdowns and source traceability.

## Table of Contents

 1. [Project Demonstration Video](#project-demonstration-video)
 2. [Directory Hierarchy](#directory-hierarchy)
 3. [Environment Setup (WSL & Conda)](#environment-setup-wsl--conda)
 4. [Dataset & Corpus Generation](#dataset--corpus-generation)
 5. [Design & Code Considerations](#design--code-considerations)
 6. [Key Improvements Over Original Design](#key-improvements-over-original-design)
 7. [Desktop User Interface](#desktop-user-interface)
 8. [Results & Evaluation Report](#results--evaluation-report)
 9. [Reproducing Experiments & Workflows](#reproducing-experiments--workflows)
10. [Appendix A: Complete Project File Reference](#appendix-a-complete-project-file-reference)
11. [Appendix B: Code Function Reference](#appendix-b-code-function-reference)

## Project Demonstration Video

* **UIUC MediaSpace Recording:** [Watch the Project Demonstration Video](https://mediaspace.illinois.edu/media/t/1_ejnw961i)
  * Direct URL: `https://mediaspace.illinois.edu/media/t/1_ejnw961i`

## Directory Hierarchy

```text
.
├── README.md                                                          # Complete project documentation, setup, UI guide, and evaluation report
├── code/
│   ├── app.py                                                         # Core BM25 + relevance guardrail + inventory-aware ranking & CLI evaluator
│   ├── backend_runner.py                                              # Backend execution/persistence bridge between search engine and UI
│   ├── format_dataset.py                                              # CSV ingestion, tokenization/stemming, tool extraction, and corpus builder
│   ├── generate_20_user_test_suite.py                                 # Deterministic generator for the 20-user JSON evaluation suite
│   ├── project_paths.py                                               # Centralized project root discovery and canonical file/directory paths
│   └── pyqt_tool_search_ui.py                                         # PyQt5 desktop application for interactive search, instructions view, and batch evaluation
├── data/
│   ├── diy_dataset/
│   │   ├── corpus/
│   │   │   └── DIY_corpus.json                                        # Generated structured BM25 corpus with extracted required_tools & source_row
│   │   └── input_csv/
│   │       └── DIY_dataset.csv                                        # Source raw DIY project dataset CSV
│   ├── ontologies/
│   │   ├── tool_ontology.json                                         # Canonical domain tools and prerequisite/dependency relationships
│   │   └── tool_synonyms.json                                         # Surface aliases/synonyms mapped to canonical tool names
│   ├── sim_20_users/
│   │   ├── sim_user_01.json                                           # Simulated user profile #01 (inventory + 10 sampled queries)
│   │   ├── sim_user_02.json                                           # Simulated user profile #02 (inventory + 10 sampled queries)
│   │   ├── ...                                                        # Simulated user profiles #03 through #19
│   │   └── sim_user_20.json                                           # Simulated user profile #20 (inventory + 10 sampled queries)
│   └── user_tools/
│       └── dgoralczyk_tool_selections/
│           └── dgoralczyk_tools.json                                  # Persistent personal tool inventory and queries for user dgoralczyk
├── images/
│   ├── DIY Inventory-Aware Tool Search App - Initial Startup.png      # Screenshot: Initial startup state of the PyQt5 application
│   ├── Run Selected Tools - Readable Summary Tab.png                  # Screenshot: Run Selected Tools showing Readable Summary tab
│   ├── Run Selected Tools - Project Instructions Tab.png              # Screenshot: Run Selected Tools showing Project Instructions tab
│   ├── Run Selected Tools - Raw JSON Tab.png                          # Screenshot: Run Selected Tools showing Raw JSON tab
│   ├── Run JSON File - File Selection Window.png                      # Screenshot: Select User/Test JSON File dialog for Run JSON File
│   ├── Run JSON File - Readable Summary Tab.png                       # Screenshot: Run JSON File auto-populating UI & Readable Summary tab
│   ├── Run JSON File - Project Instructions Tab.png                   # Screenshot: Run JSON File showing Project Instructions tab
│   ├── Run JSON File - Raw JSON Tab.png                               # Screenshot: Run JSON File showing Raw JSON tab
│   ├── Run Test-Suite - Folder Selection Window.png                   # Screenshot: Select Test-Suite Folder dialog targeting sim_20_users
│   ├── Run Test-Suite - Readable Summary Tab.png                      # Screenshot: 20-user batch evaluation in Readable Summary tab
│   ├── Run Test-Suite - Project Instructions Tab.png                  # Screenshot: 20-user batch evaluation in Project Instructions tab
│   ├── Run Test-Suite - Raw JSON Tab.png                              # Screenshot: 20-user batch evaluation in Raw JSON tab
│   └── Save Output File Naming.png                                    # Screenshot: Save Output file dialog saving to results_analysis/
├── results_analysis/
│   ├── eval_baseline_no_penalty.json                                  # Evaluation metrics with penalty_weight = 0.0 (unpenalized BM25)
│   ├── eval_default.json                                              # Evaluation metrics with penalty_weight = 3.0 (raw scores)
│   ├── eval_floor_zero.json                                           # Evaluation metrics with penalty_weight = 3.0 and --floor-zero
│   ├── invariant_verification.json                                    # Automated verification of ranking invariants and determinism
│   └── test_suite_output.txt                                          # Saved human-readable summary output from UI/test-suite runs
└── scripts/
    ├── build_corpus.sh                                                # Builds DIY_corpus.json from DIY_dataset.csv and ontology files
    ├── generate_analysis.sh                                           # Master pipeline script running build, evaluation, and verification
    ├── run_eval.sh                                                    # Runs baseline, default, and floored evaluations into results_analysis/
    └── verify_invariants.sh                                           # Verifies sort order, penalty math, determinism, and archived results
```

## Environment Setup (WSL & Conda)

### Why `PyQt5` and WSLg Are Needed

* **`PyQt5` (Python GUI Framework):** Needed if you plan to launch the graphical desktop application (`python code/pyqt_tool_search_ui.py`), which renders its window, tool checkboxes, tabs, and dialogs using Qt widgets. If you only run headless command-line scripts (`scripts/*.sh`, `code/app.py`, `code/backend_runner.py`), a graphical window is not opened.
* **WSLg (Windows Subsystem for Linux GUI):** WSLg is Microsoft's built-in Linux GUI bridge (`Wayland` + `X11`/`XWayland`) that allows Linux graphical applications like `PyQt5` to open and display natively on your Windows desktop without installing a separate third-party X server. **Step 1** installs WSLg automatically as part of modern WSL, and **Step 2** installs the Linux X11/XCB and OpenGL client libraries that Qt/`PyQt5` needs to connect to WSLg.

#### How to Check If You Have WSLg

Inside your Ubuntu terminal, run:

```bash
echo "DISPLAY=$DISPLAY WAYLAND_DISPLAY=$WAYLAND_DISPLAY"
ls -la /mnt/wslg 2>/dev/null || echo "No /mnt/wslg mount"
```

* **WSLg is active** if `DISPLAY` is non-empty (typically `:0`), `WAYLAND_DISPLAY` is set (such as `wayland-0`), and `/mnt/wslg` exists.
* **WSLg is not active** if both variables are empty and `/mnt/wslg` is missing (for example, on older Windows 10 builds or outdated WSL installs). Running `wsl --update` in PowerShell (or performing the optional fresh install in **Step 1** below) enables WSLg on supported Windows 10/11 systems.

### 1. (Optional) Unregister `Ubuntu`, Uninstall `WSL`, and Reinstall Fresh (PowerShell)

> **Note:** If you already have a working, reliable WSL `Ubuntu` installation with WSLg support, you may skip this step and proceed directly to **Step 2**. Only run the commands below if you are setting up WSL for the first time or need to reset a corrupted/hanging WSL installation. Installing modern WSL (`wsl --install -d Ubuntu`) automatically bundles **WSLg** on supported Windows 10/11 systems.

```powershell
wsl --list --all
wsl --unregister Ubuntu
```

In an **Administrator PowerShell** window:

```powershell
wsl --uninstall
wsl --install -d Ubuntu
```

If `wsl --uninstall` hangs on a stuck `wsl` or `msiexec` process, terminate stuck processes and reboot Windows before reinstalling:

```powershell
taskkill /F /IM wsl.exe /T 2>$null
taskkill /F /IM wslservice.exe /T 2>$null
Get-Process msiexec -ErrorAction SilentlyContinue | Stop-Process -Force
```

When `Ubuntu` launches, create your Linux username and password.

### 2. Install System and Qt/WSLg XCB Libraries (Ubuntu Terminal)

Install `wget`, `git`, and the Linux X11/XCB, keyboard, font, and OpenGL/EGL libraries required for Qt/`PyQt5` to render through WSLg:

```bash
cd ~
sudo apt update && sudo apt install -y \
  wget \
  git \
  libxcb-icccm4 \
  libxcb-image0 \
  libxcb-keysyms1 \
  libxcb-render-util0 \
  libxcb-shape0 \
  libxcb-randr0 \
  libxcb-xfixes0 \
  libxcb-xinerama0 \
  libxcb-cursor0 \
  libxkbcommon0 \
  libxkbcommon-x11-0 \
  libdbus-1-3 \
  libfontconfig1 \
  libegl1 \
  libgl1
```

### 3. Install Miniconda in Batch Mode (Ubuntu Terminal)

```bash
cd ~
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
bash Miniconda3-latest-Linux-x86_64.sh -b -p "$HOME/miniconda3"
~/miniconda3/bin/conda init bash
source ~/.bashrc
rm Miniconda3-latest-Linux-x86_64.sh
```

### 4. Accept Anaconda Terms of Service (ToS), Create `diy-search`, and Activate It (Ubuntu Terminal)

Recent versions of Miniconda require explicitly accepting Anaconda's **Terms of Service (ToS)** for the `pkgs/main` and `pkgs/r` channels before `conda` will download or create environments non-interactively:

```bash
conda tos accept --override-channels --channel https://repo.anaconda.com/pkgs/main
conda tos accept --override-channels --channel https://repo.anaconda.com/pkgs/r
conda create --name diy-search "python=3.14.*" -c conda-forge -y
conda activate diy-search
```

### 5. Upgrade `pip` and Install Dependencies (Ubuntu Terminal)

```bash
python -m pip install --upgrade pip
python -m pip install rank-bm25 PyQt5
```

### 6. Clone `cs410-project` (Ubuntu Terminal)

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/dgoralczyk/cs410-project.git
cd cs410-project
```

### 7. Run the Application (Ubuntu Terminal)

```bash
python code/pyqt_tool_search_ui.py
```

## Dataset & Corpus Generation

### Source Input: `data/diy_dataset/input_csv/DIY_dataset.csv`

The raw dataset (`DIY_dataset.csv`, ~2.52 MB) contains DIY project records (project titles, descriptions/transcripts, and category metadata) that serve as the source material for indexing, tool extraction, and full-text instruction viewing.

### Ontology & Synonyms: `data/ontologies/`

* **`tool_ontology.json`**: Defines canonical tool names and directed prerequisite/dependency relationships (`dependencies`), allowing explicit ownership of a specialized tool (e.g., a circular saw or pocket hole jig) to implicitly include foundational prerequisite tools.
* **`tool_synonyms.json`**: Maps surface variations, abbreviations, brand/common phrasing, and colloquial tool mentions in project text and user inventories to canonical tool identifiers. Expanding `tool_synonyms.json` improves recall of required tools across project chunks.

### Generated Corpus: `data/diy_dataset/corpus/DIY_corpus.json`

Running `code/format_dataset.py` (via `scripts/build_corpus.sh`) transforms `DIY_dataset.csv` into `DIY_corpus.json` (~4.87 MB):

* Normalizes, filters stop words, and stems text tokens (`doc_tokens`) for BM25 indexing.
* Extracts and attaches canonical `required_tools` metadata to corpus items using `tool_ontology.json` and `tool_synonyms.json`.
* Preserves `source_row` (1-based CSV row index) and full `content` text so search results can trace directly back to the original instructions in `DIY_dataset.csv`.
* Generates descriptive fallback titles when raw rows lack informative titles.
* Produces a deterministic, JSON-serializable corpus consumed by `app.py`, `backend_runner.py`, and evaluation scripts.

## Design & Code Considerations

### Module Responsibilities (`code/`)

* **`project_paths.py`**: Centralizes project root discovery (`PROJECT_ROOT`), canonical path constants for data, corpus, ontologies, user tool directories, and test suites, plus helper functions (`sanitize_user_id`, `ensure_corpus_file`, `get_user_selection_path`) so scripts and UI components do not hardcode brittle relative paths.
* **`format_dataset.py`**: Handles CSV ingestion (`DIY_dataset.csv`), stop-word filtering and stemming (`stem_token`, `tokenize_text`), ontology/synonym loading (`load_tool_dependencies`, `load_tool_synonyms`), tool extraction (`_extract_required_tools`), descriptive title generation (`generate_descriptive_title`), and writing `DIY_corpus.json`.
* **`app.py`**: Implements the core retrieval and scoring engine (`InventoryAwareSearchEngine`, `score_candidate`, `resolve_implicit_dependencies`)—combining BM25 lexical scoring (`BM25Okapi`) with a relevance guardrail (`min_relevance_score` and meaningful-token overlap), a linear missing-tool inventory penalty (`penalty_weight`), optional zero-flooring (`--floor-zero`), `source_row` metadata propagation, deterministic tie-breaking, and CLI suite evaluation (`evaluate_suite_directory`).
* **`backend_runner.py`**: Provides the programmatic execution and persistence bridge between the search engine and UI (`load_available_tools`, `save_user_tool_selection`, `process_selected_tools`, `process_input_path`), persisting user tool selections (`<user_id>_tools.json`) and executing single-user or multi-file JSON test suites.
* **`generate_20_user_test_suite.py`**: Deterministically generates the 20 simulated user profiles (`data/sim_20_users/sim_user_01.json` through `sim_user_20.json`) using a fixed seed (`--seed 42`), pairing 10 realistic garage tool profiles (`DEFAULT_INVENTORIES`) with 10 sampled DIY queries each from `DEFAULT_QUERY_POOL`.
* **`pyqt_tool_search_ui.py`**: Implements the PyQt5 desktop GUI (`ToolSearchWindow`, `BackendWorker`) for non-blocking background `QThread` search execution, interactive tool selection with ontology dependency expansion, JSON profile loading into UI widgets, batch folder test runs, and three-tab output inspection (`Readable Summary`, `Project Instructions`, and `Raw JSON`) with scroll-to-top tab switching and export controls.

### Core Scoring & Invariant Considerations

1. **BM25 Lexical Scoring with Relevance Guardrails:** Candidate retrieval computes BM25 lexical relevance and applies a relevance guardrail (`min_relevance_score` plus meaningful-token overlap checks, requiring $\ge 2$ overlapping meaningful query stems when a query has $\ge 2$ meaningful stems) before ranking so weakly matched or off-topic items are filtered out rather than promoted solely due to having zero required tools.

2. **Separating Relevance from Tool Availability:** Rather than hard-filtering out projects when a user lacks a tool (which risks empty results or hiding useful projects), the system applies a linear missing-tool penalty (`penalty_weight`) proportional to the number of missing required tools:

$$S_{\text{raw}} = S_{\text{BM25}} - \left(\lvert M \rvert \times w_{\text{penalty}}\right)$$

3. **Optional Score Flooring (`--floor-zero`):** Raw penalized scores (`raw_final_score`) can become negative when BM25 match strength (`base_bm25`) is low relative to missing-tool penalties. Supporting `--floor-zero` (`final_score = max(0.0, raw_final_score)`) lets callers inspect raw negative margins (`eval_default.json`) versus non-negative floored scores (`eval_floor_zero.json`) without altering ranking order.

4. **Determinism & Invariant Verification:** Ranking order (`(-final_score, len(missing_tools), -base_bm25, doc_id)`), score calculation, and tie-breaking are deterministic across repeated runs and verified against mathematical invariants across all simulated queries via `scripts/verify_invariants.sh`.

## Key Improvements Over Original Design

1. **Enriched Tool Synonym Coverage (`tool_synonyms.json`):** Expanding synonym mappings increased accurate extraction of `required_tools` on tool-dense transcript chunks (for example, capturing tools such as `speed square`, `pipe cutter`, and `sandpaper` on relevant chunks), making inventory penalties more realistic and informative.
2. **Relevance Guardrails & Calibrated Linear Penalties:** Adding `min_relevance_score` and meaningful-token overlap guardrails alongside tunable missing-tool penalties (`penalty_weight`) prevented zero-tool irrelevant chunks from outranking relevant projects while prioritizing feasible builds.
3. **Automated Multi-User Simulation & Invariant Checking:** Added `generate_20_user_test_suite.py` and `verify_invariants.sh` to test across 20 diverse user profiles and 200 queries, verifying zero invariant violations and strict determinism.
4. **Structured Ablation & Floor Comparisons:** Separated baseline unpenalized runs (`penalty_weight = 0.0`), penalized runs (`penalty_weight = 3.0`), and zero-floored runs into dedicated evaluation artifacts in `results_analysis/`.
5. **Accessible Desktop UI with Full Instruction Viewer (`pyqt_tool_search_ui.py`):** Added a PyQt5 interface so users can manage owned tools with automatic ontology dependency expansion, load JSON profiles directly into the UI checkboxes and query box, read full `DIY_dataset.csv` step-by-step instructions in the **Project Instructions** tab, and export outputs to `results_analysis/`.

## Desktop User Interface

`code/pyqt_tool_search_ui.py` makes the system accessible to non-CLI users and streamlines interactive exploration, project instructions accessibility, and batch testing. Launch the UI from the project `code` directory (with the Conda environment active):

```bash
python pyqt_tool_search_ui.py
```

* [**DIY Inventory-Aware Tool Search App — Initial Startup (`images/DIY Inventory-Aware Tool Search App - Initial Startup.png`)**](images/DIY%20Inventory-Aware%20Tool%20Search%20App%20-%20Initial%20Startup.png)**:** Shows the initial startup state of the PyQt5 application with default paths (`DIY_corpus.json`, `tool_ontology.json`, `data/user_tools`), OS user detection (`dgoralczyk`), default ranking parameters (`Penalty Weight = 3.00`, `Min Relevance = 2.00`, `Top-K = 5`), 39 tools loaded from `tool_ontology.json`, and an empty three-tab output panel ready for a run.

![DIY Inventory-Aware Tool Search App - Initial Startup](images/DIY%20Inventory-Aware%20Tool%20Search%20App%20-%20Initial%20Startup.png)

### 1. Configuration, Scoring Parameters & Garage Tool Inventory

* **Configuration & Query Input:** Sets `User ID` (defaulting to the current OS user, e.g., `dgoralczyk`), `User Tools Root Dir` (`data/user_tools`), `Corpus JSON` (`DIY_corpus.json`), `Ontology JSON` (`tool_ontology.json`), and comma-separated `Queries`. File browser buttons (`Browse...`) and `Reload Tool Ontology` let you swap corpus or ontology JSON files on the fly.
* **Ranking & Scoring Parameters:** Exposes live spin boxes for `Penalty Weight` (default `3.0`), `Min Relevance` (default `2.0`), and `Top-K` (default `5`).
* **Available Garage Tools & Dependency Expansion:** Displays checkboxes for every tool in `tool_ontology.json` along with `Select All` and `Clear All` buttons. When you check a specialized tool, any implied prerequisite tools defined in `tool_ontology.json` are automatically checked and labeled with ` (dependency)` so you can visually distinguish explicitly owned tools from ontology-implied dependencies.

### 2. Search & Evaluation Output Section

The right-hand **Search & Evaluation Output** panel records every run in chronological order with timestamps and provides three specialized tabs plus dedicated output management controls:

* **Output Tabs (with Automatic Scroll-to-Top Navigation):**
  Whenever you switch between tabs in the output panel (`currentChanged`), the UI automatically resets the vertical and horizontal scrollbars of the newly selected tab to the very top so you immediately view results starting from the beginning of the output.
  1. **`Readable Summary` Tab:** Presents a concise, scannable report designed for quick ranking comparison. Each run banner lists the timestamp, user(s), source file, `Explicitly Selected Tools`, `Dependency-Added Tools`, `Effective Tools`, and per-query ranked results showing `#rank`, `[doc_id]`, descriptive `title`, `final` score, `bm25` base score, applied `penalty`, and exact `missing` tools.
  2. **`Project Instructions` Tab:** Displays the full step-by-step tutorial text (`content` from `DIY_dataset.csv`) for every matched project so you can read the actual DIY instructions directly inside the application. Each match block includes its rank, `[doc_id]`, originating `DIY_dataset.csv row <source_row>`, descriptive `title`, final `Score`, `Required` tools, `Missing` tools, and word-wrapped instruction text.
  3. **`Raw JSON` Tab:** Displays the complete, indented JSON data structures returned by `backend_runner.py` (`user_id`, `case_name`, tool arrays, and full match dictionaries including `source_row`, `base_bm25`, `matching_tools`, `missing_tools`, `penalty`, `raw_final_score`, `final_score`, `category`, and `content`).

* **Output Action Buttons (Bottom Row):**
  * **`Clear Output` (Left-Justified):** Clears all accumulated text from all three tabs (`Readable Summary`, `Project Instructions`, and `Raw JSON`), resets the internal run counter, and updates the status bar to `"Output cleared."` Use this before starting a clean test run you intend to export.
  * **`Save Output` (Right-Justified):** Exports the contents of the **currently active tab** to disk via a save dialog defaulting to `results_analysis/`:
    * When **`Readable Summary`** is active, it defaults to `results_analysis/ui_output.txt` (used, for example, to generate `results_analysis/test_suite_output.txt`).
    * When **`Project Instructions`** is active, it defaults to `results_analysis/ui_instructions.txt`.
    * When **`Raw JSON`** is active, it defaults to `results_analysis/ui_output.json`.
  * [**Save Output File Naming (`images/Save Output File Naming.png`)**](images/Save%20Output%20File%20Naming.png)**:** Shows the **Save Output** file dialog defaulting to `results_analysis/` and saving the active tab's output as `test_suite_output.txt`.

![Save Output File Naming](images/Save%20Output%20File%20Naming.png)

### 3. Run Actions & UI Screenshots

The **Run Actions** bar provides three execution modes powered by a background `QThread` (`BackendWorker`) so the UI remains responsive. All screenshots below are stored in `images/`.

#### Mode A: `Run Selected Tools`

Saves your currently checked tools and entered queries to `<User Tools Root Dir>/<user_id>_tool_selections/<user_id>_tools.json`, resolves implicit ontology dependencies, and executes the search against the active corpus.

* **Example workflow:**
  1. Set `User ID` to `dgoralczyk` and check `angle grinder`, `cordless drill`, and `drill` in **Available Garage Tools** (note how `clamps (dependency)` and `drill bits (dependency)` check automatically).
  2. Enter `closet, bench` in **Queries (comma-separated)** and click **`Run Selected Tools`**.
* **Screenshot Links & Descriptions:**
  * [**Run Selected Tools — Readable Summary Tab (`images/Run Selected Tools - Readable Summary Tab.png`)**](images/Run%20Selected%20Tools%20-%20Readable%20Summary%20Tab.png)**:** Shows the completed interactive run for user `dgoralczyk` with explicit tools (`angle grinder`, `cordless drill`, `drill`), ontology-resolved dependencies (`clamps (dependency)`, `drill bits (dependency)`), and ranked top-5 results for `"closet"` and `"bench"` with `final`, `bm25`, `penalty`, and `missing` tool summaries.

![Run Selected Tools - Readable Summary Tab](images/Run%20Selected%20Tools%20-%20Readable%20Summary%20Tab.png)

  * [**Run Selected Tools — Project Instructions Tab (`images/Run Selected Tools - Project Instructions Tab.png`)**](images/Run%20Selected%20Tools%20-%20Project%20Instructions%20Tab.png)**:** Shows the **`Project Instructions`** tab scrolled to the top for the same run, displaying the full step-by-step instructions from `DIY_dataset.csv` row 1033 (`[proj_1033] Light - Closet - Door`) along with its score and required/missing tool breakdown.

![Run Selected Tools - Project Instructions Tab](images/Run%20Selected%20Tools%20-%20Project%20Instructions%20Tab.png)

  * [**Run Selected Tools — Raw JSON Tab (`images/Run Selected Tools - Raw JSON Tab.png`)**](images/Run%20Selected%20Tools%20-%20Raw%20JSON%20Tab.png)**:** Shows the **`Raw JSON`** tab scrolled to the top with the structured report payload (`case_name`, `dependency_added_tools`, `effective_tools`, `explicitly_selected_tools`, and per-query `results` arrays) ready for inspection or export via **`Save Output`**.

![Run Selected Tools - Raw JSON Tab](images/Run%20Selected%20Tools%20-%20Raw%20JSON%20Tab.png)

#### Mode B: `Run JSON File...`

Opens a file picker (defaulting to your `<user_id>_tool_selections` folder) to load and execute a saved user or test-case JSON file. Selecting a file automatically populates **`User ID`**, checks the corresponding tools and `(dependency)` items in **Available Garage Tools**, and fills **`Queries (comma-separated)`** with the file's query list before running the search.

* **Example workflow:**
  1. Click **`Run JSON File...`** and select `data/user_tools/dgoralczyk_tool_selections/dgoralczyk_tools.json` (or any profile in `data/sim_20_users/`).
  2. Verify that the UI checkboxes and query input box automatically mirror the loaded JSON file, then inspect the results across all three tabs.
* **Screenshot Links & Descriptions:**
  * [**Run JSON File — File Selection Window (`images/Run JSON File - File Selection Window.png`)**](images/Run%20JSON%20File%20-%20File%20Selection%20Window.png)**:** Shows the **Select User/Test JSON File** dialog automatically navigated to `data/user_tools/dgoralczyk_tool_selections/` with `dgoralczyk_tools.json` selected.

![Run JSON File - File Selection Window](images/Run%20JSON%20File%20-%20File%20Selection%20Window.png)

  * [**Run JSON File — Readable Summary Tab (`images/Run JSON File - Readable Summary Tab.png`)**](images/Run%20JSON%20File%20-%20Readable%20Summary%20Tab.png)**:** Shows `dgoralczyk_tools.json` loaded via **`Run JSON File...`**, automatically checking the file's tools and `(dependency)` items on the left, populating `closet, bench` in the query input box, and displaying the ranked summary results.

![Run JSON File - Readable Summary Tab](images/Run%20JSON%20File%20-%20Readable%20Summary%20Tab.png)

  * [**Run JSON File — Project Instructions Tab (`images/Run JSON File - Project Instructions Tab.png`)**](images/Run%20JSON%20File%20-%20Project%20Instructions%20Tab.png)**:** Shows the **`Project Instructions`** tab for the loaded JSON profile, presenting the full `DIY_dataset.csv` row 1033 instructions (`[proj_1033] Light - Closet - Door`) directly beneath the `INSTRUCTIONS` run banner.

![Run JSON File - Project Instructions Tab](images/Run%20JSON%20File%20-%20Project%20Instructions%20Tab.png)

  * [**Run JSON File — Raw JSON Tab (`images/Run JSON File - Raw JSON Tab.png`)**](images/Run%20JSON%20File%20-%20Raw%20JSON%20Tab.png)**:** Shows the **`Raw JSON`** tab for the `dgoralczyk_tools.json` run, exposing the complete serialized tool arrays and match score breakdowns.

![Run JSON File - Raw JSON Tab](images/Run%20JSON%20File%20-%20Raw%20JSON%20Tab.png)

#### Mode C: `Run Test-Suite Folder...`

Opens a directory picker (pre-selecting `data/sim_20_users`) and batch-evaluates every `*.json` user profile in that directory sequentially under your active scoring parameters (`Penalty Weight`, `Min Relevance`, `Top-K`).

* **Example workflow:**
  1. Click **`Run Test-Suite Folder...`**, choose `data/sim_20_users` in the **Select Test-Suite Folder** dialog, and click **Choose**.
  2. All 20 simulated users (`sim_user_01.json` through `sim_user_20.json`, 200 total queries) execute as a single batch and populate all three output tabs.
* **Screenshot Links & Descriptions:**
  * [**Run Test-Suite — Folder Selection Window (`images/Run Test-Suite - Folder Selection Window.png`)**](images/Run%20Test-Suite%20-%20Folder%20Selection%20Window.png)**:** Shows the **Select Test-Suite Folder** dialog pre-navigated to `data/` with `sim_20_users` highlighted and ready to run.

![Run Test-Suite - Folder Selection Window](images/Run%20Test-Suite%20-%20Folder%20Selection%20Window.png)

  * [**Run Test-Suite — Readable Summary Tab (`images/Run Test-Suite - Readable Summary Tab.png`)**](images/Run%20Test-Suite%20-%20Readable%20Summary%20Tab.png)**:** Shows the multi-user batch summary output (including `[Tool Selection Group 20/20] sim_user_20_eval`) with per-user explicit/dependency tools, BM25 scores, missing-tool penalties (e.g., `penalty=-3.0` when `socket wrench` or `pliers` is missing), and status bar confirmation (`Completed 20 group(s)`).

![Run Test-Suite - Readable Summary Tab](images/Run%20Test-Suite%20-%20Readable%20Summary%20Tab.png)

  * [**Run Test-Suite — Project Instructions Tab (`images/Run Test-Suite - Project Instructions Tab.png`)**](images/Run%20Test-Suite%20-%20Project%20Instructions%20Tab.png)**:** Shows the **`Project Instructions`** tab for the 20-user batch evaluation (`sim_user_01` through `sim_user_20`), displaying the full `DIY_dataset.csv` row 284 instructions for `sim_user_01_eval`'s top match (`[proj_284] Walls - Show - House`).

![Run Test-Suite - Project Instructions Tab](images/Run%20Test-Suite%20-%20Project%20Instructions%20Tab.png)

  * [**Run Test-Suite — Raw JSON Tab (`images/Run Test-Suite - Raw JSON Tab.png`)**](images/Run%20Test-Suite%20-%20Raw%20JSON%20Tab.png)**:** Shows the **`Raw JSON`** tab for the 20-user batch run (`sim_user_01_eval` through `sim_user_20_eval`), containing the full JSON array of all 20 user evaluation groups and their match objects.

![Run Test-Suite - Raw JSON Tab](images/Run%20Test-Suite%20-%20Raw%20JSON%20Tab.png)

## Results & Evaluation Report

Evaluation was executed across the 20-user test suite (`data/sim_20_users/`, 200 total queries, 912 returned items across 191 non-empty queries) comparing:

* **Baseline (`results_analysis/eval_baseline_no_penalty.json`):** Unpenalized BM25 (`penalty_weight = 0.0`).
* **Default Penalized (`results_analysis/eval_default.json`):** Inventory-penalized BM25 (`penalty_weight = 3.0`, raw scores).
* **Floored Penalized (`results_analysis/eval_floor_zero.json`):** Inventory-penalized BM25 (`penalty_weight = 3.0`, `--floor-zero` enabled).

### Summary Metrics

| Metric | Baseline (`penalty_weight = 0.0`) | Default (`penalty_weight = 3.0`) | Floor Zero (`penalty_weight = 3.0`, `--floor-zero`) |
| :--- | :---: | :---: | :---: |
| Non-Empty Queries | `191 / 200` (`0.9550`) | `191 / 200` (`0.9550`) | `191 / 200` (`0.9550`) |
| Total Returned Items | `912` | `912` | `912` |
| `zero_missing_tool_rate` | `0.3980` (`39.8%`) | `0.7741` (`77.41%`) | `0.7741` (`77.41%`) |
| `avg_missing_tools_per_item` | `1.5844` | `0.3410` | `0.3410` |
| Top-5 Rank Shift Queries | — | `172 / 191` (`0.9005`) | `172 / 191` (`0.9005`) |
| Negative Raw Score Items | — | `35` (`0.0384`) | `35` (`0.0384`) |
| Floored Score Items | `0` | `0` | `35` |
| Invariant Violations (`invariant_verification.json`) | — | `0` | `0` |
| Deterministic Match | — | `true` | `true` |

### Key Findings

1. **Substantial Reduction in Missing Tools:** Applying `penalty_weight = 3.0` nearly doubles `zero_missing_tool_rate` from `0.3980` (`39.8%`) to `0.7741` (`77.41%`) and reduces `avg_missing_tools_per_item` by approximately `78.5%`, from `1.5844` down to `0.3410`, while preserving query coverage (`0.9550` across all `912` returned items).
2. **Meaningful Ranking Reordering:** Across the 191 non-empty queries, `172` queries (`0.9005`, or `90.05%`) experience a top-5 rank shift compared to unpenalized BM25, confirming that tool availability actively elevates feasible projects in the top results.
3. **Clean Zero-Floor Behavior:** Out of `912` returned items, `35` items (`0.0384`) have negative raw scores under `penalty_weight = 3.0`. Enabling `--floor-zero` clamps those `35` items (`floored_score_items` moving from `0` to `35`) without changing query recall, missing-tool rates, or top-5 rankings.
4. **Verified Invariants & Determinism:** `results_analysis/invariant_verification.json` confirms `0` violations, `deterministic_match: true`, and `archived_mismatches: []` across all 200 simulated queries.

## Reproducing Experiments & Workflows

### Script Permissions

When you clone the GitHub repository, the `./scripts/*.sh` files should download with executable privileges set.

Check whether the scripts are executable in your shell:

```bash
ls -l scripts/*.sh
```

If executable privileges are missing (for example, on a Windows `/mnt/c` mount or a filesystem that does not preserve executable bits), run:

```bash
chmod +x scripts/*.sh
```

### Run Pipeline Scripts

All end-to-end steps can be reproduced using the POSIX shell scripts in `scripts/`:

1. **Build the Corpus (`DIY_corpus.json`):**

   ```bash
   ./scripts/build_corpus.sh
   ```

2. **Run Evaluations (`eval_baseline_no_penalty.json`, `eval_default.json`, `eval_floor_zero.json`):**

   ```bash
   ./scripts/run_eval.sh
   ```

3. **Verify Scoring & Ranking Invariants (`invariant_verification.json`):**

   ```bash
   ./scripts/verify_invariants.sh
   ```

4. **Run the Full End-to-End Pipeline (Build + Evaluate + Verify):**

   ```bash
   ./scripts/generate_analysis.sh
   ```

## Appendix A: Complete Project File Reference

Every file created, generated, or referenced across the repository is cataloged below by directory.

### Root Directory (`./`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `README.md` | Markdown Documentation | Primary documentation covering project demonstration video link, setup, architecture, dataset/corpus pipeline, PyQt5 UI controls, quantitative evaluation report, UI screenshots, and file/function inventories. |

### Application & Pipeline Code (`code/`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `code/app.py` | Python Module / CLI | Implements `InventoryAwareSearchEngine`, BM25 lexical scoring with relevance guardrails (`min_relevance_score` and meaningful-token overlap), `resolve_implicit_dependencies`, `score_candidate` invariant assertions, `source_row` metadata pass-through, deterministic ranking, and CLI suite evaluation (`evaluate_suite_directory`). |
| `code/backend_runner.py` | Python Module | Bridges the search engine and UI; loads available ontology tools (`load_available_tools`), persists user selections (`save_user_tool_selection`), and executes single-selection (`process_selected_tools`) or JSON file/folder batch runs (`process_input_path`). |
| `code/format_dataset.py` | Python Module / CLI | Ingests `DIY_dataset.csv`, applies English + domain stop-word filtering and stemming, canonicalizes tool mentions via `tool_ontology.json` and `tool_synonyms.json`, preserves `source_row`, generates descriptive fallback titles, and writes `DIY_corpus.json`. |
| `code/generate_20_user_test_suite.py` | Python Module / CLI | Deterministically generates the 20 simulated user JSON files (`sim_user_01.json`–`sim_user_20.json`) with seeded garage tool profiles, ontology-expanded `effective_tools`, and sampled query sets. |
| `code/project_paths.py` | Python Module | Centralizes `PROJECT_ROOT` resolution, canonical directory/file constants (`DIY_CORPUS_JSON_PATH`, `TOOL_ONTOLOGY_PATH`, `TOOL_SYNONYMS_PATH`, `USER_TOOLS_DIR`, `DEFAULT_SUITE_DIR`), user ID sanitization, and path-ensuring helpers. |
| `code/pyqt_tool_search_ui.py` | Python GUI Application | PyQt5 desktop application (`ToolSearchWindow`) with background `QThread` execution (`BackendWorker`), automatic `(dependency)` checkbox synchronization, JSON-to-UI widget loading on `Run JSON File...`, `Readable Summary` / `Project Instructions` / `Raw JSON` output tabs with automatic scroll-to-top switching, left-justified `Clear Output`, and right-justified `Save Output` export to `results_analysis/`. |

### Automation & Evaluation Scripts (`scripts/`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `scripts/build_corpus.sh` | Shell Script | Validates `format_dataset.py`, `DIY_dataset.csv`, `tool_ontology.json`, and `tool_synonyms.json`, then builds `data/diy_dataset/corpus/DIY_corpus.json`. |
| `scripts/run_eval.sh` | Shell Script | Runs `code/app.py` across `data/sim_20_users` under three configurations (`penalty=0.0`, `penalty=3.0`, and `penalty=3.0 --floor-zero`), saving JSON outputs to `results_analysis/` and printing a console comparison summary. |
| `scripts/verify_invariants.sh` | Shell Script | Audits all 200 simulated queries for sort-key ordering, penalty arithmetic, run-to-run determinism, and exact parity with archived evaluation JSONs, writing `results_analysis/invariant_verification.json`. |
| `scripts/generate_analysis.sh` | Shell Script | Master orchestration script that runs `build_corpus.sh`, `run_eval.sh`, and `verify_invariants.sh` sequentially to regenerate all corpus and evaluation artifacts from scratch. |

### Data, Ontologies & User Profiles (`data/`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `data/diy_dataset/input_csv/DIY_dataset.csv` | Input Dataset (CSV) | Raw source dataset (~2.52 MB) containing DIY project rows, step-by-step descriptions/transcripts, and metadata. |
| `data/diy_dataset/corpus/DIY_corpus.json` | Generated Corpus (JSON) | Structured BM25 corpus (~4.87 MB) produced by `format_dataset.py`, containing `doc_id`, `source_row`, `title`, `content`, `category`, extracted `required_tools`, and stemmed `doc_tokens`. |
| `data/ontologies/tool_ontology.json` | Knowledge Base (JSON) | Defines the canonical DIY tool vocabulary and prerequisite dependency mappings (`dependencies`) used for implicit tool resolution. |
| `data/ontologies/tool_synonyms.json` | Knowledge Base (JSON) | Maps variant tool names, abbreviations, and colloquial phrases to canonical tool identifiers for corpus extraction and query normalization. |
| `data/sim_20_users/sim_user_01.json` – `sim_user_20.json` | Test Suite Profiles (JSON) | Twenty deterministic benchmark user files (`sim_user_01.json` through `sim_user_20.json`), each storing `user_id`, `case_name`, `inventory_profile`, `explicitly_selected_tools`, `dependency_added_tools`, `effective_tools`, and 10 `queries`. |
| `data/user_tools/dgoralczyk_tool_selections/dgoralczyk_tools.json` | User Profile (JSON) | Saved interactive tool inventory and query profile for user `dgoralczyk`, automatically created/updated when running selections in the PyQt5 UI. |

### UI Documentation Screenshots (`images/`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `images/DIY Inventory-Aware Tool Search App - Initial Startup.png` | UI Screenshot (PNG) | Captures the initial startup window state with default paths, parameters, loaded tool ontology, and empty output tabs. |
| `images/Run Selected Tools - Readable Summary Tab.png` | UI Screenshot (PNG) | Captures `Run Selected Tools` output in the `Readable Summary` tab with explicit and `(dependency)` tools checked. |
| `images/Run Selected Tools - Project Instructions Tab.png` | UI Screenshot (PNG) | Captures `Run Selected Tools` output in the `Project Instructions` tab showing full `DIY_dataset.csv` row text. |
| `images/Run Selected Tools - Raw JSON Tab.png` | UI Screenshot (PNG) | Captures `Run Selected Tools` output in the `Raw JSON` tab displaying the full serialized report structure. |
| `images/Run JSON File - File Selection Window.png` | UI Screenshot (PNG) | Captures the `Select User/Test JSON File` dialog selecting `dgoralczyk_tools.json`. |
| `images/Run JSON File - Readable Summary Tab.png` | UI Screenshot (PNG) | Captures `Run JSON File...` automatically populating UI checkboxes and query fields alongside `Readable Summary` results. |
| `images/Run JSON File - Project Instructions Tab.png` | UI Screenshot (PNG) | Captures `Run JSON File...` results in the `Project Instructions` tab with full tutorial text and CSV row provenance. |
| `images/Run JSON File - Raw JSON Tab.png` | UI Screenshot (PNG) | Captures `Run JSON File...` results in the `Raw JSON` tab. |
| `images/Run Test-Suite - Folder Selection Window.png` | UI Screenshot (PNG) | Captures the `Select Test-Suite Folder` dialog selecting `data/sim_20_users`. |
| `images/Run Test-Suite - Readable Summary Tab.png` | UI Screenshot (PNG) | Captures the 20-user batch evaluation summary in the `Readable Summary` tab. |
| `images/Run Test-Suite - Project Instructions Tab.png` | UI Screenshot (PNG) | Captures the 20-user batch evaluation output in the `Project Instructions` tab. |
| `images/Run Test-Suite - Raw JSON Tab.png` | UI Screenshot (PNG) | Captures the 20-user batch evaluation output in the `Raw JSON` tab. |
| `images/Save Output File Naming.png` | UI Screenshot (PNG) | Captures the `Save Output` file dialog saving output to `results_analysis/test_suite_output.txt`. |

### Evaluation & Verification Artifacts (`results_analysis/`)

| File | Type | Purpose & Role |
| :--- | :--- | :--- |
| `results_analysis/eval_baseline_no_penalty.json` | Evaluation Report (JSON) | Benchmark metrics across `sim_20_users` with `penalty_weight = 0.0` (standard unpenalized BM25 with relevance guardrails). |
| `results_analysis/eval_default.json` | Evaluation Report (JSON) | Benchmark metrics across `sim_20_users` with `penalty_weight = 3.0` and unfloored raw scores (`floor_zero = false`). |
| `results_analysis/eval_floor_zero.json` | Evaluation Report (JSON) | Benchmark metrics across `sim_20_users` with `penalty_weight = 3.0` and `--floor-zero` enabled (`floor_zero = true`). |
| `results_analysis/invariant_verification.json` | Audit Report (JSON) | Verification summary confirming `checked_queries: 200`, `violations: 0`, `deterministic_match: true`, and `archived_mismatches: []`. |
| `results_analysis/test_suite_output.txt` | Text Log / Summary | Archived human-readable summary output exported from running the test suite in the desktop UI (`Save Output` on the `Readable Summary` tab). |

## Appendix B: Code Function Reference

Every function and class method implemented across the six Python modules in `code/` is summarized below.

### `code/app.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `_dedupe_str_list(values)` | Strips whitespace and removes duplicate strings while preserving original list order. |
| `_normalize_tokens(tokens, syn_map)` | Filters stop words, maps tool synonyms, and stems tokens for consistent BM25 indexing and querying. |
| `resolve_implicit_dependencies(explicit_tools, ...)` | Performs a depth-first traversal of `tool_ontology.json` to expand owned tools with all transitive prerequisite tools. |
| `score_candidate(base_score, required_tools, ...)` | Computes matched/missing tools, subtracts the missing-tool penalty from BM25, optionally floors at `0.0`, and verifies partition invariants. |
| `load_corpus_records(corpus_path, ...)` | Loads `DIY_corpus.json`, canonicalizes required tools, generates fallback titles if needed, and normalizes document tokens. |
| `InventoryAwareSearchEngine.__init__(...)` | Initializes the search engine with corpus records, penalty/relevance thresholds, synonym mappings, and a `BM25Okapi` index. |
| `InventoryAwareSearchEngine._prepare_query_tokens(query)` | Tokenizes, filters, synonym-maps, and stems an input search query string. |
| `InventoryAwareSearchEngine._passes_relevance_guardrail(...)` | Verifies that a candidate document meets minimum meaningful-token overlap with the query before ranking. |
| `InventoryAwareSearchEngine.rank_unpenalized(query, top_k)` | Retrieves and ranks top-$K$ documents purely by filtered BM25 relevance without inventory penalties. |
| `InventoryAwareSearchEngine.search(query, effective_tools, top_k)` | Retrieves relevant documents, applies missing-tool penalties via `score_candidate`, and sorts deterministically. |
| `evaluate_suite_directory(suite_dir, records, ...)` | Evaluates all user JSON files in a directory and aggregates missing-tool rates, rank shifts, and score metrics. |
| `main()` | Parses CLI arguments and prints JSON evaluation metrics for a user test-suite directory. |

### `code/backend_runner.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `load_available_tools(ontology_path)` | Extracts a sorted, deduplicated list of all parent and prerequisite tool names from `tool_ontology.json`. |
| `_dedupe_str_list(values)` | Strips whitespace and deduplicates string lists while preserving insertion order. |
| `save_user_tool_selection(user_id, selected_tools, ...)` | Resolves tool dependencies and writes the user's explicit tools, effective tools, and queries to `<user_id>_tools.json`. |
| `_run_queries_for_payload(payload, engine, ...)` | Executes all queries in a single user/test-case dictionary and returns structured ranking and tool-breakdown results. |
| `process_selected_tools(user_id, selected_tools, ...)` | Runs an interactive UI tool selection and query list against the corpus and returns a formatted report list. |
| `process_input_path(input_path, ...)` | Loads a single user JSON file or a folder of JSON profiles and executes batch queries for every entry. |

### `code/format_dataset.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `stem_token(token)` | Stems a lowercase token using NLTK's `PorterStemmer` if installed, or a built-in English suffix-stripping fallback. |
| `tokenize_text(text, filter_stop_words)` | Extracts alphanumeric lowercase tokens and optionally removes domain/English stop words and single letters. |
| `_normalize_phrase_key(text)` | Normalizes a multi-word tool phrase into lowercase space-separated alphanumeric words for dictionary lookup. |
| `load_tool_dependencies(ontology_path)` | Reads `tool_ontology.json` and returns a normalized mapping of tools to their prerequisite dependency lists. |
| `load_tool_synonyms(synonyms_path)` | Reads `tool_synonyms.json` and builds a flat lookup map from surface aliases to canonical tool names. |
| `canonicalize_tool_name(name, syn_map)` | Maps a raw tool string or phrase to its canonical tool identifier using `syn_map`. |
| `_known_tool_vocab(deps_map, syn_map)` | Combines ontology tools and synonym aliases into a normalized phrase-to-canonical-tool dictionary. |
| `_extract_required_tools(raw_tools, content, ...)` | Parses explicit tool columns or scans project text with regex patterns to extract canonical required tools. |
| `generate_descriptive_title(content, required_tools, ...)` | Builds a unique, concise title from top content keywords and extracted tools when a dataset row lacks one. |
| `_tokens_to_stemmed_terms(tokens, syn_map)` | Filters stop words, maps tool synonyms, and stems tokens into indexable BM25 terms. |
| `build_corpus_records(csv_path, ...)` | Reads `DIY_dataset.csv`, extracts metadata/tools/tokens for each valid row, and returns structured corpus records. |
| `main()` | Parses CLI flags and writes the formatted corpus JSON (`DIY_corpus.json`) from `DIY_dataset.csv`. |

### `code/generate_20_user_test_suite.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `_dedupe_str_list(values)` | Strips whitespace and removes duplicate entries from a list of strings while preserving order. |
| `resolve_dependencies(explicit_tools, dependencies)` | Expands explicit tools with their transitive ontology prerequisites using depth-first traversal. |
| `generate_20_user_test_suite(output_dir, ...)` | Deterministically samples tool profiles and queries under a fixed seed to write `sim_user_01.json`–`sim_user_20.json`. |
| `main()` | Parses CLI options (`--out-dir`, `--seed`, `--users`, `--queries-per-user`) and generates the benchmark JSON suite. |

### `code/project_paths.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `_resolve_project_root()` | Locates the repository root directory whether scripts are invoked from `code/` or the project root. |
| `ensure_project_dirs()` | Creates all canonical `code/`, `data/`, ontology, dataset, and user-selection directories if missing. |
| `sanitize_user_id(user_id)` | Replaces unsafe path characters in a user ID with underscores, falling back to `"default_user"`. |
| `get_default_user_id()` | Retrieves and sanitizes the active OS username for default UI and file naming. |
| `get_user_selection_dir(user_id, ...)` | Resolves (and optionally creates) `<user_id>_tool_selections/` under `data/user_tools/`. |
| `get_user_selection_path(user_id, ...)` | Resolves the canonical `<user_id>_tools.json` file path inside the user's selection directory. |
| `ensure_ontology_file(ontology_path)` | Verifies that `tool_ontology.json` exists on disk, raising `FileNotFoundError` otherwise. |
| `ensure_synonyms_file(synonyms_path)` | Verifies that `tool_synonyms.json` exists on disk, raising `FileNotFoundError` otherwise. |
| `ensure_selection_file(selection_path, ...)` | Initializes a default `<user_id>_tools.json` profile on disk if it does not already exist. |
| `ensure_corpus_file(corpus_path, ...)` | Returns `DIY_corpus.json` if present, or automatically invokes `format_dataset.py` to build it from `DIY_dataset.csv`. |

### `code/pyqt_tool_search_ui.py`

| Function / Method | Brief Purpose |
| :--- | :--- |
| `BackendWorker.__init__(...)` | Stores search parameters, paths, and run mode (`selected` or `path`) for background thread execution. |
| `BackendWorker.run()` | Executes `process_selected_tools` or `process_input_path` off the GUI thread and emits `finished` or `failed`. |
| `ToolSearchWindow.__init__()` | Initializes the main PyQt5 window state, builds widgets, and loads the tool ontology checkboxes. |
| `ToolSearchWindow._build_ui()` | Constructs the configuration inputs, scoring spin boxes, run buttons, tool checklist, and three-tab output panel. |
| `ToolSearchWindow._scroll_area_to_top(area)` | Resets a text pane's vertical and horizontal scrollbars to the top-left origin. |
| `ToolSearchWindow._on_output_tab_changed(index)` | Scrolls the newly selected output tab (`Readable Summary`, `Project Instructions`, or `Raw JSON`) to the top. |
| `ToolSearchWindow._ensure_checkbox(tool)` | Returns an existing tool checkbox or dynamically creates and registers a new one in the garage tool list. |
| `ToolSearchWindow._sync_checkbox_states()` | Synchronizes checkbox checkmarks and ` (dependency)` labels whenever explicit selections or ontologies change. |
| `ToolSearchWindow._on_tool_toggled(tool, checked)` | Updates the explicit tool set when a user clicks a checkbox and triggers dependency synchronization. |
| `ToolSearchWindow._browse_corpus()` | Opens a file dialog to select an alternate `DIY_corpus.json` file. |
| `ToolSearchWindow._browse_ontology()` | Opens a file dialog to select an alternate `tool_ontology.json` file and reloads the tool list. |
| `ToolSearchWindow._reload_tools()` | Reloads tools and dependencies from `tool_ontology.json` while preserving valid explicit selections. |
| `ToolSearchWindow._select_all_tools()` | Marks every available garage tool as explicitly selected and updates checkbox states. |
| `ToolSearchWindow._clear_all_tools()` | Clears all selected tools and resets all tool checkboxes. |
| `ToolSearchWindow._load_json_into_ui(json_path)` | Populates `User ID`, tool checkboxes, and `Queries` in the UI from a selected JSON profile file. |
| `ToolSearchWindow._clear_output()` | Clears all three output tabs, resets the run counter, and updates the status bar. |
| `ToolSearchWindow._save_output()` | Saves the currently active output tab's text or JSON to disk (defaulting to `results_analysis/`). |
| `ToolSearchWindow._parse_queries()` | Splits the comma-separated query input box into a clean list of query strings. |
| `ToolSearchWindow._selected_tools_list()` | Returns the ordered list of tools explicitly checked by the user. |
| `ToolSearchWindow._set_busy(busy, status_msg, ...)` | Toggles button/panel enabled states, status text, and the progress bar during background runs. |
| `ToolSearchWindow._run_selected_tools()` | Saves the current UI tool selection to JSON and launches a `BackendWorker` search run. |
| `ToolSearchWindow._run_file()` | Prompts for a user/test JSON file, loads its settings into the UI, and executes it via `BackendWorker`. |
| `ToolSearchWindow._run_folder()` | Prompts for a test-suite folder (defaulting to `data/sim_20_users`) and batch-runs all JSON profiles inside it. |
| `ToolSearchWindow._start_worker(...)` | Creates and starts a `QThread` and `BackendWorker` to run search/evaluation without blocking the GUI. |
| `ToolSearchWindow._cleanup_worker()` | Safely schedules `BackendWorker` and `QThread` instances for deletion after thread completion. |
| `ToolSearchWindow._format_tool_list(tools)` | Formats a list of tool names as a comma-separated string, or `"(none)"` when empty. |
| `ToolSearchWindow._format_reports_summary(...)` | Formats search reports into a timestamped, scannable ranking summary for the `Readable Summary` tab. |
| `ToolSearchWindow._format_reports_instructions(...)` | Formats matched projects with their `DIY_dataset.csv` row numbers and full tutorial text for `Project Instructions`. |
| `ToolSearchWindow._on_worker_finished(reports)` | Appends formatted summary, instructions, and raw JSON outputs to their respective tabs when a run completes. |
| `ToolSearchWindow._on_worker_failed(error_msg)` | Re-enables the UI and displays an error dialog if a background search run raises an exception. |
| `main()` | Instantiates `QApplication`, displays `ToolSearchWindow`, and starts the Qt event loop. |