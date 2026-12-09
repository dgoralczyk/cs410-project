# ###########################################################################
#
# Filename: pyqt_tool_search_ui.py
#
# Purpose:  Implements the PyQt5 desktop GUI for interactive DIY project
#           search, garage tool selection with automatic ontology dependency
#           highlighting, batch JSON/folder test execution, full project
#           instruction viewing, and exporting readable or raw JSON results.
#
# Author:   David Goralczyk
# UID:      davidg11
#
# Course:   CS 410
# Term:     Fall 2026
#
# ###########################################################################
from datetime import datetime
import json
from pathlib import Path
import sys
import textwrap
from typing import Any

from PyQt5.QtCore import QObject, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app import resolve_implicit_dependencies
from backend_runner import (
    load_available_tools,
    process_input_path,
    process_selected_tools,
    save_user_tool_selection,
)
from format_dataset import load_tool_dependencies
from project_paths import (
    DATA_ROOT,
    DEFAULT_SUITE_DIR,
    DIY_CORPUS_JSON_PATH,
    TOOL_ONTOLOGY_PATH,
    USER_TOOLS_DIR,
    get_default_user_id,
    get_user_selection_dir,
)

DEPENDENCY_SUFFIX = " (dependency)"


class BackendWorker(QObject):
    finished = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(
        self,
        mode: str,
        corpus_path: Path,
        ontology_path: Path,
        penalty_weight: float,
        min_relevance_score: float,
        top_k: int,
        queries: list[str],
        user_id: str = "",
        selected_tools: list[str] | None = None,
        input_path: Path | None = None,
    ):
        super().__init__()
        self.mode = mode
        self.corpus_path = corpus_path
        self.ontology_path = ontology_path
        self.penalty_weight = penalty_weight
        self.min_relevance_score = min_relevance_score
        self.top_k = top_k
        self.queries = queries
        self.user_id = user_id
        self.selected_tools = selected_tools or []
        self.input_path = input_path

    def run(self) -> None:
        try:
            if self.mode == "selected":
                reports = process_selected_tools(
                    user_id=self.user_id,
                    selected_tools=self.selected_tools,
                    queries=self.queries,
                    corpus_path=self.corpus_path,
                    ontology_path=self.ontology_path,
                    penalty_weight=self.penalty_weight,
                    min_relevance_score=self.min_relevance_score,
                    top_k=self.top_k,
                )
            elif self.mode == "path":
                if self.input_path is None:
                    raise ValueError("No input file or folder selected.")
                reports = process_input_path(
                    input_path=self.input_path,
                    corpus_path=self.corpus_path,
                    ontology_path=self.ontology_path,
                    penalty_weight=self.penalty_weight,
                    min_relevance_score=self.min_relevance_score,
                    top_k=self.top_k,
                    fallback_queries=self.queries,
                )
            else:
                raise ValueError(f"Unsupported worker mode: {self.mode}")

            self.finished.emit(reports)
        except Exception as exc:
            self.failed.emit(str(exc))


class ToolSearchWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("DIY Inventory-Aware Tool Search")
        self.resize(1220, 820)

        self._thread: QThread | None = None
        self._worker: BackendWorker | None = None
        self._tool_checkboxes: dict[str, QCheckBox] = {}
        self._explicit_tools: set[str] = set()
        self._deps_map: dict[str, list[str]] = {}
        self._syncing_checkboxes: bool = False
        self._run_count: int = 0

        self._build_ui()
        self._reload_tools()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(10)

        # Top input section: Paths/Queries on left, Ranking & Scoring Parameters box on right
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        config_group = QGroupBox("Configuration && Query Input")
        config_grid = QGridLayout(config_group)
        config_grid.setSpacing(8)

        config_grid.addWidget(QLabel("User ID:"), 0, 0)
        self.user_id_edit = QLineEdit(get_default_user_id())
        config_grid.addWidget(self.user_id_edit, 0, 1)

        config_grid.addWidget(QLabel("User Tools Root Dir:"), 0, 2)
        self.user_tools_dir_edit = QLineEdit(str(USER_TOOLS_DIR))
        config_grid.addWidget(self.user_tools_dir_edit, 0, 3)

        config_grid.addWidget(QLabel("Corpus JSON:"), 1, 0)
        self.corpus_edit = QLineEdit(str(DIY_CORPUS_JSON_PATH))
        config_grid.addWidget(self.corpus_edit, 1, 1)

        self.browse_corpus_btn = QPushButton("Browse...")
        self.browse_corpus_btn.clicked.connect(self._browse_corpus)
        config_grid.addWidget(self.browse_corpus_btn, 1, 2)

        config_grid.addWidget(QLabel("Ontology JSON:"), 2, 0)
        self.ontology_edit = QLineEdit(str(TOOL_ONTOLOGY_PATH))
        config_grid.addWidget(self.ontology_edit, 2, 1)

        self.browse_ontology_btn = QPushButton("Browse...")
        self.browse_ontology_btn.clicked.connect(self._browse_ontology)
        config_grid.addWidget(self.browse_ontology_btn, 2, 2)

        self.reload_tools_btn = QPushButton("Reload Tool Ontology")
        self.reload_tools_btn.clicked.connect(self._reload_tools)
        config_grid.addWidget(self.reload_tools_btn, 2, 3)

        config_grid.addWidget(QLabel("Queries (comma-separated):"), 3, 0)
        self.queries_edit = QLineEdit("")
        self.queries_edit.setPlaceholderText(
            "Enter comma-separated queries (or leave blank to use JSON queries)"
        )
        config_grid.addWidget(self.queries_edit, 3, 1, 1, 3)

        top_row.addWidget(config_group, stretch=3)

        scoring_group = QGroupBox("Ranking && Scoring Parameters")
        scoring_grid = QGridLayout(scoring_group)
        scoring_grid.setSpacing(8)

        scoring_grid.addWidget(QLabel("Penalty Weight:"), 0, 0)
        self.penalty_spin = QDoubleSpinBox()
        self.penalty_spin.setRange(0.0, 50.0)
        self.penalty_spin.setSingleStep(0.5)
        self.penalty_spin.setValue(3.0)
        scoring_grid.addWidget(self.penalty_spin, 0, 1)

        scoring_grid.addWidget(QLabel("Min Relevance:"), 1, 0)
        self.min_rel_spin = QDoubleSpinBox()
        self.min_rel_spin.setRange(0.0, 50.0)
        self.min_rel_spin.setSingleStep(0.5)
        self.min_rel_spin.setValue(2.0)
        scoring_grid.addWidget(self.min_rel_spin, 1, 1)

        scoring_grid.addWidget(QLabel("Top-K:"), 2, 0)
        self.topk_spin = QSpinBox()
        self.topk_spin.setRange(1, 50)
        self.topk_spin.setValue(5)
        scoring_grid.addWidget(self.topk_spin, 2, 1)

        scoring_grid.setRowStretch(3, 1)
        top_row.addWidget(scoring_group, stretch=1)

        root_layout.addLayout(top_row)

        # Run actions group box below input section and above tool selections / output
        run_actions_group = QGroupBox("Run Actions")
        action_row = QHBoxLayout(run_actions_group)
        action_row.setSpacing(10)

        self.run_selected_btn = QPushButton("Run Selected Tools")
        self.run_selected_btn.clicked.connect(self._run_selected_tools)
        action_row.addWidget(self.run_selected_btn)

        self.run_file_btn = QPushButton("Run JSON File...")
        self.run_file_btn.clicked.connect(self._run_file)
        action_row.addWidget(self.run_file_btn)

        self.run_folder_btn = QPushButton("Run Test-Suite Folder...")
        self.run_folder_btn.clicked.connect(self._run_folder)
        action_row.addWidget(self.run_folder_btn)

        action_row.addStretch(1)
        root_layout.addWidget(run_actions_group)

        splitter = QSplitter(Qt.Horizontal)

        self.tools_group = QGroupBox("Available Garage Tools")
        tools_layout = QVBoxLayout(self.tools_group)

        tool_btn_row = QHBoxLayout()
        self.select_all_btn = QPushButton("Select All")
        self.select_all_btn.clicked.connect(self._select_all_tools)
        tool_btn_row.addWidget(self.select_all_btn)

        self.clear_all_btn = QPushButton("Clear All")
        self.clear_all_btn.clicked.connect(self._clear_all_tools)
        tool_btn_row.addWidget(self.clear_all_btn)
        tools_layout.addLayout(tool_btn_row)

        self.tools_scroll = QScrollArea()
        self.tools_scroll.setWidgetResizable(True)
        self.tools_container = QWidget()
        self.tools_checkbox_layout = QVBoxLayout(self.tools_container)
        self.tools_checkbox_layout.setAlignment(Qt.AlignTop)
        self.tools_scroll.setWidget(self.tools_container)
        tools_layout.addWidget(self.tools_scroll)

        splitter.addWidget(self.tools_group)

        output_group = QGroupBox("Search && Evaluation Output")
        output_layout = QVBoxLayout(output_group)

        mono_font = QFont("Consolas", 10)
        mono_font.setStyleHint(QFont.Monospace)

        self.output_tabs = QTabWidget()

        self.summary_output_area = QPlainTextEdit()
        self.summary_output_area.setReadOnly(True)
        self.summary_output_area.setFont(mono_font)
        self.output_tabs.addTab(self.summary_output_area, "Readable Summary")

        self.instructions_output_area = QPlainTextEdit()
        self.instructions_output_area.setReadOnly(True)
        self.instructions_output_area.setFont(mono_font)
        self.output_tabs.addTab(self.instructions_output_area, "Project Instructions")

        self.json_output_area = QPlainTextEdit()
        self.json_output_area.setReadOnly(True)
        self.json_output_area.setFont(mono_font)
        self.output_tabs.addTab(self.json_output_area, "Raw JSON")

        self.output_tabs.currentChanged.connect(self._on_output_tab_changed)

        output_layout.addWidget(self.output_tabs)

        output_btn_row = QHBoxLayout()
        self.clear_output_btn = QPushButton("Clear Output")
        self.clear_output_btn.clicked.connect(self._clear_output)
        output_btn_row.addWidget(self.clear_output_btn)

        output_btn_row.addStretch(1)

        self.save_output_btn = QPushButton("Save Output")
        self.save_output_btn.clicked.connect(self._save_output)
        output_btn_row.addWidget(self.save_output_btn)
        output_layout.addLayout(output_btn_row)

        splitter.addWidget(output_group)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        root_layout.addWidget(splitter, stretch=1)

        status_row = QHBoxLayout()
        self.status_label = QLabel("Ready.")
        status_row.addWidget(self.status_label, stretch=1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(240)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        status_row.addWidget(self.progress_bar)

        root_layout.addLayout(status_row)

    @staticmethod
    def _scroll_area_to_top(area: QPlainTextEdit) -> None:
        vbar = area.verticalScrollBar()
        hbar = area.horizontalScrollBar()
        if vbar is not None:
            vbar.setValue(vbar.minimum())
        if hbar is not None:
            hbar.setValue(hbar.minimum())

    def _on_output_tab_changed(self, index: int) -> None:
        widget = self.output_tabs.widget(index)
        if widget in (self.instructions_output_area, self.json_output_area, self.summary_output_area):
            QTimer.singleShot(0, lambda area=widget: self._scroll_area_to_top(area))

    def _ensure_checkbox(self, tool: str) -> QCheckBox:
        if tool in self._tool_checkboxes:
            return self._tool_checkboxes[tool]
        cb = QCheckBox(tool)
        cb.toggled.connect(lambda checked, t=tool: self._on_tool_toggled(t, checked))
        self._tool_checkboxes[tool] = cb
        self.tools_checkbox_layout.addWidget(cb)
        return cb

    def _sync_checkbox_states(self) -> None:
        explicit_ordered = [t for t in self._tool_checkboxes if t in self._explicit_tools]
        effective_tools = resolve_implicit_dependencies(explicit_ordered, self._deps_map)
        effective_set = set(effective_tools)

        for dep_tool in effective_tools:
            self._ensure_checkbox(dep_tool)

        self._syncing_checkboxes = True
        try:
            for tool, cb in self._tool_checkboxes.items():
                is_explicit = tool in self._explicit_tools
                is_dep_only = (not is_explicit) and (tool in effective_set)
                should_check = is_explicit or is_dep_only
                desired_text = f"{tool}{DEPENDENCY_SUFFIX}" if is_dep_only else tool

                if cb.text() != desired_text:
                    cb.setText(desired_text)
                if cb.isChecked() != should_check:
                    cb.setChecked(should_check)
        finally:
            self._syncing_checkboxes = False

    def _on_tool_toggled(self, tool: str, checked: bool) -> None:
        if self._syncing_checkboxes:
            return
        if checked:
            self._explicit_tools.add(tool)
        else:
            self._explicit_tools.discard(tool)
        self._sync_checkbox_states()

    def _browse_corpus(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select DIY Corpus JSON",
            self.corpus_edit.text().strip() or str(DIY_CORPUS_JSON_PATH.parent),
            "JSON Files (*.json);;All Files (*)",
        )
        if selected:
            self.corpus_edit.setText(selected)

    def _browse_ontology(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select Tool Ontology JSON",
            self.ontology_edit.text().strip() or str(TOOL_ONTOLOGY_PATH.parent),
            "JSON Files (*.json);;All Files (*)",
        )
        if selected:
            self.ontology_edit.setText(selected)
            self._reload_tools()

    def _reload_tools(self) -> None:
        previous_explicit = set(self._explicit_tools)

        while self.tools_checkbox_layout.count():
            item = self.tools_checkbox_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._tool_checkboxes.clear()
        self._explicit_tools.clear()

        ontology_path = Path(self.ontology_edit.text().strip() or str(TOOL_ONTOLOGY_PATH))
        try:
            tools = load_available_tools(ontology_path)
            self._deps_map = load_tool_dependencies(ontology_path)
        except Exception as exc:
            QMessageBox.warning(self, "Ontology Load Warning", f"Could not load tools:\n{exc}")
            tools = []
            self._deps_map = {}

        for tool in tools:
            self._ensure_checkbox(tool)

        self._explicit_tools = {t for t in previous_explicit if t in self._tool_checkboxes}
        self._sync_checkbox_states()

        self.status_label.setText(f"Loaded {len(tools)} tools from {ontology_path.name}.")

    def _select_all_tools(self) -> None:
        self._explicit_tools = set(self._tool_checkboxes.keys())
        self._sync_checkbox_states()

    def _clear_all_tools(self) -> None:
        self._explicit_tools.clear()
        self._sync_checkbox_states()

    def _load_json_into_ui(self, json_path: Path) -> None:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        payload: dict[str, Any] | None = None
        if isinstance(raw, dict):
            payload = raw
        elif isinstance(raw, list):
            for entry in raw:
                if isinstance(entry, dict):
                    payload = entry
                    break

        if payload is None:
            return

        user_val = str(payload.get("user_id") or "").strip()
        if user_val:
            self.user_id_edit.setText(user_val)

        raw_tools = (
            payload.get("explicitly_selected_tools")
            if payload.get("explicitly_selected_tools") is not None
            else (
                payload.get("selected_tools")
                if payload.get("selected_tools") is not None
                else payload.get("effective_tools")
            )
        )
        if isinstance(raw_tools, list):
            selected_set: set[str] = set()
            for item in raw_tools:
                tool_name = str(item).strip().lower()
                if tool_name:
                    self._ensure_checkbox(tool_name)
                    selected_set.add(tool_name)
            self._explicit_tools = selected_set
            self._sync_checkbox_states()

        raw_queries = payload.get("queries")
        if isinstance(raw_queries, list):
            cleaned_queries = [str(q).strip() for q in raw_queries if str(q).strip()]
            self.queries_edit.setText(", ".join(cleaned_queries))

    def _clear_output(self) -> None:
        self.summary_output_area.clear()
        self.instructions_output_area.clear()
        self.json_output_area.clear()
        self._run_count = 0
        self.status_label.setText("Output cleared.")

    def _save_output(self) -> None:
        current_tab = self.output_tabs.currentWidget()
        if current_tab is self.json_output_area:
            active_area = self.json_output_area
            default_name = "ui_output.json"
            file_filter = "JSON Files (*.json);;Text Files (*.txt *.log);;All Files (*)"
        elif current_tab is self.instructions_output_area:
            active_area = self.instructions_output_area
            default_name = "ui_instructions.txt"
            file_filter = "Text Files (*.txt *.log *.md);;JSON Files (*.json);;All Files (*)"
        else:
            active_area = self.summary_output_area
            default_name = "ui_output.txt"
            file_filter = "Text Files (*.txt *.log *.md);;JSON Files (*.json);;All Files (*)"

        content = active_area.toPlainText()
        if not content.strip():
            QMessageBox.information(self, "Nothing to Save", "The output window is currently empty.")
            return

        results_dir = Path(__file__).resolve().parent.parent / "results_analysis"
        results_dir.mkdir(parents=True, exist_ok=True)
        default_path = str(results_dir / default_name)

        selected_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Output",
            default_path,
            file_filter,
        )
        if not selected_path:
            return

        target = Path(selected_path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", f"Failed to save output:\n{exc}")
            return

        self.status_label.setText(f"Saved output to {target}.")

    def _parse_queries(self) -> list[str]:
        raw = self.queries_edit.text().strip()
        if not raw:
            return []
        return [part.strip() for part in raw.split(",") if part.strip()]

    def _selected_tools_list(self) -> list[str]:
        return [tool for tool in self._tool_checkboxes if tool in self._explicit_tools]

    def _set_busy(self, busy: bool, status_msg: str, folder_mode: bool = False) -> None:
        self.run_selected_btn.setEnabled(not busy)
        self.run_file_btn.setEnabled(not busy)
        self.run_folder_btn.setEnabled(not busy)
        self.reload_tools_btn.setEnabled(not busy)
        if busy and folder_mode:
            self.tools_group.setEnabled(False)
            self.queries_edit.setEnabled(False)
        elif not busy:
            self.tools_group.setEnabled(True)
            self.queries_edit.setEnabled(True)
        self.status_label.setText(status_msg)
        if busy:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 1)
            self.progress_bar.setValue(1)

    def _run_selected_tools(self) -> None:
        user_id = self.user_id_edit.text().strip() or "default_user"
        selected_tools = self._selected_tools_list()
        queries = self._parse_queries()
        user_tools_root = Path(self.user_tools_dir_edit.text().strip() or str(USER_TOOLS_DIR))
        ontology_path = Path(self.ontology_edit.text().strip() or str(TOOL_ONTOLOGY_PATH))

        try:
            saved_path = save_user_tool_selection(
                user_id=user_id,
                selected_tools=selected_tools,
                queries=queries,
                output_dir=user_tools_root,
                ontology_path=ontology_path,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", f"Failed to save tool selection:\n{exc}")
            return

        self._start_worker(
            mode="selected",
            user_id=user_id,
            selected_tools=selected_tools,
            status_msg=f"Saved selection to {saved_path.parent.name}/{saved_path.name}; running search...",
        )

    def _run_file(self) -> None:
        user_id = self.user_id_edit.text().strip() or get_default_user_id()
        user_tools_root = Path(self.user_tools_dir_edit.text().strip() or str(USER_TOOLS_DIR))
        user_dir = get_user_selection_dir(
            user_id=user_id,
            base_dir=user_tools_root,
            ensure_exists=True,
        )
        start_dir = (
            user_dir
            if user_dir.exists()
            else (user_tools_root if user_tools_root.exists() else DATA_ROOT)
        )
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select User/Test JSON File",
            str(start_dir),
            "JSON Files (*.json);;All Files (*)",
        )
        if not selected:
            return
        selected_path = Path(selected)
        try:
            self._load_json_into_ui(selected_path)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "JSON Load Warning",
                f"Could not populate UI fields from {selected_path.name}:\n{exc}",
            )
        self._start_worker(mode="path", input_path=selected_path, folder_mode=False)

    def _run_folder(self) -> None:
        dialog = QFileDialog(self, "Select Test-Suite Folder")
        dialog.setFileMode(QFileDialog.Directory)
        dialog.setOption(QFileDialog.ShowDirsOnly, True)
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setDirectory(str(DATA_ROOT))
        if DEFAULT_SUITE_DIR.exists():
            dialog.selectFile(str(DEFAULT_SUITE_DIR))

        if dialog.exec_() != QFileDialog.Accepted:
            return
        selected = dialog.selectedFiles()
        if not selected:
            return
        self._start_worker(mode="path", input_path=Path(selected[0]), folder_mode=True)

    def _start_worker(
        self,
        mode: str,
        user_id: str = "",
        selected_tools: list[str] | None = None,
        input_path: Path | None = None,
        status_msg: str = "Running search...",
        folder_mode: bool = False,
    ) -> None:
        if self._thread is not None and self._thread.isRunning():
            QMessageBox.information(self, "Busy", "A search run is already in progress.")
            return

        corpus_path = Path(self.corpus_edit.text().strip() or str(DIY_CORPUS_JSON_PATH))
        ontology_path = Path(self.ontology_edit.text().strip() or str(TOOL_ONTOLOGY_PATH))
        queries = self._parse_queries()

        self._set_busy(True, status_msg, folder_mode=folder_mode)

        self._thread = QThread(self)
        self._worker = BackendWorker(
            mode=mode,
            corpus_path=corpus_path,
            ontology_path=ontology_path,
            penalty_weight=float(self.penalty_spin.value()),
            min_relevance_score=float(self.min_rel_spin.value()),
            top_k=int(self.topk_spin.value()),
            queries=queries,
            user_id=user_id,
            selected_tools=selected_tools,
            input_path=input_path,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._cleanup_worker)
        self._thread.start()

    def _cleanup_worker(self) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None

    @staticmethod
    def _format_tool_list(tools: Any) -> str:
        if not isinstance(tools, list) or not tools:
            return "(none)"
        return ", ".join(str(t) for t in tools)

    def _format_reports_summary(self, reports: list[dict[str, Any]], timestamp: str) -> str:
        user_ids = [str(r.get("user_id") or r.get("case_name") or "unknown") for r in reports]
        if len(user_ids) == 1:
            banner = f"RUN @ {timestamp} | user: {user_ids[0]}"
        else:
            banner = f"RUN @ {timestamp} | users: {', '.join(user_ids)} ({len(reports)} group(s))"

        lines: list[str] = [
            "=" * 88,
            banner,
            "=" * 88,
        ]

        if not reports:
            lines.append("No JSON test cases or reports were returned.")
            lines.append("")
            return "\n".join(lines)

        for idx, rep in enumerate(reports, start=1):
            label = str(rep.get("case_name") or rep.get("user_id") or f"group_{idx}")
            source = str(rep.get("source_file") or "UI selection")
            explicit_tools = rep.get("explicitly_selected_tools") or []
            added_tools = rep.get("dependency_added_tools") or []
            effective_tools = rep.get("effective_tools") or rep.get("selected_tools") or []

            lines.append(f"[Tool Selection Group {idx}/{len(reports)}] {label}")
            lines.append(f"  {'Source':<26}: {source}")
            lines.append(
                f"  {'Explicitly Selected Tools':<26}: {self._format_tool_list(explicit_tools)}"
            )
            lines.append(
                f"  {'Dependency-Added Tools':<26}: {self._format_tool_list(added_tools)}"
            )
            lines.append(
                f"  {'Effective Tools':<26}: {self._format_tool_list(effective_tools)}"
            )
            lines.append("  Query Data:")

            results_by_query = rep.get("results") or []
            if not results_by_query:
                lines.append("    (no queries executed)")
            else:
                for q_idx, q_entry in enumerate(results_by_query, start=1):
                    query_text = str(q_entry.get("query") or "")
                    matches = q_entry.get("matches") or []
                    lines.append(f"    Query {q_idx}: \"{query_text}\" -> {len(matches)} match(es)")
                    for rank, item in enumerate(matches, start=1):
                        title = str(item.get("title") or item.get("doc_id") or "untitled")
                        doc_id = str(item.get("doc_id") or "")
                        final_score = item.get("final_score", item.get("score", 0.0))
                        base_bm25 = item.get("base_bm25", 0.0)
                        penalty = item.get("penalty", 0.0)
                        missing = self._format_tool_list(item.get("missing_tools") or [])
                        lines.append(
                            f"      #{rank} [{doc_id}] {title} | "
                            f"final={final_score} (bm25={base_bm25}, penalty=-{penalty}) | "
                            f"missing: {missing}"
                        )
            lines.append("-" * 88)

        lines.append("")
        return "\n".join(lines)

    def _format_reports_instructions(self, reports: list[dict[str, Any]], timestamp: str) -> str:
        user_ids = [str(r.get("user_id") or r.get("case_name") or "unknown") for r in reports]
        if len(user_ids) == 1:
            banner = f"INSTRUCTIONS @ {timestamp} | user: {user_ids[0]}"
        else:
            banner = f"INSTRUCTIONS @ {timestamp} | users: {', '.join(user_ids)} ({len(reports)} group(s))"

        lines: list[str] = [
            "=" * 88,
            banner,
            "=" * 88,
        ]

        if not reports:
            lines.append("No JSON test cases or reports were returned.")
            lines.append("")
            return "\n".join(lines)

        for idx, rep in enumerate(reports, start=1):
            label = str(rep.get("case_name") or rep.get("user_id") or f"group_{idx}")
            lines.append(f"[Tool Selection Group {idx}/{len(reports)}] {label}")

            results_by_query = rep.get("results") or []
            if not results_by_query:
                lines.append("  (no queries executed)")
                lines.append("-" * 88)
                continue

            for q_idx, q_entry in enumerate(results_by_query, start=1):
                query_text = str(q_entry.get("query") or "")
                matches = q_entry.get("matches") or []
                lines.append(f"\n  Query {q_idx}: \"{query_text}\" -> {len(matches)} match(es)")
                if not matches:
                    lines.append("    (no matching projects)")
                    continue

                for rank, item in enumerate(matches, start=1):
                    title = str(item.get("title") or item.get("doc_id") or "untitled")
                    doc_id = str(item.get("doc_id") or "")
                    source_row = item.get("source_row")
                    row_tag = f" | DIY_dataset.csv row {source_row}" if source_row is not None else ""
                    final_score = item.get("final_score", item.get("score", 0.0))
                    req_tools = self._format_tool_list(item.get("required_tools") or [])
                    missing = self._format_tool_list(item.get("missing_tools") or [])
                    content = str(item.get("content") or "(no instruction text available)").strip()

                    lines.append("  " + "~" * 84)
                    lines.append(f"  #{rank} [{doc_id}]{row_tag} — {title}")
                    lines.append(
                        f"     Score: {final_score} | Required: {req_tools} | Missing: {missing}"
                    )
                    lines.append("     Instructions:")
                    wrapped = textwrap.fill(
                        content,
                        width=82,
                        initial_indent="       ",
                        subsequent_indent="       ",
                    )
                    lines.append(wrapped)

            lines.append("-" * 88)

        lines.append("")
        return "\n".join(lines)

    def _on_worker_finished(self, reports: list[dict[str, Any]]) -> None:
        self._run_count += 1
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        summary_text = self._format_reports_summary(reports, timestamp)
        self.summary_output_area.appendPlainText(summary_text)

        instructions_text = self._format_reports_instructions(reports, timestamp)
        self.instructions_output_area.appendPlainText(instructions_text)

        self.json_output_area.appendPlainText(f"--- RUN @ {timestamp} ---")
        self.json_output_area.appendPlainText(json.dumps(reports, indent=2))
        self.json_output_area.appendPlainText("")

        self._set_busy(False, f"Completed {len(reports)} group(s) at {timestamp}.")

    def _on_worker_failed(self, error_msg: str) -> None:
        self._set_busy(False, "Run failed.")
        QMessageBox.critical(self, "Backend Error", error_msg)


def main() -> None:
    app = QApplication(sys.argv)
    window = ToolSearchWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

