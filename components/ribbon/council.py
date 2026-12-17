"""Popol Nah (The Council) — hybrid multi-model/agent orchestrator with blind peer review and Aj Pop judging."""

from __future__ import annotations

import copy
from pathlib import Path
import shlex
import sys
from typing import Any, Callable

# Ensure sibling modules resolve both under shell.py and standalone execution.
_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from council_config import (
    API_PROVIDERS,
    ConfigError,
    CouncilConfig,
    DEFAULT_OLLAMA_ENDPOINT,
    FORMATS,
    GeneralConfig,
    MAX_TIMEOUT_SECONDS,
    MIN_TIMEOUT_SECONDS,
    SEAT_KINDS,
    SKILL_DELIVERIES,
    SeatConfig,
    SkillCatalog,
    WORKSPACE_MODES,
    default_config_path,
    discover_skills,
    load_or_init_config,
    resolve_archive_dir,
    save_config,
    slugify_seat_id,
    validate_config,
)
import council_theme
from council_engine import (
    JudgeState,
    PostVerdictApplyRecord,
    ROUNDS,
    RoundEntry,
    RoundRunner,
    Session,
    aggregate_leaderboard,
    build_cli_invocation,
    build_post_verdict_apply_prompt,
    cast_verdict,
    create_session,
    default_chair_alias,
    evaluate_round_gate,
    prepare_judge,
    prepare_round,
    reset_judge_for_retry,
    reset_seat_for_retry,
    save_session_archive,
    skip_judge,
    skip_seat_in_round,
    submit_manual_judge_response,
    submit_manual_response,
    validate_session_start,
)

# Backwards-compatible default seat map matching the original prototype.
SEATS = {
    "ChatGPT": "",
    "Claude": "",
    "Antigravity": "",
    "DeepSeek R1": "Local · Ollama",
    "Gemini": "API free tier",
    "DeepSeek": "Metered API",
    "Grok": "Metered API",
    "OpenCode": "CLI",
    "Factory Droid": "CLI",
}


def choice(values, active):
    box = Gtk.ComboBoxText()
    for value in values:
        box.append_text(value)
    if len(list(values)) > 0:
        box.set_active(max(0, active))
    return box


def _add_class(widget: Gtk.Widget, *names: str) -> Gtk.Widget:
    ctx = widget.get_style_context()
    for name in names:
        ctx.add_class(name)
    return widget


def _clear_container(container: Gtk.Container) -> None:
    for child in container.get_children():
        container.remove(child)
        child.destroy()


def _textview_text(view: Gtk.TextView) -> str:
    buf = view.get_buffer()
    return buf.get_text(*buf.get_bounds(), True)


def _make_scrolled_text(
    text: str = "",
    *,
    editable: bool = False,
    min_height: int = 90,
    accessible_name: str | None = None,
) -> tuple[Gtk.ScrolledWindow, Gtk.TextView]:
    view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
    view.set_editable(editable)
    view.set_cursor_visible(editable)
    view.get_buffer().set_text(text)
    if accessible_name:
        view.get_accessible().set_name(accessible_name)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.set_shadow_type(Gtk.ShadowType.IN)
    scroll.set_min_content_height(min_height)
    scroll.add(view)
    return scroll, view


def _copy_to_clipboard(widget: Gtk.Widget, text: str) -> None:
    display = widget.get_display() if widget is not None else Gdk.Display.get_default()
    if display is None:
        return
    clipboard = Gtk.Clipboard.get_default(display)
    clipboard.set_text(text, -1)
    clipboard.store()


def _badge(text: str, style_class: str = "council-badge") -> Gtk.Label:
    lbl = Gtk.Label(label=text, xalign=0)
    _add_class(lbl, style_class)
    return lbl


def _wrap_label(
    text: str,
    *,
    selectable: bool = False,
    max_width_chars: int = 72,
) -> Gtk.Label:
    lbl = Gtk.Label(label=text, xalign=0, selectable=selectable, wrap=True)
    lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    lbl.set_max_width_chars(max_width_chars)
    return lbl


def _seat_privacy_badge(seat: SeatConfig) -> str:
    if seat.access_label.strip():
        return seat.access_label.strip()
    return {
        "ollama": "Local · Ollama",
        "api": f"API · {seat.provider}",
        "cli": f"CLI · {seat.workspace_mode}",
        "manual": "Web · Manual",
    }.get(seat.kind, seat.kind)


# ---------------------------------------------------------------------------
# Seats & Skills Editor Dialog (Milestone 1)
# ---------------------------------------------------------------------------


class SeatsSkillsDialog(Gtk.Dialog):
    """GTK editor for ~/.config/kawiilwm/council/config.toml and skill roots."""

    def __init__(
        self,
        parent: Gtk.Window,
        config: CouncilConfig,
        skill_catalog: SkillCatalog,
        config_path: Path,
        *,
        read_only_reason: str | None = None,
        on_saved: Callable[[CouncilConfig, SkillCatalog], None] | None = None,
    ) -> None:
        super().__init__(
            title="Popol Nah — Seats & Skills",
            transient_for=parent,
            modal=True,
        )
        self.set_default_size(760, 560)
        self.set_name("council")
        self._draft: CouncilConfig = copy.deepcopy(config)
        self._catalog: SkillCatalog = skill_catalog
        self._config_path = config_path
        self._read_only_reason = read_only_reason
        self._on_saved = on_saved
        self._selected_idx: int = 0 if self._draft.seats else -1
        self._loading_seat_form = False
        self._skill_checks: dict[str, Gtk.CheckButton] = {}

        area = self.get_content_area()
        area.set_spacing(8)
        area.set_margin_top(12)
        area.set_margin_bottom(12)
        area.set_margin_start(12)
        area.set_margin_end(12)

        if read_only_reason:
            banner = Gtk.Label(
                label=(
                    f"Config is in read-only fallback mode ({read_only_reason}). "
                    f"Fix {config_path} and reload before saving."
                ),
                xalign=0,
                wrap=True,
            )
            _add_class(banner, "council-banner-warn")
            area.pack_start(banner, False, False, 0)

        self._error_label = Gtk.Label(xalign=0, wrap=True)
        _add_class(self._error_label, "council-banner-err")
        self._error_label.set_no_show_all(True)
        area.pack_start(self._error_label, False, False, 0)

        notebook = Gtk.Notebook()
        area.pack_start(notebook, True, True, 0)

        notebook.append_page(self._build_seats_tab(), Gtk.Label(label="Seats"))
        notebook.append_page(self._build_skills_tab(), Gtk.Label(label="Skills"))
        notebook.append_page(self._build_general_tab(), Gtk.Label(label="General"))

        cancel_btn = self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self._save_btn = self.add_button("Save config.toml", Gtk.ResponseType.APPLY)
        _add_class(self._save_btn, "council-primary")
        if read_only_reason:
            self._save_btn.set_sensitive(False)
            cancel_btn.grab_focus()

        self.connect("response", self._on_response)
        self._refresh_seat_list()
        self._refresh_skills_view()
        self.show_all()

    # -- Tab 1: Seats --
    def _build_seats_tab(self) -> Gtk.Widget:
        paned = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12, margin=10)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        left.set_size_request(210, -1)
        list_scroll = Gtk.ScrolledWindow()
        list_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        list_scroll.set_shadow_type(Gtk.ShadowType.IN)
        self._seat_listbox = Gtk.ListBox()
        self._seat_listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._seat_listbox.connect("row-selected", self._on_seat_selected)
        list_scroll.add(self._seat_listbox)
        left.pack_start(list_scroll, True, True, 0)

        btn_row = Gtk.Box(spacing=6)
        add_btn = Gtk.Button(label="+ Add seat")
        add_btn.connect("clicked", self._on_add_seat)
        rm_btn = Gtk.Button(label="Remove")
        _add_class(rm_btn, "council-danger")
        rm_btn.connect("clicked", self._on_remove_seat)
        btn_row.pack_start(add_btn, True, True, 0)
        btn_row.pack_start(rm_btn, True, True, 0)
        left.pack_start(btn_row, False, False, 0)
        paned.pack_start(left, False, False, 0)

        right_scroll = Gtk.ScrolledWindow()
        right_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._seat_form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right_scroll.add(self._seat_form)
        paned.pack_start(right_scroll, True, True, 0)

        grid = Gtk.Grid(column_spacing=10, row_spacing=6)
        self._seat_form.pack_start(grid, False, False, 0)

        self._f_id = Gtk.Entry()
        self._f_name = Gtk.Entry()
        self._f_kind = choice(SEAT_KINDS, 0)
        self._f_access = Gtk.Entry()
        self._f_enabled = Gtk.CheckButton(label="Enabled in planner lineup")
        self._f_timeout = Gtk.Entry()
        self._f_timeout.set_placeholder_text("Inherit [general] timeout")

        fields = [
            ("Seat ID", self._f_id),
            ("Display name", self._f_name),
            ("Kind", self._f_kind),
            ("Access label", self._f_access),
            ("Timeout (s)", self._f_timeout),
            ("", self._f_enabled),
        ]
        for row_i, (lbl, widget) in enumerate(fields):
            if lbl:
                grid.attach(Gtk.Label(label=lbl, xalign=0), 0, row_i, 1, 1)
            grid.attach(widget, 1, row_i, 1, 1)
            widget.set_hexpand(True)

        # Kind-specific stack
        self._kind_stack = Gtk.Stack()
        self._seat_form.pack_start(self._kind_stack, False, False, 0)

        # Ollama page
        ogrid = Gtk.Grid(column_spacing=10, row_spacing=6)
        self._f_ollama_endpoint = Gtk.Entry()
        self._f_ollama_model = Gtk.Entry()
        ogrid.attach(Gtk.Label(label="Endpoint", xalign=0), 0, 0, 1, 1)
        ogrid.attach(self._f_ollama_endpoint, 1, 0, 1, 1)
        ogrid.attach(Gtk.Label(label="Model", xalign=0), 0, 1, 1, 1)
        ogrid.attach(self._f_ollama_model, 1, 1, 1, 1)
        self._f_ollama_endpoint.set_hexpand(True)
        self._f_ollama_model.set_hexpand(True)
        self._kind_stack.add_named(ogrid, "ollama")

        # API page
        agrid = Gtk.Grid(column_spacing=10, row_spacing=6)
        self._f_api_provider = choice(API_PROVIDERS, 0)
        self._f_api_model = Gtk.Entry()
        self._f_api_base_url = Gtk.Entry()
        self._f_api_base_url.set_placeholder_text("Optional custom base URL")
        self._f_api_key_env = Gtk.Entry()
        self._f_api_key_env.set_placeholder_text("e.g. GEMINI_API_KEY")
        self._f_api_key_keyring = Gtk.Entry()
        self._f_api_key_keyring.set_placeholder_text("e.g. kawiilwm/gemini")
        api_note = Gtk.Label(
            label="Secrets are resolved at runtime from env or secret-tool — never stored in config.toml.",
            xalign=0,
            wrap=True,
        )
        _add_class(api_note, "council-muted")
        for r, (lbl, w) in enumerate(
            [
                ("Provider", self._f_api_provider),
                ("Model", self._f_api_model),
                ("Base URL", self._f_api_base_url),
                ("API key env", self._f_api_key_env),
                ("Keyring key", self._f_api_key_keyring),
            ]
        ):
            agrid.attach(Gtk.Label(label=lbl, xalign=0), 0, r, 1, 1)
            agrid.attach(w, 1, r, 1, 1)
            w.set_hexpand(True)
        agrid.attach(api_note, 0, 5, 2, 1)
        self._kind_stack.add_named(agrid, "api")

        # CLI page
        cgrid = Gtk.Grid(column_spacing=10, row_spacing=6)
        self._f_cli_command = Gtk.Entry()
        self._f_cli_command.set_placeholder_text('e.g. opencode run "{prompt}"')
        self._f_cli_workspace = choice(WORKSPACE_MODES, 0)
        self._f_cli_skill_delivery = choice(SKILL_DELIVERIES, 0)
        for r, (lbl, w) in enumerate(
            [
                ("Command", self._f_cli_command),
                ("Workspace mode", self._f_cli_workspace),
                ("Skill delivery", self._f_cli_skill_delivery),
            ]
        ):
            cgrid.attach(Gtk.Label(label=lbl, xalign=0), 0, r, 1, 1)
            cgrid.attach(w, 1, r, 1, 1)
            w.set_hexpand(True)
        self._kind_stack.add_named(cgrid, "cli")

        # Manual page
        m_lbl = Gtk.Label(
            label="Manual web seat: generates one-click Copy prompt / Paste response cards in every round.",
            xalign=0,
            wrap=True,
        )
        _add_class(m_lbl, "council-muted")
        self._kind_stack.add_named(m_lbl, "manual")

        # Default skills checklist + size warning badge
        skills_hdr = Gtk.Box(spacing=8)
        skills_hdr.pack_start(Gtk.Label(label="Default skills", xalign=0), False, False, 0)
        self._seat_skill_warn = _badge("", "council-badge-warn")
        self._seat_skill_warn.set_no_show_all(True)
        skills_hdr.pack_start(self._seat_skill_warn, False, False, 0)
        self._seat_form.pack_start(skills_hdr, False, False, 0)

        self._seat_skills_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._seat_form.pack_start(self._seat_skills_box, False, False, 0)

        self._seat_form.pack_start(
            Gtk.Label(label="System prompt / seat mandate", xalign=0), False, False, 0
        )
        sys_scroll, self._f_system_prompt = _make_scrolled_text(
            "", editable=True, min_height=70, accessible_name="Seat system prompt"
        )
        self._seat_form.pack_start(sys_scroll, False, False, 0)

        # Wire live form updates
        for entry in (
            self._f_id,
            self._f_name,
            self._f_access,
            self._f_timeout,
            self._f_ollama_endpoint,
            self._f_ollama_model,
            self._f_api_model,
            self._f_api_base_url,
            self._f_api_key_env,
            self._f_api_key_keyring,
            self._f_cli_command,
        ):
            entry.connect("changed", self._commit_seat_form)
        self._f_kind.connect("changed", self._on_kind_changed)
        self._f_api_provider.connect("changed", self._commit_seat_form)
        self._f_cli_workspace.connect("changed", self._commit_seat_form)
        self._f_cli_skill_delivery.connect("changed", self._commit_seat_form)
        self._f_enabled.connect("toggled", self._commit_seat_form)
        self._f_system_prompt.get_buffer().connect("changed", self._commit_seat_form)

        return paned

    # -- Tab 2: Skills --
    def _build_skills_tab(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        box.pack_start(
            Gtk.Label(label="Skill roots (one directory per line, priority top-to-bottom)", xalign=0),
            False,
            False,
            0,
        )
        roots_scroll, self._f_skill_roots = _make_scrolled_text(
            "\n".join(self._draft.general.skill_roots),
            editable=True,
            min_height=64,
            accessible_name="Skill roots",
        )
        box.pack_start(roots_scroll, False, False, 0)

        rescan_row = Gtk.Box(spacing=8)
        rescan_btn = Gtk.Button(label="Rescan skill roots")
        rescan_btn.connect("clicked", self._on_rescan_skills)
        rescan_row.pack_start(rescan_btn, False, False, 0)
        self._skills_summary_lbl = Gtk.Label(xalign=0)
        _add_class(self._skills_summary_lbl, "council-muted")
        rescan_row.pack_start(self._skills_summary_lbl, True, True, 0)
        box.pack_start(rescan_row, False, False, 0)

        list_scroll = Gtk.ScrolledWindow()
        list_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._skills_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        list_scroll.add(self._skills_list_box)
        box.pack_start(list_scroll, True, True, 0)
        return box

    # -- Tab 3: General --
    def _build_general_tab(self) -> Gtk.Widget:
        grid = Gtk.Grid(column_spacing=12, row_spacing=10, margin=14)
        self._g_format = choice(
            FORMATS, FORMATS.index(self._draft.general.default_format)
        )
        self._g_blind = Gtk.CheckButton(
            label="Enable blind peer review & judging (Seat 1..N) by default"
        )
        self._g_blind.set_active(self._draft.general.blind_review)
        self._g_archive = Gtk.Entry()
        self._g_archive.set_text(self._draft.general.archive_dir)
        self._g_timeout = Gtk.SpinButton.new_with_range(
            MIN_TIMEOUT_SECONDS, MAX_TIMEOUT_SECONDS, 10
        )
        self._g_timeout.set_value(self._draft.general.timeout_seconds)
        self._g_judge = Gtk.ComboBoxText()
        self._g_judge.get_accessible().set_name("Default Aj Pop judge seat")
        self._refresh_judge_combo(self._draft.general.default_judge_seat_id)
        self._g_theme = Gtk.ComboBoxText()
        self._g_theme.get_accessible().set_name("Display theme")
        for name in council_theme.THEMES:
            self._g_theme.append(name, council_theme.THEME_LABELS[name])
        self._g_theme.set_active_id(council_theme.normalize_theme(self._draft.general.theme))

        rows = [
            ("Default format", self._g_format),
            ("Blind review", self._g_blind),
            ("Default Aj Pop (judge)", self._g_judge),
            ("Archive directory", self._g_archive),
            ("Default timeout (s)", self._g_timeout),
            ("Theme (display only)", self._g_theme),
        ]
        for idx, (lbl, widget) in enumerate(rows):
            grid.attach(Gtk.Label(label=lbl, xalign=0), 0, idx, 1, 1)
            grid.attach(widget, 1, idx, 1, 1)
            widget.set_hexpand(True)

        path_lbl = Gtk.Label(
            label=f"Config file: {self._config_path}", xalign=0, selectable=True, wrap=True
        )
        _add_class(path_lbl, "council-muted")
        grid.attach(path_lbl, 0, len(rows), 2, 1)
        return grid

    def _refresh_judge_combo(self, selected_id: str | None = None) -> None:
        if not hasattr(self, "_g_judge"):
            return
        current = selected_id if selected_id is not None else (self._g_judge.get_active_id() or "")
        self._g_judge.remove_all()
        self._g_judge.append("", "None (judge directly)")
        valid_ids = {""}
        for seat in self._draft.seats:
            if not seat.id:
                continue
            valid_ids.add(seat.id)
            suffix = "" if seat.enabled else " · disabled"
            self._g_judge.append(seat.id, f"{seat.name} ({seat.kind}{suffix})")
        self._g_judge.set_active_id(current if current in valid_ids else "")

    def _refresh_seat_list(self) -> None:
        _clear_container(self._seat_listbox)
        for idx, seat in enumerate(self._draft.seats):
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin=6)
            title = seat.name + ("" if seat.enabled else " (disabled)")
            lbl = Gtk.Label(label=title, xalign=0)
            sub = Gtk.Label(label=f"{seat.id} · {seat.kind}", xalign=0)
            _add_class(sub, "council-muted")
            box.pack_start(lbl, False, False, 0)
            box.pack_start(sub, False, False, 0)
            row.add(box)
            self._seat_listbox.add(row)
        self._seat_listbox.show_all()
        self._refresh_judge_combo()
        if 0 <= self._selected_idx < len(self._draft.seats):
            target_row = self._seat_listbox.get_row_at_index(self._selected_idx)
            if target_row is not None:
                self._seat_listbox.select_row(target_row)
                self._load_seat_into_form(self._draft.seats[self._selected_idx])
        else:
            self._seat_form.set_sensitive(False)

    def _on_seat_selected(self, _listbox, row) -> None:
        if row is None:
            return
        idx = row.get_index()
        if 0 <= idx < len(self._draft.seats):
            self._selected_idx = idx
            self._load_seat_into_form(self._draft.seats[idx])

    def _load_seat_into_form(self, seat: SeatConfig) -> None:
        self._loading_seat_form = True
        try:
            self._seat_form.set_sensitive(True)
            self._f_id.set_text(seat.id)
            self._f_name.set_text(seat.name)
            self._f_kind.set_active(SEAT_KINDS.index(seat.kind))
            self._kind_stack.set_visible_child_name(seat.kind)
            self._f_access.set_text(seat.access_label)
            self._f_enabled.set_active(seat.enabled)
            self._f_timeout.set_text(
                "" if seat.timeout_seconds is None else str(seat.timeout_seconds)
            )
            self._f_ollama_endpoint.set_text(seat.endpoint or DEFAULT_OLLAMA_ENDPOINT)
            self._f_ollama_model.set_text(seat.model)
            provider = seat.provider if seat.provider in API_PROVIDERS else API_PROVIDERS[0]
            self._f_api_provider.set_active(API_PROVIDERS.index(provider))
            self._f_api_model.set_text(seat.model)
            self._f_api_base_url.set_text(seat.base_url)
            self._f_api_key_env.set_text(seat.api_key_env)
            self._f_api_key_keyring.set_text(seat.api_key_keyring)
            self._f_cli_command.set_text(shlex.join(seat.command) if seat.command else "")
            wmode = seat.workspace_mode if seat.workspace_mode in WORKSPACE_MODES else "readonly"
            self._f_cli_workspace.set_active(WORKSPACE_MODES.index(wmode))
            sdel = seat.skill_delivery if seat.skill_delivery in SKILL_DELIVERIES else "prompt"
            self._f_cli_skill_delivery.set_active(SKILL_DELIVERIES.index(sdel))
            self._f_system_prompt.get_buffer().set_text(seat.system_prompt)
            self._rebuild_seat_skill_checks(seat)
        finally:
            self._loading_seat_form = False

    def _rebuild_seat_skill_checks(self, seat: SeatConfig) -> None:
        _clear_container(self._seat_skills_box)
        self._skill_checks = {}
        if not self._catalog.skills:
            lbl = Gtk.Label(
                label="No skills discovered yet. Add SKILL.md or .md files under your skill roots.",
                xalign=0,
                wrap=True,
            )
            _add_class(lbl, "council-muted")
            self._seat_skills_box.pack_start(lbl, False, False, 0)
        else:
            for sid, skill in self._catalog.skills.items():
                kib = skill.size_bytes / 1024.0
                cb = Gtk.CheckButton(
                    label=f"{skill.name} ({sid}) · {kib:.1f} KiB"
                )
                cb.set_active(sid in seat.default_skills)
                cb.set_tooltip_text(skill.description or str(skill.path))
                cb.connect("toggled", self._commit_seat_form)
                self._skill_checks[sid] = cb
                self._seat_skills_box.pack_start(cb, False, False, 0)
        self._seat_skills_box.show_all()
        self._update_seat_skill_warning(seat.default_skills)

    def _update_seat_skill_warning(self, skill_ids: list[str]) -> None:
        warn = self._catalog.oversized_warning(skill_ids)
        if warn:
            self._seat_skill_warn.set_text(warn)
            self._seat_skill_warn.show()
        else:
            self._seat_skill_warn.hide()

    def _on_kind_changed(self, *_args) -> None:
        kind = self._f_kind.get_active_text()
        if kind:
            self._kind_stack.set_visible_child_name(kind)
        self._commit_seat_form()

    def _commit_seat_form(self, *_args) -> None:
        if self._loading_seat_form or not (0 <= self._selected_idx < len(self._draft.seats)):
            return
        seat = self._draft.seats[self._selected_idx]
        seat.id = self._f_id.get_text().strip()
        seat.name = self._f_name.get_text().strip()
        seat.kind = self._f_kind.get_active_text() or seat.kind
        seat.access_label = self._f_access.get_text().strip()
        seat.enabled = self._f_enabled.get_active()
        t_raw = self._f_timeout.get_text().strip()
        if not t_raw:
            seat.timeout_seconds = None
        else:
            try:
                seat.timeout_seconds = int(t_raw)
            except ValueError:
                seat.timeout_seconds = -1  # Caught by validate_config on Save

        if seat.kind == "ollama":
            seat.endpoint = self._f_ollama_endpoint.get_text().strip()
            seat.model = self._f_ollama_model.get_text().strip()
        elif seat.kind == "api":
            seat.provider = self._f_api_provider.get_active_text() or "gemini"
            seat.model = self._f_api_model.get_text().strip()
            seat.base_url = self._f_api_base_url.get_text().strip()
            seat.api_key_env = self._f_api_key_env.get_text().strip()
            seat.api_key_keyring = self._f_api_key_keyring.get_text().strip()
        elif seat.kind == "cli":
            cmd_raw = self._f_cli_command.get_text().strip()
            try:
                seat.command = shlex.split(cmd_raw) if cmd_raw else []
            except ValueError:
                seat.command = []
            seat.workspace_mode = self._f_cli_workspace.get_active_text() or "readonly"
            seat.skill_delivery = self._f_cli_skill_delivery.get_active_text() or "prompt"

        seat.default_skills = [
            sid for sid, cb in self._skill_checks.items() if cb.get_active()
        ]
        seat.system_prompt = _textview_text(self._f_system_prompt)
        self._update_seat_skill_warning(seat.default_skills)
        self._refresh_judge_combo()

    def _on_add_seat(self, *_args) -> None:
        base_id = slugify_seat_id("new-seat")
        existing = {s.id for s in self._draft.seats}
        candidate = base_id
        n = 2
        while candidate in existing:
            candidate = f"{base_id}-{n}"
            n += 1
        self._draft.seats.append(
            SeatConfig(
                id=candidate,
                name=f"New Seat {n - 1}" if n > 2 else "New Seat",
                kind="manual",
                access_label="Web · Manual handoff",
                enabled=True,
            )
        )
        self._selected_idx = len(self._draft.seats) - 1
        self._refresh_seat_list()

    def _on_remove_seat(self, *_args) -> None:
        if not (0 <= self._selected_idx < len(self._draft.seats)):
            return
        removed = self._draft.seats.pop(self._selected_idx)
        if self._draft.general.default_judge_seat_id == removed.id:
            self._draft.general.default_judge_seat_id = ""
        self._selected_idx = min(self._selected_idx, len(self._draft.seats) - 1)
        self._refresh_seat_list()

    def _on_rescan_skills(self, *_args) -> None:
        roots = [
            line.strip()
            for line in _textview_text(self._f_skill_roots).splitlines()
            if line.strip()
        ]
        self._draft.general.skill_roots = roots
        self._catalog = discover_skills(roots)
        self._refresh_skills_view()
        if 0 <= self._selected_idx < len(self._draft.seats):
            self._rebuild_seat_skill_checks(self._draft.seats[self._selected_idx])

    def _refresh_skills_view(self) -> None:
        _clear_container(self._skills_list_box)
        dup_map = self._catalog.duplicate_map()
        self._skills_summary_lbl.set_text(
            f"{len(self._catalog.skills)} skill(s) discovered"
            + (
                f" · {len(self._catalog.warnings)} duplicate warning(s)"
                if self._catalog.warnings
                else ""
            )
        )
        if not self._catalog.skills:
            lbl = Gtk.Label(label="No skills found in configured roots.", xalign=0)
            _add_class(lbl, "council-muted")
            self._skills_list_box.pack_start(lbl, False, False, 0)
        for sid, skill in self._catalog.skills.items():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            _add_class(card, "council-card")
            top = Gtk.Box(spacing=8)
            name_lbl = Gtk.Label(label=f"{skill.name} ({sid})", xalign=0)
            _add_class(name_lbl, "council-heading")
            top.pack_start(name_lbl, False, False, 0)
            top.pack_start(
                _badge(f"{skill.size_bytes / 1024.0:.1f} KiB"), False, False, 0
            )
            if sid in dup_map:
                shadowed = ", ".join(str(w.shadowed_path) for w in dup_map[sid])
                dup_badge = _badge("Duplicate ID (first root wins)", "council-badge-warn")
                dup_badge.set_tooltip_text(f"Shadowed: {shadowed}")
                top.pack_start(dup_badge, False, False, 0)
            card.pack_start(top, False, False, 0)
            if skill.description:
                desc = _wrap_label(skill.description)
                card.pack_start(desc, False, False, 0)
            src = _wrap_label(f"Source: {skill.path}", selectable=True)
            _add_class(src, "council-muted")
            card.pack_start(src, False, False, 0)
            if sid in dup_map:
                for w in dup_map[sid]:
                    sh_lbl = _wrap_label(f"Shadowed duplicate: {w.shadowed_path}")
                    _add_class(sh_lbl, "council-muted")
                    card.pack_start(sh_lbl, False, False, 0)
            self._skills_list_box.pack_start(card, False, False, 0)
        self._skills_list_box.show_all()

    def _on_response(self, _dialog, response_id: int) -> None:
        if response_id != Gtk.ResponseType.APPLY:
            self.destroy()
            return
        if self._read_only_reason:
            return
        self._commit_seat_form()
        self._draft.general.default_format = (
            self._g_format.get_active_text() or FORMATS[0]
        )
        self._draft.general.blind_review = self._g_blind.get_active()
        self._draft.general.default_judge_seat_id = self._g_judge.get_active_id() or ""
        self._draft.general.theme = self._g_theme.get_active_id() or "living"
        self._draft.general.archive_dir = self._g_archive.get_text().strip()
        self._draft.general.timeout_seconds = int(self._g_timeout.get_value())
        self._draft.general.skill_roots = [
            line.strip()
            for line in _textview_text(self._f_skill_roots).splitlines()
            if line.strip()
        ]
        try:
            validate_config(self._draft)
            save_config(self._draft, self._config_path)
        except (ConfigError, OSError, ValueError) as exc:
            self._error_label.set_text(str(exc))
            self._error_label.show()
            return

        self._catalog = discover_skills(self._draft.general.skill_roots)
        if self._on_saved is not None:
            self._on_saved(self._draft, self._catalog)
        self.destroy()


# ---------------------------------------------------------------------------
# Post-Verdict CLI Apply Confirmation Modal (Milestone 4)
# ---------------------------------------------------------------------------


def build_apply_confirmation_dialog(
    parent: Gtk.Window,
    session: Session,
    cli_seat: SeatConfig,
    accepted_text: str,
    active_skills: list[str] | None = None,
) -> tuple[Gtk.Dialog, list[str], str]:
    """Create the Milestone 4 confirmation modal with Cancel focused by default."""
    skills = session.skill_catalog.resolve_ids(
        active_skills if active_skills is not None else cli_seat.default_skills
    )
    prompt = build_post_verdict_apply_prompt(
        session, cli_seat, accepted_text, active_skills=active_skills
    )
    argv_preview, _ = build_cli_invocation(
        cli_seat, "<prompt>", skills, write_enabled=True
    )

    dialog = Gtk.Dialog(
        title=f"Apply winning plan with {cli_seat.name}",
        transient_for=parent,
        modal=True,
    )
    dialog.set_default_size(640, 440)
    dialog.set_name("council")
    area = dialog.get_content_area()
    area.set_spacing(10)
    area.set_margin_top(12)
    area.set_margin_bottom(12)
    area.set_margin_start(14)
    area.set_margin_end(14)

    warn = Gtk.Label(
        label=(
            "This action will run a write-enabled CLI agent against your workspace. "
            "Review the directory, command, and handoff prompt carefully before proceeding."
        ),
        xalign=0,
        wrap=True,
    )
    _add_class(warn, "council-banner-warn")
    area.pack_start(warn, False, False, 0)

    meta = Gtk.Grid(column_spacing=10, row_spacing=6)
    meta.attach(Gtk.Label(label="Workspace:", xalign=0), 0, 0, 1, 1)
    ws_lbl = Gtk.Label(label=session.workspace_path, xalign=0, selectable=True, wrap=True)
    meta.attach(ws_lbl, 1, 0, 1, 1)
    meta.attach(Gtk.Label(label="Command:", xalign=0), 0, 1, 1, 1)
    cmd_lbl = Gtk.Label(
        label=shlex.join(argv_preview), xalign=0, selectable=True, wrap=True
    )
    meta.attach(cmd_lbl, 1, 1, 1, 1)
    area.pack_start(meta, False, False, 0)

    area.pack_start(Gtk.Label(label="Handoff prompt summary", xalign=0), False, False, 0)
    prompt_scroll, _ = _make_scrolled_text(prompt, editable=False, min_height=200)
    area.pack_start(prompt_scroll, True, True, 0)

    cancel_btn = dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
    apply_btn = dialog.add_button(
        f"Run {cli_seat.name} (write-enabled)", Gtk.ResponseType.OK
    )
    _add_class(apply_btn, "council-danger")
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    dialog.show_all()
    cancel_btn.grab_focus()
    return dialog, argv_preview, prompt


# ---------------------------------------------------------------------------
# Main Council Window
# ---------------------------------------------------------------------------


class Council(Gtk.Window):
    def __init__(
        self,
        *,
        config_path: Path | None = None,
        archive_dir: Path | None = None,
        runner: RoundRunner | None = None,
    ) -> None:
        super().__init__(title=council_theme.text(None, "window_title"))
        self.set_default_size(840, 720)
        self.set_name("council")

        self._config_path = (
            Path(config_path) if config_path is not None else default_config_path()
        )
        self._archive_dir_override = (
            Path(archive_dir) if archive_dir is not None else None
        )
        self._runner = runner if runner is not None else RoundRunner()

        self.config, self.config_error, _created = load_or_init_config(self._config_path)
        self.skill_catalog = discover_skills(self.config.general.skill_roots)

        self.session: Session | None = None
        self.selections: dict[str, Gtk.Stack] = {}
        self.skill_overrides: dict[str, list[str]] = {}
        self._seat_skill_buttons: dict[str, Gtk.Button] = {}
        self._seat_skill_warns: dict[str, Gtk.Label] = {}
        self._active_round_view_index: int = 1
        self._viewing_verdict: bool = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=14)
        self.add(root)

        # Top navigation bar
        nav = Gtk.Box(spacing=8)
        title_lbl = Gtk.Label(label=self._t("window_title"), xalign=0)
        _add_class(title_lbl, "council-heading")
        _add_class(title_lbl, "council-title")
        nav.pack_start(title_lbl, False, False, 0)
        self._title_lbl = title_lbl

        self._nav_planner = Gtk.Button(label="Planner")
        self._nav_runner = Gtk.Button(label="Session")
        self._nav_runner.set_sensitive(False)
        self._nav_leaderboard = Gtk.Button(label=self._t("nav_leaderboard"))
        self._nav_editor = Gtk.Button(label="Seats & Skills…")

        self._nav_planner.connect("clicked", lambda *_: self._switch_page("planner"))
        self._nav_runner.connect("clicked", lambda *_: self._switch_page("runner"))
        self._nav_leaderboard.connect("clicked", lambda *_: self._open_leaderboard())
        self._nav_editor.connect("clicked", self._open_editor)

        nav.pack_start(self._nav_planner, False, False, 0)
        nav.pack_start(self._nav_runner, False, False, 0)
        nav.pack_start(self._nav_leaderboard, False, False, 0)
        nav.pack_end(self._nav_editor, False, False, 0)
        root.pack_start(nav, False, False, 0)

        self._pages = Gtk.Stack()
        self._pages.set_transition_type(Gtk.StackTransitionType.NONE)
        root.pack_start(self._pages, True, True, 0)

        self._pages.add_named(self._build_planner_page(), "planner")
        self._pages.add_named(self._build_runner_page(), "runner")
        self._pages.add_named(self._build_leaderboard_page(), "leaderboard")

        self.connect("delete-event", self._on_delete_event)
        self.show_all()
        self.change_format()
        self._refresh_config_error_banner()
        self._apply_theme()

    @property
    def theme(self) -> str:
        return council_theme.normalize_theme(self.config.general.theme)

    def _t(self, key: str, **values: object) -> str:
        return council_theme.text(self.theme, key, **values)

    def _alias(self, alias: str) -> str:
        return council_theme.display_alias(self.theme, alias)

    def _apply_theme(self) -> None:
        """Relabel the fixed widgets and set the theme's style class."""
        self.set_title(self._t("window_title"))
        self._title_lbl.set_text(self._t("window_title"))
        self._nav_leaderboard.set_label(self._t("nav_leaderboard"))
        self._brief_lbl.set_text(self._t("brief_label"))
        self._start_btn.set_label(self._t("start"))
        ctx = self.get_style_context()
        for name in council_theme.THEMES:
            ctx.remove_class(f"theme-{name}")
        ctx.add_class(f"theme-{self.theme}")

    def _effective_archive_dir(self) -> Path:
        if self._archive_dir_override is not None:
            return self._archive_dir_override
        return resolve_archive_dir(self.config.general)

    def _switch_page(self, name: str) -> None:
        self._pages.set_visible_child_name(name)

    # ------------------------------------------------------------------
    # Planner page (Milestone 1 + 2 start gate)
    # ------------------------------------------------------------------

    def _build_planner_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=4)
        scroll.add(self.body)

        # Malformed config warning banner (hidden unless config_error)
        self._config_err_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(self._config_err_box, "council-banner-err")
        self._config_err_box.set_no_show_all(True)
        self._config_err_lbl = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self._config_err_box.pack_start(self._config_err_lbl, False, False, 0)
        err_btns = Gtk.Box(spacing=6)
        copy_path_btn = Gtk.Button(label="Copy config path")
        copy_path_btn.connect(
            "clicked", lambda *_: _copy_to_clipboard(self, str(self._config_path))
        )
        reload_btn = Gtk.Button(label="Reload config")
        reload_btn.connect("clicked", lambda *_: self.reload_config())
        err_btns.pack_start(copy_path_btn, False, False, 0)
        err_btns.pack_start(reload_btn, False, False, 0)
        self._config_err_box.pack_start(err_btns, False, False, 0)
        self.body.pack_start(self._config_err_box, False, False, 0)

        # Controls bar: format + blind review
        ctrl_row = Gtk.Box(spacing=12)
        default_idx = (
            FORMATS.index(self.config.general.default_format)
            if self.config.general.default_format in FORMATS
            else 0
        )
        self.mode = choice(FORMATS, default_idx)
        self.mode.connect("changed", self.change_format)
        ctrl_row.pack_start(Gtk.Label(label="Format", xalign=0), False, False, 0)
        ctrl_row.pack_start(self.mode, False, False, 0)

        self.blind_toggle = Gtk.CheckButton(label="Blind peer review & judging")
        self.blind_toggle.set_active(self.config.general.blind_review)
        ctrl_row.pack_start(self.blind_toggle, False, False, 0)
        self.body.pack_start(ctrl_row, False, False, 0)

        # Aj Pop (blind judge) selector
        judge_row = Gtk.Box(spacing=8)
        judge_row.pack_start(Gtk.Label(label="Aj Pop (judge)", xalign=0), False, False, 0)
        self.judge_combo = Gtk.ComboBoxText()
        self.judge_combo.get_accessible().set_name("Aj Pop blind judge seat")
        judge_row.pack_start(self.judge_combo, False, False, 0)
        judge_hint = Gtk.Label(
            label="Scores anonymized answers & recommends a verdict you confirm or override",
            xalign=0,
            wrap=True,
        )
        _add_class(judge_hint, "council-muted")
        judge_row.pack_start(judge_hint, True, True, 0)
        self.body.pack_start(judge_row, False, False, 0)

        # Workspace grounding path (for read-only CLI seats)
        ws_row = Gtk.Box(spacing=8)
        ws_row.pack_start(Gtk.Label(label="Workspace (CLI)", xalign=0), False, False, 0)
        self.workspace_entry = Gtk.Entry()
        self.workspace_entry.set_text(str(Path.cwd()))
        self.workspace_entry.set_hexpand(True)
        ws_row.pack_start(self.workspace_entry, True, True, 0)
        ws_browse = Gtk.Button(label="Browse…")
        ws_browse.connect("clicked", self._browse_workspace)
        ws_row.pack_start(ws_browse, False, False, 0)
        self.body.pack_start(ws_row, False, False, 0)

        # Lineup grid
        self.rows = Gtk.Grid(column_spacing=12, row_spacing=6)
        self.body.pack_start(self.rows, False, False, 0)
        self._rebuild_planner_rows()

        # Shared brief
        self._brief_lbl = Gtk.Label(label=self._t("brief_label"), xalign=0)
        self.body.pack_start(self._brief_lbl, False, False, 0)
        brief_scroll, self.brief = _make_scrolled_text(
            "", editable=True, min_height=88, accessible_name="Shared brief"
        )
        self.brief.get_buffer().connect("changed", lambda *_: self._clear_planner_status())
        self.body.pack_start(brief_scroll, False, False, 0)

        # Action buttons
        action_row = Gtk.Box(spacing=8)
        preview_btn = Gtk.Button(label="Preview session")
        preview_btn.connect("clicked", self.preview)
        start_btn = Gtk.Button(label=self._t("start"))
        self._start_btn = start_btn
        _add_class(start_btn, "council-primary")
        start_btn.connect("clicked", self.start_session)
        action_row.pack_start(preview_btn, False, False, 0)
        action_row.pack_start(start_btn, False, False, 0)
        self.body.pack_start(action_row, False, False, 0)

        # Inline validation / missing keys container
        self._validation_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._validation_box.set_no_show_all(True)
        self.body.pack_start(self._validation_box, False, False, 0)

        # Local preview output
        self.result = Gtk.Label(xalign=0, selectable=True, wrap=True)
        self.body.pack_start(self.result, False, False, 0)
        self.judge_combo.connect("changed", lambda *_: self._clear_planner_status())
        return scroll

    def _refresh_config_error_banner(self) -> None:
        if self.config_error is not None:
            loc = ""
            if self.config_error.line is not None:
                loc = f" (line {self.config_error.line}"
                if self.config_error.col is not None:
                    loc += f", column {self.config_error.col}"
                loc += ")"
            self._config_err_lbl.set_text(
                f"Could not parse {self._config_path}{loc}: {self.config_error}\n"
                "Your file on disk was NOT overwritten. Using read-only fallback seats until fixed."
            )
            self._config_err_box.set_no_show_all(False)
            self._config_err_box.show_all()
            self._config_err_box.set_no_show_all(True)
        else:
            self._config_err_box.hide()

    def reload_config(self) -> None:
        self.config, self.config_error, _created = load_or_init_config(self._config_path)
        self.skill_catalog = discover_skills(self.config.general.skill_roots)
        self.skill_overrides.clear()
        self._rebuild_planner_rows()
        self.change_format()
        self._refresh_config_error_banner()

    def _rebuild_planner_rows(self) -> None:
        _clear_container(self.rows)
        self.selections = {}
        self._seat_skill_buttons = {}
        self._seat_skill_warns = {}

        enabled = self.config.enabled_seats()
        for i, seat in enumerate(enabled):
            name_lbl = Gtk.Label(label=seat.name, xalign=0)
            self.rows.attach(name_lbl, 0, i, 1, 1)

            badge = _badge(_seat_privacy_badge(seat))
            self.rows.attach(badge, 1, i, 1, 1)

            controls = Gtk.Stack()
            for fmt in FORMATS:
                if fmt == "Team competition":
                    widget = choice(
                        ["Sitting out", "Team A", "Team B"],
                        [1, 2, 2][i] if i < 3 else 0,
                    )
                else:
                    widget = Gtk.CheckButton(label="Include")
                    widget.set_active(i < (2 if fmt == "Death match" else 3))
                widget.get_accessible().set_name(f"{seat.name} · {fmt}")
                widget.connect(
                    "changed" if isinstance(widget, Gtk.ComboBoxText) else "toggled",
                    lambda *_: self._clear_planner_status(),
                )
                controls.add_named(widget, fmt)
            self.selections[seat.id] = controls
            self.rows.attach(controls, 2, i, 1, 1)

            # Per-session skill override popover button + oversize warning badge
            skill_cell = Gtk.Box(spacing=6)
            skill_btn = Gtk.Button()
            skill_btn.connect("clicked", self._open_skill_popover, seat)
            self._seat_skill_buttons[seat.id] = skill_btn
            skill_cell.pack_start(skill_btn, False, False, 0)

            warn_lbl = _badge("", "council-badge-warn")
            warn_lbl.set_no_show_all(True)
            self._seat_skill_warns[seat.id] = warn_lbl
            skill_cell.pack_start(warn_lbl, False, False, 0)
            self.rows.attach(skill_cell, 3, i, 1, 1)

            self._update_seat_skill_chip(seat)

        self.rows.show_all()
        for seat in enabled:
            self._update_seat_skill_chip(seat)
        self._rebuild_judge_combo()

    def _rebuild_judge_combo(self) -> None:
        if not hasattr(self, "judge_combo"):
            return
        previous = self.judge_combo.get_active_id()
        preferred = (
            previous
            if previous is not None
            else self.config.general.default_judge_seat_id
        )
        self.judge_combo.remove_all()
        self.judge_combo.append("", "None (judge directly)")
        enabled = self.config.enabled_seats()
        valid_ids = {""}
        for seat in enabled:
            valid_ids.add(seat.id)
            self.judge_combo.append(
                seat.id, f"{seat.name} ({_seat_privacy_badge(seat)})"
            )
        target = preferred if preferred in valid_ids else self.config.general.default_judge_seat_id
        self.judge_combo.set_active_id(target if target in valid_ids else "")

    def _selected_judge_seat(self) -> SeatConfig | None:
        if not hasattr(self, "judge_combo"):
            return None
        seat_id = self.judge_combo.get_active_id() or ""
        if not seat_id:
            return None
        seat = self.config.seat_by_id(seat_id)
        return seat if (seat is not None and seat.enabled) else None

    def _active_skills_for_seat(self, seat: SeatConfig) -> list[str]:
        if seat.id in self.skill_overrides:
            return list(self.skill_overrides[seat.id])
        return list(seat.default_skills)

    def _update_seat_skill_chip(self, seat: SeatConfig) -> None:
        active = self._active_skills_for_seat(seat)
        btn = self._seat_skill_buttons.get(seat.id)
        if btn is not None:
            overridden = seat.id in self.skill_overrides
            suffix = "*" if overridden else ""
            btn.set_label(
                f"Skills ({len(active)}){suffix}" if active else f"Skills{suffix}"
            )
            btn.set_tooltip_text(
                ", ".join(active) if active else "Attach per-session skills"
            )
        warn_lbl = self._seat_skill_warns.get(seat.id)
        if warn_lbl is not None:
            warning = self.skill_catalog.oversized_warning(active)
            if warning:
                warn_lbl.set_text(warning)
                warn_lbl.show()
            else:
                warn_lbl.hide()

    def _open_skill_popover(self, button: Gtk.Button, seat: SeatConfig) -> None:
        pop = Gtk.Popover.new(button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=10)
        pop.add(box)

        hdr = Gtk.Label(label=f"Session skills for {seat.name}", xalign=0)
        _add_class(hdr, "council-heading")
        box.pack_start(hdr, False, False, 0)

        active = set(self._active_skills_for_seat(seat))
        dup_map = self.skill_catalog.duplicate_map()
        checks: dict[str, Gtk.CheckButton] = {}

        if not self.skill_catalog.skills:
            lbl = Gtk.Label(
                label="No skills discovered. Configure skill roots in Seats & Skills.",
                xalign=0,
                wrap=True,
            )
            _add_class(lbl, "council-muted")
            box.pack_start(lbl, False, False, 0)
        else:
            for sid, skill in self.skill_catalog.skills.items():
                row = Gtk.Box(spacing=6)
                cb = Gtk.CheckButton(
                    label=f"{skill.name} ({sid}) · {skill.size_bytes / 1024.0:.1f} KiB"
                )
                cb.set_active(sid in active)
                cb.set_tooltip_text(skill.description or str(skill.path))
                row.pack_start(cb, False, False, 0)
                if sid in dup_map:
                    row.pack_start(_badge("dup", "council-badge-warn"), False, False, 0)
                checks[sid] = cb
                box.pack_start(row, False, False, 0)

        def on_toggle(*_args) -> None:
            chosen = [sid for sid, cb in checks.items() if cb.get_active()]
            if chosen == list(seat.default_skills):
                self.skill_overrides.pop(seat.id, None)
            else:
                self.skill_overrides[seat.id] = chosen
            self._update_seat_skill_chip(seat)
            self._clear_planner_status()

        for cb in checks.values():
            cb.connect("toggled", on_toggle)

        reset_btn = Gtk.Button(label="Reset to seat defaults")
        def on_reset(*_args) -> None:
            self.skill_overrides.pop(seat.id, None)
            for sid, cb in checks.items():
                cb.set_active(sid in seat.default_skills)
            self._update_seat_skill_chip(seat)
        reset_btn.connect("clicked", on_reset)
        box.pack_start(reset_btn, False, False, 0)

        pop.show_all()
        pop.popup()

    def _browse_workspace(self, *_args) -> None:
        dlg = Gtk.FileChooserDialog(
            title="Select workspace directory",
            transient_for=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button("Select", Gtk.ResponseType.OK)
        current = Path(self.workspace_entry.get_text().strip()).expanduser()
        if current.is_dir():
            dlg.set_current_folder(str(current))
        if dlg.run() == Gtk.ResponseType.OK:
            chosen = dlg.get_filename()
            if chosen:
                self.workspace_entry.set_text(chosen)
        dlg.destroy()

    def _clear_planner_status(self) -> None:
        self.result.set_text("")
        _clear_container(self._validation_box)
        self._validation_box.hide()

    def change_format(self, *_args) -> None:
        fmt = self.mode.get_active_text()
        if not fmt:
            return
        for stack in self.selections.values():
            stack.set_visible_child_name(fmt)
        self._clear_planner_status()

    def _selected_lineup(self) -> list[tuple[SeatConfig, str | None]]:
        fmt = self.mode.get_active_text() or FORMATS[0]
        selected: list[tuple[SeatConfig, str | None]] = []
        for seat in self.config.enabled_seats():
            stack = self.selections.get(seat.id)
            if stack is None:
                continue
            widget = stack.get_visible_child()
            if fmt == "Team competition":
                team = widget.get_active_text()
                if team in ("Team A", "Team B"):
                    selected.append((seat, team))
            else:
                if widget.get_active():
                    selected.append((seat, None))
        return selected

    def preview(self, *_args) -> None:
        """Local preview with zero network/CLI/secret calls."""
        self._clear_planner_status()
        brief = _textview_text(self.brief).strip()
        fmt = self.mode.get_active_text() or FORMATS[0]
        selected = self._selected_lineup()

        if not brief:
            self.result.set_text("Enter a shared brief.")
            self.brief.grab_focus()
            return

        if fmt == "Team competition":
            team_a = [s for s, t in selected if t == "Team A"]
            team_b = [s for s, t in selected if t == "Team B"]
            if not team_a or not team_b:
                self.result.set_text("Assign at least one participant to each team.")
                return
            lineup_lines = [
                f"Team A · {', '.join(self._format_preview_seat(s) for s in team_a)}",
                f"Team B · {', '.join(self._format_preview_seat(s) for s in team_b)}",
            ]
            lineup = "\n".join(lineup_lines)
        else:
            seats = [s for s, _ in selected]
            if len(seats) < 2 or (fmt == "Death match" and len(seats) != 2):
                self.result.set_text(
                    "Choose exactly two duelists."
                    if fmt == "Death match"
                    else "Choose at least two participants."
                )
                return
            sep = " vs. " if fmt == "Death match" else " · "
            lineup = sep.join(self._format_preview_seat(s) for s in seats)

        blind_note = "Blind review: ON (Seat 1..N)" if self.blind_toggle.get_active() else "Blind review: OFF"
        judge_seat = self._selected_judge_seat()
        judge_note = (
            f"\nAj Pop (blind judge): {self._format_preview_seat(judge_seat)}"
            if judge_seat is not None
            else "\nAj Pop (judge): You (direct verdict)"
        )
        stages = " → ".join(ROUNDS[fmt])
        self.result.set_text(
            f"{fmt} ({blind_note})\n{lineup}{judge_note}\n\n{brief}\n\n{stages}"
        )

    def _format_preview_seat(self, seat: SeatConfig) -> str:
        skills = self._active_skills_for_seat(seat)
        if skills:
            return f"{seat.name} [{', '.join(skills)}]"
        return seat.name

    def start_session(self, *_args) -> None:
        """Validate preflight gate and begin Round 1."""
        self._clear_planner_status()
        brief = _textview_text(self.brief).strip()
        fmt = self.mode.get_active_text() or FORMATS[0]
        selected = self._selected_lineup()
        workspace_path = self.workspace_entry.get_text().strip()
        judge_seat = self._selected_judge_seat()

        validation = validate_session_start(
            fmt, brief, selected, workspace_path, judge_seat=judge_seat
        )
        if not validation.ok:
            self._show_validation_errors(validation)
            if not brief:
                self.brief.grab_focus()
            return

        self.session = create_session(
            format_name=fmt,
            brief=brief,
            selected_seats=selected,
            general=self.config.general,
            skill_catalog=self.skill_catalog,
            skill_overrides=self.skill_overrides,
            judge_seat=judge_seat,
            workspace_path=workspace_path,
            blind_review=self.blind_toggle.get_active(),
        )
        self._viewing_verdict = False
        prepare_round(self.session, 1)
        self._active_round_view_index = 1
        self._nav_runner.set_sensitive(True)
        self._switch_page("runner")
        self._render_runner()
        self._launch_current_round_workers()

    def _show_validation_errors(self, validation) -> None:
        _clear_container(self._validation_box)
        for msg in validation.errors:
            lbl = Gtk.Label(label=msg, xalign=0, wrap=True)
            _add_class(lbl, "council-banner-err")
            self._validation_box.pack_start(lbl, False, False, 0)

        for seat_id, res in validation.missing_keys.items():
            seat = self.config.seat_by_id(seat_id)
            seat_name = seat.name if seat else seat_id
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            _add_class(card, "council-banner-warn")
            hdr = Gtk.Box(spacing=8)
            hdr.pack_start(_badge("Missing key", "council-badge-warn"), False, False, 0)
            hdr.pack_start(
                Gtk.Label(label=f"{seat_name}: configure API key or uncheck seat.", xalign=0),
                False,
                False,
                0,
            )
            card.pack_start(hdr, False, False, 0)
            for hint in res.setup_hints:
                hrow = Gtk.Box(spacing=6)
                hlbl = Gtk.Label(label=hint, xalign=0, selectable=True, wrap=True)
                copy_btn = Gtk.Button(label="Copy")
                copy_btn.connect("clicked", lambda _b, text=hint: _copy_to_clipboard(self, text))
                hrow.pack_start(hlbl, True, True, 0)
                hrow.pack_start(copy_btn, False, False, 0)
                card.pack_start(hrow, False, False, 0)
            self._validation_box.pack_start(card, False, False, 0)

        self._validation_box.set_no_show_all(False)
        self._validation_box.show_all()
        self._validation_box.set_no_show_all(True)

    def _open_editor(self, *_args) -> None:
        reason = str(self.config_error) if self.config_error is not None else None

        def on_saved(new_cfg: CouncilConfig, new_catalog: SkillCatalog) -> None:
            self.config = new_cfg
            self.skill_catalog = new_catalog
            self.config_error = None
            self.skill_overrides.clear()
            self._rebuild_planner_rows()
            self.change_format()
            self._refresh_config_error_banner()
            self._apply_theme()
            if self.session is not None:
                self._render_runner()

        SeatsSkillsDialog(
            self,
            self.config,
            self.skill_catalog,
            self._config_path,
            read_only_reason=reason,
            on_saved=on_saved,
        )

    # ------------------------------------------------------------------
    # Step-Gated Round Runner & Blind Verdict/Reveal (Milestone 2 & 4)
    # ------------------------------------------------------------------

    def _build_runner_page(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=4)

        self._runner_header = Gtk.Box(spacing=8)
        outer.pack_start(self._runner_header, False, False, 0)

        self._round_tabs = Gtk.Box(spacing=6)
        outer.pack_start(self._round_tabs, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._runner_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(self._runner_content)
        outer.pack_start(scroll, True, True, 0)

        self._runner_footer = Gtk.Box(spacing=8)
        outer.pack_start(self._runner_footer, False, False, 0)
        return outer

    def _launch_current_round_workers(self, *, only_alias: str | None = None) -> None:
        if self.session is None:
            return

        def on_update(_round_idx: int, _alias: str) -> None:
            GLib.idle_add(self._render_runner)

        self._runner.start_round_workers(
            self.session, on_update, only_alias=only_alias
        )

    def _launch_judge_worker(self) -> None:
        if self.session is None or self.session.judge is None:
            return

        def on_update() -> None:
            GLib.idle_add(self._render_runner)

        self._runner.start_judge_worker(self.session, on_update)

    def _render_runner(self) -> bool:
        if self.session is None:
            return False
        session = self.session

        # Header
        _clear_container(self._runner_header)
        title = Gtk.Label(
            label=f"{session.format_name} · {session.session_id}", xalign=0
        )
        _add_class(title, "council-heading")
        self._runner_header.pack_start(title, False, False, 0)

        if session.blind_review and not session.revealed:
            self._runner_header.pack_start(
                _badge("Blind Lock Active", "council-badge-blind"), False, False, 0
            )
        elif session.revealed:
            self._runner_header.pack_start(
                _badge("Identities Revealed", "council-badge"), False, False, 0
            )

        if not session.revealed:
            abort_btn = Gtk.Button(label=self._t("abort_save"))
            _add_class(abort_btn, "council-danger")
            abort_btn.connect("clicked", lambda *_: self._abort_and_save_session())
            self._runner_header.pack_end(abort_btn, False, False, 0)
        else:
            new_btn = Gtk.Button(label=self._t("new_session"))
            new_btn.connect("clicked", lambda *_: self._switch_page("planner"))
            self._runner_header.pack_end(new_btn, False, False, 0)
        self._runner_header.show_all()

        # Round navigation pills
        _clear_container(self._round_tabs)
        for rnd in session.rounds:
            btn = Gtk.Button(
                label=self._t(
                    "round_tab",
                    n=rnd.round_index,
                    stage=rnd.stage_name,
                    house=council_theme.house_for(session.format_name, rnd.round_index),
                )
            )
            if not self._viewing_verdict and self._active_round_view_index == rnd.round_index:
                _add_class(btn, "council-primary")
            btn.connect(
                "clicked",
                lambda _b, r=rnd.round_index: self._show_round_view(r),
            )
            self._round_tabs.pack_start(btn, False, False, 0)

        if self._viewing_verdict or session.revealed:
            vbtn = Gtk.Button(
                label="Verdict & Reveal" if session.revealed else "Blind Verdict"
            )
            if self._viewing_verdict:
                _add_class(vbtn, "council-primary")
            vbtn.connect("clicked", lambda *_: self._show_verdict_view())
            self._round_tabs.pack_start(vbtn, False, False, 0)
        self._round_tabs.show_all()

        # Body & footer
        _clear_container(self._runner_content)
        _clear_container(self._runner_footer)

        if self._viewing_verdict:
            self._render_verdict_screen()
        else:
            self._render_round_screen(self._active_round_view_index)

        self._runner_content.show_all()
        self._runner_footer.show_all()
        return False

    def _show_round_view(self, round_index: int) -> None:
        self._viewing_verdict = False
        self._active_round_view_index = round_index
        self._render_runner()

    def _show_verdict_view(self) -> None:
        self._viewing_verdict = True
        self._render_runner()

    def _render_round_screen(self, round_index: int) -> None:
        assert self.session is not None
        session = self.session
        rnd = session.round_by_index(round_index)
        if rnd is None:
            return
        is_current = rnd is session.current_round() and not rnd.frozen

        if is_current:
            gate = evaluate_round_gate(session)
            if gate.warning:
                wb = Gtk.Label(label=gate.warning, xalign=0, wrap=True)
                _add_class(wb, "council-banner-warn")
                self._runner_content.pack_start(wb, False, False, 0)

        for alias in sorted(rnd.entries.keys()):
            entry = rnd.entries[alias]
            participant = session.participant_by_alias(alias)
            if participant.seat.kind == "manual":
                card = self._build_manual_card(session, rnd, participant, entry, is_current)
            else:
                card = self._build_automated_card(session, rnd, participant, entry, is_current)
            self._runner_content.pack_start(card, False, False, 0)

        # Footer controls for current round
        if not is_current:
            return
        gate = evaluate_round_gate(session)

        if gate.next_action == "next_round":
            next_idx = rnd.round_index + 1
            if session.format_name == "Cooperation" and rnd.round_index == 2:
                # Chair selector (strictly anonymized aliases while blind)
                surviving_aliases = [
                    a for a, e in rnd.entries.items() if e.status == "done"
                ]
                default_chair = default_chair_alias(session)
                active_i = (
                    surviving_aliases.index(default_chair)
                    if default_chair in surviving_aliases
                    else 0
                )
                chair_combo = choice(surviving_aliases, active_i)
                self._runner_footer.pack_start(
                    Gtk.Label(label="Synthesis Chair:", xalign=0), False, False, 0
                )
                self._runner_footer.pack_start(chair_combo, False, False, 0)

                adv_btn = Gtk.Button(
                    label=self._t(
                        "advance_synthesis",
                        house=council_theme.house_for(session.format_name, 3),
                    )
                )
                _add_class(adv_btn, "council-primary")
                adv_btn.connect(
                    "clicked",
                    lambda *_: self._advance_to_next_round(
                        chair_alias=chair_combo.get_active_text()
                    ),
                )
                self._runner_footer.pack_start(adv_btn, False, False, 0)

                skip_r3 = Gtk.Button(label="Judge directly → Verdict")
                skip_r3.connect("clicked", lambda *_: self._proceed_to_verdict())
                self._runner_footer.pack_start(skip_r3, False, False, 0)
            else:
                label = self._t(
                    "advance_degraded" if gate.degraded else "advance",
                    n=next_idx,
                    house=council_theme.house_for(session.format_name, next_idx),
                )
                adv_btn = Gtk.Button(label=label)
                _add_class(adv_btn, "council-primary")
                adv_btn.connect("clicked", lambda *_: self._advance_to_next_round())
                self._runner_footer.pack_start(adv_btn, False, False, 0)
        elif gate.next_action == "verdict":
            vbtn = Gtk.Button(
                label=self._t(
                    "proceed_blind_verdict" if session.blind_review else "proceed_verdict"
                )
            )
            _add_class(vbtn, "council-primary")
            vbtn.connect("clicked", lambda *_: self._proceed_to_verdict())
            self._runner_footer.pack_start(vbtn, False, False, 0)
        elif gate.next_action == "fallback_verdict":
            vbtn = Gtk.Button(label=self._t("proceed_fallback"))
            vbtn.connect("clicked", lambda *_: self._proceed_to_verdict())
            self._runner_footer.pack_start(vbtn, False, False, 0)
        else:
            wait_lbl = Gtk.Label(
                label=self._t("waiting"),
                xalign=0,
            )
            _add_class(wait_lbl, "council-muted")
            self._runner_footer.pack_start(wait_lbl, False, False, 0)

    def _build_automated_card(
        self,
        session: Session,
        _rnd,
        participant,
        entry: RoundEntry,
        is_current: bool,
    ) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(card, "council-card")

        hdr = Gtk.Box(spacing=8)
        # Blind-lock invariant: automated cards NEVER show real seat/model/provider until reveal.
        if session.blind_review and not session.revealed:
            display_title = self._alias(entry.alias)
        else:
            model_part = f" · {participant.seat.model}" if participant.seat.model else ""
            display_title = f"{self._alias(entry.alias)} ({participant.seat.name}{model_part})"

        title_lbl = Gtk.Label(label=display_title, xalign=0)
        _add_class(title_lbl, "council-heading")
        hdr.pack_start(title_lbl, False, False, 0)

        house = council_theme.house_for(session.format_name, _rnd.round_index)
        if entry.status in ("pending", "running", "done", "error", "skipped"):
            status_text = self._t(f"status_{entry.status}", house=house)
            if entry.status == "done" and entry.duration_ms:
                status_text += f" ({entry.duration_ms / 1000.0:.1f}s)"
        else:
            status_text = entry.status
        status_cls = (
            "council-badge-warn"
            if entry.status in ("error", "skipped")
            else "council-badge"
        )
        hdr.pack_start(_badge(status_text, status_cls), False, False, 0)

        if is_current and entry.status in ("error", "skipped"):
            retry_btn = Gtk.Button(label=self._t("retry"))
            retry_btn.connect("clicked", lambda _b, a=entry.alias: self._retry_seat(a))
            hdr.pack_end(retry_btn, False, False, 0)
        if is_current and entry.status == "error":
            skip_btn = Gtk.Button(label=self._t("skip_seat"))
            skip_btn.connect("clicked", lambda _b, a=entry.alias: self._skip_seat(a))
            hdr.pack_end(skip_btn, False, False, 0)
        card.pack_start(hdr, False, False, 0)

        if entry.status == "error" and entry.error:
            err_lbl = Gtk.Label(label=entry.error, xalign=0, wrap=True, selectable=True)
            _add_class(err_lbl, "council-banner-err")
            card.pack_start(err_lbl, False, False, 0)
        elif entry.status == "done":
            scroll, _ = _make_scrolled_text(entry.response, editable=False, min_height=110)
            card.pack_start(scroll, False, False, 0)
        return card

    def _build_manual_card(
        self,
        session: Session,
        _rnd,
        participant,
        entry: RoundEntry,
        is_current: bool,
    ) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(card, "council-card")

        hdr = Gtk.Box(spacing=8)
        alias_lbl = Gtk.Label(label=self._alias(entry.alias), xalign=0)
        _add_class(alias_lbl, "council-heading")
        hdr.pack_start(alias_lbl, False, False, 0)

        # Manual handoff usability exception during active rounds only.
        target_badge = _badge(f"Handoff target: {participant.seat.name} (Web)")
        hdr.pack_start(target_badge, False, False, 0)

        house = council_theme.house_for(session.format_name, _rnd.round_index)
        status_text = {
            "awaiting_manual": self._t("status_awaiting"),
            "done": self._t("status_done", house=house),
            "skipped": self._t("status_skipped"),
        }.get(entry.status, entry.status)
        hdr.pack_start(
            _badge(
                status_text,
                "council-badge-warn" if entry.status == "skipped" else "council-badge",
            ),
            False,
            False,
            0,
        )
        card.pack_start(hdr, False, False, 0)

        # Copy prompt bar + expandable prompt preview
        prompt_bar = Gtk.Box(spacing=8)
        copy_btn = Gtk.Button(label="Copy prompt")
        copied_lbl = Gtk.Label(label="", xalign=0)
        _add_class(copied_lbl, "council-muted")

        def on_copy(_btn, text=entry.prompt, lbl=copied_lbl) -> None:
            _copy_to_clipboard(self, text)
            lbl.set_text("Copied exact round prompt to clipboard.")

        copy_btn.connect("clicked", on_copy)
        prompt_bar.pack_start(copy_btn, False, False, 0)
        prompt_bar.pack_start(copied_lbl, False, False, 0)
        card.pack_start(prompt_bar, False, False, 0)

        exp = Gtk.Expander(label="Inspect round prompt")
        p_scroll, _ = _make_scrolled_text(entry.prompt, editable=False, min_height=100)
        exp.add(p_scroll)
        card.pack_start(exp, False, False, 0)

        if is_current and entry.status == "awaiting_manual":
            resp_scroll, resp_view = _make_scrolled_text(
                entry.response,
                editable=True,
                min_height=100,
                accessible_name=f"Paste response for {entry.alias}",
            )
            card.pack_start(resp_scroll, False, False, 0)
            btns = Gtk.Box(spacing=8)
            submit_btn = Gtk.Button(label="Submit response")
            _add_class(submit_btn, "council-primary")
            submit_btn.connect(
                "clicked",
                lambda _b, a=entry.alias, v=resp_view: self._submit_manual(a, v),
            )
            skip_btn = Gtk.Button(label=self._t("skip_seat_round"))
            skip_btn.connect("clicked", lambda _b, a=entry.alias: self._skip_seat(a))
            btns.pack_start(submit_btn, False, False, 0)
            btns.pack_start(skip_btn, False, False, 0)
            card.pack_start(btns, False, False, 0)
        elif entry.status == "done":
            resp_scroll, _ = _make_scrolled_text(
                entry.response, editable=False, min_height=100
            )
            card.pack_start(resp_scroll, False, False, 0)
            if is_current:
                edit_btn = Gtk.Button(label="Edit response")
                edit_btn.connect("clicked", lambda _b, a=entry.alias: self._retry_seat(a))
                card.pack_start(edit_btn, False, False, 0)
        elif entry.status == "skipped" and is_current:
            retry_btn = Gtk.Button(label="Restore manual seat")
            retry_btn.connect("clicked", lambda _b, a=entry.alias: self._retry_seat(a))
            card.pack_start(retry_btn, False, False, 0)

        return card

    def _submit_manual(self, alias: str, view: Gtk.TextView) -> None:
        if self.session is None:
            return
        text = _textview_text(view).strip()
        if not text:
            return
        submit_manual_response(self.session, alias, text)
        self._render_runner()

    def _skip_seat(self, alias: str) -> None:
        if self.session is None:
            return
        skip_seat_in_round(self.session, alias)
        self._render_runner()

    def _retry_seat(self, alias: str) -> None:
        if self.session is None:
            return
        reset_seat_for_retry(self.session, alias)
        self._render_runner()
        self._launch_current_round_workers(only_alias=alias)

    def _advance_to_next_round(self, *, chair_alias: str | None = None) -> None:
        if self.session is None:
            return
        cur = self.session.current_round()
        if cur is None:
            return
        next_idx = cur.round_index + 1
        prepare_round(self.session, next_idx, chair_alias=chair_alias)
        self._active_round_view_index = next_idx
        self._viewing_verdict = False
        self._render_runner()
        self._launch_current_round_workers()

    def _proceed_to_verdict(self) -> None:
        if self.session is None:
            return
        if self.session.rounds:
            self.session.rounds[-1].frozen = True
        if self.session.judge is not None and not self.session.judge.prompt:
            prepare_judge(self.session)
            self._launch_judge_worker()
        self._viewing_verdict = True
        self._render_runner()

    # -- Verdict & One-Way Reveal + Milestone 4 Apply Handoff --

    def _render_verdict_screen(self) -> None:
        assert self.session is not None
        session = self.session

        # Order candidates strictly by blind alias (hiding all real/manual names before reveal!)
        ordered_participants = sorted(session.participants, key=lambda p: p.alias)

        if session.format_name == "Death match" and len(ordered_participants) == 2:
            # Side-by-side anonymized Opening + Rebuttal threads for Death match
            side_by_side = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL, spacing=10, homogeneous=True
            )
            for p in ordered_participants:
                col = self._build_verdict_candidate_card(session, p)
                side_by_side.pack_start(col, True, True, 0)
            self._runner_content.pack_start(side_by_side, False, False, 0)
        else:
            for p in ordered_participants:
                card = self._build_verdict_candidate_card(session, p)
                self._runner_content.pack_start(card, False, False, 0)

        if session.judge is not None:
            self._render_aj_pop_card(session)

        if not session.revealed:
            self._render_verdict_form(session, ordered_participants)
        else:
            self._render_reveal_panel(session)

    def _format_judge_recommendation(self, judge: JudgeState) -> str:
        rec = judge.recommendation
        if not rec.has_recommendation:
            return "No structured verdict line parsed — review ruling below"
        parts = [str(rec.kind)]
        if rec.winner_aliases:
            parts.append(", ".join(rec.winner_aliases))
        if rec.winner_team:
            parts.append(rec.winner_team)
        text = " · ".join(parts)
        if rec.summary:
            text += f" — {rec.summary}"
        return text

    def _render_aj_pop_card(self, session: Session) -> None:
        judge = session.judge
        if judge is None:
            return
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(card, "council-card")

        top = Gtk.Box(spacing=8)
        model_s = f" · {judge.seat.model}" if judge.seat.model else ""
        hdr = Gtk.Label(
            label=f"Aj Pop (Blind Judge) · {judge.seat.name}{model_s}",
            xalign=0,
            wrap=True,
        )
        _add_class(hdr, "council-heading")
        top.pack_start(hdr, False, False, 0)

        status_badges = {
            "pending": ("Queued", "council-badge"),
            "running": ("Deliberating…", "council-badge"),
            "awaiting_manual": ("Manual ruling needed", "council-badge-warn"),
            "done": (
                f"Ruling ready ({judge.duration_ms / 1000.0:.1f}s)"
                if judge.duration_ms
                else "Ruling ready",
                "council-badge-ok",
            ),
            "error": ("Error", "council-badge-err"),
            "skipped": ("Skipped", "council-badge-warn"),
        }
        badge_txt, badge_cls = status_badges.get(judge.status, (judge.status, "council-badge"))
        top.pack_start(_badge(badge_txt, badge_cls), False, False, 0)
        card.pack_start(top, False, False, 0)

        if judge.status == "running":
            row = Gtk.Box(spacing=8)
            lbl = Gtk.Label(
                label="Aj Pop is scoring the anonymized transcripts… You can wait or skip to judge directly.",
                xalign=0,
                wrap=True,
            )
            _add_class(lbl, "council-muted")
            row.pack_start(lbl, True, True, 0)
            if not session.revealed:
                skip_btn = Gtk.Button(label="Skip Aj Pop")
                skip_btn.connect("clicked", lambda *_: self._on_skip_judge())
                row.pack_start(skip_btn, False, False, 0)
            card.pack_start(row, False, False, 0)
        elif judge.status == "awaiting_manual" and not session.revealed:
            btn_row = Gtk.Box(spacing=8)
            copy_btn = Gtk.Button(label="Copy Aj Pop prompt")
            copy_btn.connect(
                "clicked",
                lambda *_: _copy_to_clipboard(self, judge.prompt),
            )
            btn_row.pack_start(copy_btn, False, False, 0)
            skip_btn = Gtk.Button(label="Skip Aj Pop")
            skip_btn.connect("clicked", lambda *_: self._on_skip_judge())
            btn_row.pack_start(skip_btn, False, False, 0)
            card.pack_start(btn_row, False, False, 0)

            paste_scroll, paste_view = _make_scrolled_text(
                "", editable=True, min_height=100, accessible_name="Aj Pop ruling response"
            )
            card.pack_start(paste_scroll, False, False, 0)

            err_lbl = Gtk.Label(xalign=0, wrap=True)
            _add_class(err_lbl, "council-banner-err")
            err_lbl.set_no_show_all(True)
            card.pack_start(err_lbl, False, False, 0)

            submit_btn = Gtk.Button(label="Submit Aj Pop ruling")
            _add_class(submit_btn, "council-primary")

            def on_submit_manual(*_args) -> None:
                try:
                    submit_manual_judge_response(session, _textview_text(paste_view))
                except (ValueError, RuntimeError) as exc:
                    err_lbl.set_text(str(exc))
                    err_lbl.show()
                    return
                self._render_runner()

            submit_btn.connect("clicked", on_submit_manual)
            card.pack_start(submit_btn, False, False, 0)
        elif judge.status == "error":
            err_lbl = Gtk.Label(label=f"Aj Pop error: {judge.error or 'unknown error'}", xalign=0, wrap=True)
            _add_class(err_lbl, "council-banner-err")
            card.pack_start(err_lbl, False, False, 0)
            if not session.revealed:
                act = Gtk.Box(spacing=8)
                retry_btn = Gtk.Button(label="Retry Aj Pop")
                retry_btn.connect("clicked", lambda *_: self._on_retry_judge())
                skip_btn = Gtk.Button(label="Skip Aj Pop")
                skip_btn.connect("clicked", lambda *_: self._on_skip_judge())
                act.pack_start(retry_btn, False, False, 0)
                act.pack_start(skip_btn, False, False, 0)
                card.pack_start(act, False, False, 0)
        elif judge.status == "skipped":
            row = Gtk.Box(spacing=8)
            lbl = Gtk.Label(
                label="Aj Pop skipped for this session — cast your verdict directly below.",
                xalign=0,
                wrap=True,
            )
            _add_class(lbl, "council-muted")
            row.pack_start(lbl, True, True, 0)
            if not session.revealed:
                run_btn = Gtk.Button(label="Run Aj Pop")
                run_btn.connect("clicked", lambda *_: self._on_retry_judge())
                row.pack_start(run_btn, False, False, 0)
            card.pack_start(row, False, False, 0)
        elif judge.status == "done":
            rec_lbl = Gtk.Label(
                label=f"Aj Pop recommends: {self._format_judge_recommendation(judge)}",
                xalign=0,
                wrap=True,
                selectable=True,
            )
            _add_class(
                rec_lbl,
                "council-banner-ok" if judge.recommendation.has_recommendation else "council-muted",
            )
            card.pack_start(rec_lbl, False, False, 0)
            scroll, _ = _make_scrolled_text(judge.response, editable=False, min_height=150)
            card.pack_start(scroll, False, False, 0)

        self._runner_content.pack_start(card, False, False, 0)

    def _on_skip_judge(self) -> None:
        if self.session is None or self.session.judge is None:
            return
        self._runner.cancel_all()
        skip_judge(self.session)
        self._render_runner()

    def _on_retry_judge(self) -> None:
        if self.session is None or self.session.judge is None:
            return
        reset_judge_for_retry(self.session)
        self._launch_judge_worker()
        self._render_runner()

    def _build_verdict_candidate_card(self, session: Session, participant) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(card, "council-card")

        if session.blind_review and not session.revealed:
            title = self._alias(participant.alias)
        else:
            model_s = f" · {participant.seat.model}" if participant.seat.model else ""
            skills_s = (
                f" · [{', '.join(participant.active_skills)}]"
                if participant.active_skills
                else ""
            )
            title = f"{self._alias(participant.alias)} → {participant.seat.name}{model_s}{skills_s}"

        hdr = Gtk.Label(label=title, xalign=0, wrap=True)
        _add_class(hdr, "council-heading")
        card.pack_start(hdr, False, False, 0)

        for rnd in session.rounds:
            entry = rnd.entries.get(participant.alias)
            if entry is None:
                continue
            r_lbl = Gtk.Label(
                label=self._t(
                    "round_heading",
                    n=rnd.round_index,
                    stage=rnd.stage_name,
                    house=council_theme.house_for(session.format_name, rnd.round_index),
                ),
                xalign=0,
            )
            _add_class(r_lbl, "council-muted")
            card.pack_start(r_lbl, False, False, 0)
            text = (
                entry.response
                if entry.status == "done"
                else f"({entry.status}: {entry.error or ''})".strip()
            )
            scroll, _ = _make_scrolled_text(text, editable=False, min_height=110)
            card.pack_start(scroll, False, False, 0)

        return card

    def _render_verdict_form(self, session: Session, ordered_participants) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        _add_class(box, "council-card")

        has_aj_pop_rec = (
            session.judge is not None
            and session.judge.status == "done"
            and session.judge.recommendation.has_recommendation
        )
        if has_aj_pop_rec:
            hdr_text = (
                "Confirm or Override Aj Pop's Verdict (identities unlock after casting verdict)"
                if session.blind_review
                else "Confirm or Override Aj Pop's Verdict"
            )
        else:
            hdr_text = (
                "Record Verdict (identities unlock after casting verdict)"
                if session.blind_review
                else "Record Verdict"
            )
        hdr = Gtk.Label(label=hdr_text, xalign=0, wrap=True)
        _add_class(hdr, "council-heading")
        box.pack_start(hdr, False, False, 0)

        kind_options = [
            ("winner_seat", "Winner seat"),
            ("tie", "Tie"),
            ("consensus", "Consensus"),
        ]
        if session.format_name == "Team competition":
            kind_options.insert(0, ("winner_team", "Winner team"))

        kind_combo = choice([lbl for _, lbl in kind_options], 0)
        kind_row = Gtk.Box(spacing=8)
        kind_row.pack_start(Gtk.Label(label="Verdict type", xalign=0), False, False, 0)
        kind_row.pack_start(kind_combo, False, False, 0)
        box.pack_start(kind_row, False, False, 0)

        # Winner selection widgets
        seat_checks_box = Gtk.Box(spacing=10)
        seat_checks: dict[str, Gtk.CheckButton] = {}
        for p in ordered_participants:
            cb = Gtk.CheckButton(label=p.alias)
            seat_checks[p.alias] = cb
            seat_checks_box.pack_start(cb, False, False, 0)
        box.pack_start(seat_checks_box, False, False, 0)

        team_combo = choice(["Team A", "Team B"], 0)
        team_row = Gtk.Box(spacing=8)
        team_row.pack_start(Gtk.Label(label="Winning team", xalign=0), False, False, 0)
        team_row.pack_start(team_combo, False, False, 0)
        box.pack_start(team_row, False, False, 0)

        def sync_verdict_controls(*_args) -> None:
            idx = kind_combo.get_active()
            kind = kind_options[idx][0] if 0 <= idx < len(kind_options) else "winner_seat"
            seat_checks_box.set_visible(kind in ("winner_seat", "tie"))
            team_row.set_visible(kind == "winner_team")

        def apply_aj_pop_recommendation(*_args) -> None:
            if not has_aj_pop_rec or session.judge is None:
                return
            rec = session.judge.recommendation
            for idx, (opt_kind, _) in enumerate(kind_options):
                if opt_kind == rec.kind:
                    kind_combo.set_active(idx)
                    break
            for alias, cb in seat_checks.items():
                cb.set_active(alias in rec.winner_aliases)
            if rec.winner_team in ("Team A", "Team B"):
                team_combo.set_active(0 if rec.winner_team == "Team A" else 1)
            if rec.summary and not _textview_text(notes_view).strip():
                notes_view.get_buffer().set_text(f"Aj Pop: {rec.summary}")
            sync_verdict_controls()

        kind_combo.connect("changed", sync_verdict_controls)

        box.pack_start(Gtk.Label(label="Verdict notes", xalign=0), False, False, 0)
        notes_scroll, notes_view = _make_scrolled_text(
            "", editable=True, min_height=70, accessible_name="Verdict notes"
        )
        box.pack_start(notes_scroll, False, False, 0)

        err_lbl = Gtk.Label(xalign=0, wrap=True)
        _add_class(err_lbl, "council-banner-err")
        err_lbl.set_no_show_all(True)
        box.pack_start(err_lbl, False, False, 0)

        btn_row = Gtk.Box(spacing=8)
        if has_aj_pop_rec:
            use_rec_btn = Gtk.Button(label="Use Aj Pop recommendation")
            use_rec_btn.connect("clicked", apply_aj_pop_recommendation)
            btn_row.pack_start(use_rec_btn, False, False, 0)

        cast_btn = Gtk.Button(
            label=self._t("cast_reveal" if session.blind_review else "cast_save")
        )
        _add_class(cast_btn, "council-primary")

        def on_cast(*_args) -> None:
            idx = kind_combo.get_active()
            kind = kind_options[idx][0]
            winners = [a for a, cb in seat_checks.items() if cb.get_active()]
            winner_team = team_combo.get_active_text() if kind == "winner_team" else None
            if kind == "winner_seat" and len(winners) < 1:
                err_lbl.set_text("Select at least one winning seat alias.")
                err_lbl.show()
                return
            if kind == "tie" and len(winners) < 2:
                err_lbl.set_text("Select at least two tied aliases.")
                err_lbl.show()
                return
            cast_verdict(
                session,
                kind=kind,
                winner_aliases=winners,
                winner_team=winner_team,
                notes=_textview_text(notes_view),
            )
            save_session_archive(session, archive_dir=self._effective_archive_dir())
            self._render_runner()

        cast_btn.connect("clicked", on_cast)
        btn_row.pack_start(cast_btn, False, False, 0)
        box.pack_start(btn_row, False, False, 0)
        self._runner_content.pack_start(box, False, False, 0)
        if has_aj_pop_rec:
            GLib.idle_add(lambda: (apply_aj_pop_recommendation(), False)[1])
        else:
            GLib.idle_add(lambda: (sync_verdict_controls(), False)[1])

    def _render_reveal_panel(self, session: Session) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        _add_class(box, "council-card")

        hdr = Gtk.Label(label=self._t("reveal_heading"), xalign=0)
        _add_class(hdr, "council-heading")
        box.pack_start(hdr, False, False, 0)

        verdict = session.verdict
        if verdict is not None:
            v_summary = f"Verdict: {verdict.kind}"
            if verdict.winner_aliases:
                v_summary += f" · Winner(s): {', '.join(verdict.winner_aliases)}"
            if verdict.winner_team:
                v_summary += f" · Winning team: {verdict.winner_team}"
            box.pack_start(Gtk.Label(label=v_summary, xalign=0, selectable=True), False, False, 0)
            if verdict.notes:
                box.pack_start(
                    Gtk.Label(label=f"Notes: {verdict.notes}", xalign=0, wrap=True, selectable=True),
                    False,
                    False,
                    0,
                )
            if (
                session.judge is not None
                and session.judge.status == "done"
                and session.judge.recommendation.has_recommendation
            ):
                rec = session.judge.recommendation
                concurred = (
                    verdict.kind == rec.kind
                    and set(verdict.winner_aliases) == set(rec.winner_aliases)
                    and verdict.winner_team == rec.winner_team
                )
                alignment = "Concurred with Aj Pop" if concurred else "Overrode Aj Pop"
                box.pack_start(
                    Gtk.Label(
                        label=f"Aj Pop ({session.judge.seat.name}): {alignment} ({self._format_judge_recommendation(session.judge)})",
                        xalign=0,
                        wrap=True,
                        selectable=True,
                    ),
                    False,
                    False,
                    0,
                )

        # Mapping table: alias -> seat -> model -> skills
        for p in sorted(session.participants, key=lambda x: x.alias):
            model_s = p.seat.model or p.seat.kind
            skills_s = ", ".join(p.active_skills) if p.active_skills else "no skills"
            row_lbl = Gtk.Label(
                label=f"{p.alias} → {p.seat.name} · {model_s} · [{skills_s}]",
                xalign=0,
                selectable=True,
                wrap=True,
            )
            box.pack_start(row_lbl, False, False, 0)

        if session.archive_json_path and session.archive_md_path:
            arch_lbl = Gtk.Label(
                label=f"Saved archive:\n• {session.archive_json_path}\n• {session.archive_md_path}",
                xalign=0,
                selectable=True,
                wrap=True,
            )
            _add_class(arch_lbl, "council-muted")
            box.pack_start(arch_lbl, False, False, 0)

        # Milestone 4: Post-verdict CLI apply handoff (strictly after reveal)
        cli_seats = [s for s in self.config.enabled_seats() if s.kind == "cli"]
        if cli_seats:
            apply_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            _add_class(apply_box, "council-card")
            apply_hdr = Gtk.Label(label="Post-verdict CLI implementation handoff", xalign=0)
            _add_class(apply_hdr, "council-heading")
            apply_box.pack_start(apply_hdr, False, False, 0)

            default_cli_idx = 0
            if verdict and verdict.winner_aliases:
                first_winner = session.participant_by_alias(verdict.winner_aliases[0])
                if first_winner.seat.kind == "cli":
                    for idx, s in enumerate(cli_seats):
                        if s.id == first_winner.seat.id:
                            default_cli_idx = idx
                            break

            picker_row = Gtk.Box(spacing=8)
            cli_combo = choice([s.name for s in cli_seats], default_cli_idx)
            picker_row.pack_start(Gtk.Label(label="Implementer CLI seat:", xalign=0), False, False, 0)
            picker_row.pack_start(cli_combo, False, False, 0)

            apply_btn = Gtk.Button(label="Apply winning plan…")
            _add_class(apply_btn, "council-primary")
            apply_btn.connect(
                "clicked",
                lambda *_: self._prompt_post_verdict_apply(
                    session, cli_seats[cli_combo.get_active()]
                ),
            )
            picker_row.pack_start(apply_btn, False, False, 0)
            apply_box.pack_start(picker_row, False, False, 0)

            if session.post_verdict_apply.triggered:
                rec = session.post_verdict_apply
                status_s = (
                    f"Last apply: {rec.seat_id} · exit code {rec.exit_code} · "
                    f"{shlex.join(rec.command or [])}"
                )
                apply_box.pack_start(
                    Gtk.Label(label=status_s, xalign=0, wrap=True, selectable=True),
                    False,
                    False,
                    0,
                )
                if rec.output:
                    out_scroll, _ = _make_scrolled_text(
                        rec.output, editable=False, min_height=100
                    )
                    apply_box.pack_start(out_scroll, False, False, 0)

            box.pack_start(apply_box, False, False, 0)

        self._runner_content.pack_start(box, False, False, 0)

    def _accepted_solution_text(self, session: Session) -> str:
        verdict = session.verdict
        # Prefer synthesis round or winning alias's latest done response.
        if verdict and verdict.winner_aliases:
            parts: list[str] = []
            for alias in verdict.winner_aliases:
                for rnd in reversed(session.rounds):
                    entry = rnd.entries.get(alias)
                    if entry and entry.status == "done" and entry.response.strip():
                        parts.append(f"[{alias} — {rnd.stage_name}]\n{entry.response}")
                        break
            if parts:
                return "\n\n".join(parts)
        for rnd in reversed(session.rounds):
            done = [
                f"[{alias} — {rnd.stage_name}]\n{entry.response}"
                for alias, entry in rnd.entries.items()
                if entry.status == "done" and entry.response.strip()
            ]
            if done:
                return "\n\n".join(done)
        return session.brief

    def _prompt_post_verdict_apply(self, session: Session, cli_seat: SeatConfig) -> None:
        accepted_text = self._accepted_solution_text(session)
        active_skills = self._active_skills_for_seat(cli_seat)
        dlg, _argv_preview, _prompt = build_apply_confirmation_dialog(
            self, session, cli_seat, accepted_text, active_skills=active_skills
        )
        response = dlg.run()
        dlg.destroy()
        if response != Gtk.ResponseType.OK:
            return

        def on_complete(_record: PostVerdictApplyRecord) -> None:
            save_session_archive(session, archive_dir=self._effective_archive_dir())
            GLib.idle_add(self._render_runner)

        self._runner.run_post_verdict_apply(
            session,
            cli_seat,
            accepted_text,
            active_skills=active_skills,
            on_complete=on_complete,
        )

    def _abort_and_save_session(self) -> None:
        if self.session is None:
            return
        self._runner.cancel_all()
        if not self.session.revealed:
            cast_verdict(self.session, kind="aborted", notes="Aborted by user.")
            save_session_archive(self.session, archive_dir=self._effective_archive_dir())
        self._viewing_verdict = True
        self._render_runner()

    # ------------------------------------------------------------------
    # Leaderboard & History view (Milestone 3)
    # ------------------------------------------------------------------

    def _build_leaderboard_page(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=4)

        controls = Gtk.Box(spacing=10)
        self._lb_group = choice(["Seat + Model", "Skill set", "Format"], 0)
        self._lb_format = choice(["All formats", *FORMATS], 0)
        refresh_btn = Gtk.Button(label="Refresh")
        self._lb_group.connect("changed", lambda *_: self.refresh_leaderboard())
        self._lb_format.connect("changed", lambda *_: self.refresh_leaderboard())
        refresh_btn.connect("clicked", lambda *_: self.refresh_leaderboard())

        controls.pack_start(Gtk.Label(label="Group by:", xalign=0), False, False, 0)
        controls.pack_start(self._lb_group, False, False, 0)
        controls.pack_start(Gtk.Label(label="Filter:", xalign=0), False, False, 0)
        controls.pack_start(self._lb_format, False, False, 0)
        controls.pack_end(refresh_btn, False, False, 0)
        outer.pack_start(controls, False, False, 0)

        self._lb_summary_box = Gtk.Box(spacing=8)
        outer.pack_start(self._lb_summary_box, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._lb_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(self._lb_body)
        outer.pack_start(scroll, True, True, 0)
        return outer

    def _open_leaderboard(self) -> None:
        self.refresh_leaderboard()
        self._switch_page("leaderboard")

    def refresh_leaderboard(self) -> None:
        group_map = {0: "seat_model", 1: "skill_set", 2: "format"}
        group_by = group_map.get(self._lb_group.get_active(), "seat_model")
        fmt_text = self._lb_format.get_active_text()
        fmt_filter = None if not fmt_text or fmt_text == "All formats" else fmt_text

        report = aggregate_leaderboard(
            self._effective_archive_dir(),
            group_by=group_by,
            format_filter=fmt_filter,
        )

        _clear_container(self._lb_summary_box)
        self._lb_summary_box.pack_start(
            _badge(f"Sessions: {report.total_sessions}"), False, False, 0
        )
        self._lb_summary_box.pack_start(
            _badge(f"Blind decisive: {report.eligible_blind_sessions}", "council-badge-blind"),
            False,
            False,
            0,
        )
        self._lb_summary_box.pack_start(
            _badge(f"Consensus: {report.consensus_sessions}"), False, False, 0
        )
        self._lb_summary_box.pack_start(
            _badge(f"Excluded: {report.excluded_sessions}", "council-badge-muted"),
            False,
            False,
            0,
        )
        if report.corrupt_files > 0:
            self._lb_summary_box.pack_start(
                _badge(
                    f"Skipped {report.corrupt_files} corrupt file(s)",
                    "council-badge-warn",
                ),
                False,
                False,
                0,
            )
        self._lb_summary_box.show_all()

        _clear_container(self._lb_body)
        # Leaderboard table
        table_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(table_card, "council-card")
        tbl_hdr = Gtk.Label(label=self._t("leaderboard_heading"), xalign=0)
        _add_class(tbl_hdr, "council-heading")
        table_card.pack_start(tbl_hdr, False, False, 0)

        if not report.rows:
            empty = Gtk.Label(
                label="No blind sessions recorded yet. Complete a blind session to populate win rates.",
                xalign=0,
                wrap=True,
            )
            _add_class(empty, "council-muted")
            table_card.pack_start(empty, False, False, 0)
        else:
            grid = Gtk.Grid(column_spacing=14, row_spacing=6)
            headers = ["Group", "Win rate", "W / T / L", "Eligible", "Consensus", "Sample"]
            for col_i, h in enumerate(headers):
                hl = Gtk.Label(label=h, xalign=0)
                _add_class(hl, "council-muted")
                grid.attach(hl, col_i, 0, 1, 1)
            for row_i, row in enumerate(report.rows, 1):
                grid.attach(Gtk.Label(label=row.label, xalign=0, wrap=True), 0, row_i, 1, 1)
                rate_str = f"{row.win_rate * 100:.1f}%" if row.eligible_sessions else "—"
                grid.attach(Gtk.Label(label=rate_str, xalign=0), 1, row_i, 1, 1)
                grid.attach(
                    Gtk.Label(label=f"{row.wins} / {row.ties} / {row.losses}", xalign=0),
                    2,
                    row_i,
                    1,
                    1,
                )
                grid.attach(Gtk.Label(label=str(row.eligible_sessions), xalign=0), 3, row_i, 1, 1)
                grid.attach(Gtk.Label(label=str(row.consensus_count), xalign=0), 4, row_i, 1, 1)
                if row.low_sample:
                    grid.attach(
                        _badge(self._t("low_sample"), "council-badge-muted"), 5, row_i, 1, 1
                    )
                else:
                    grid.attach(Gtk.Label(label="", xalign=0), 5, row_i, 1, 1)
            table_card.pack_start(grid, False, False, 0)
        self._lb_body.pack_start(table_card, False, False, 0)

        # Recent sessions history
        hist_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        _add_class(hist_card, "council-card")
        h_hdr = Gtk.Label(label=self._t("archive_heading"), xalign=0)
        _add_class(h_hdr, "council-heading")
        hist_card.pack_start(h_hdr, False, False, 0)

        if not report.recent_sessions:
            lbl = Gtk.Label(label="No archived sessions found.", xalign=0)
            _add_class(lbl, "council-muted")
            hist_card.pack_start(lbl, False, False, 0)
        else:
            for item in report.recent_sessions[:30]:
                row = Gtk.Box(spacing=8)
                meta = Gtk.Label(
                    label=f"{item.session_id} · {item.format_name} · {item.verdict_kind}",
                    xalign=0,
                    wrap=True,
                )
                row.pack_start(meta, True, True, 0)
                if item.blind_review:
                    row.pack_start(_badge("blind", "council-badge-blind"), False, False, 0)
                if item.md_path is not None:
                    view_btn = Gtk.Button(label="View folio")
                    view_btn.connect(
                        "clicked",
                        lambda _b, path=item.md_path: self._show_folio_dialog(path),
                    )
                    row.pack_end(view_btn, False, False, 0)
                hist_card.pack_start(row, False, False, 0)
        self._lb_body.pack_start(hist_card, False, False, 0)
        self._lb_body.show_all()

    def _show_folio_dialog(self, md_path: Path) -> None:
        try:
            text = md_path.read_text(encoding="utf-8")
        except OSError as exc:
            text = f"Could not read {md_path}: {exc}"
        dlg = Gtk.Dialog(title=md_path.name, transient_for=self, modal=True)
        dlg.set_default_size(720, 560)
        dlg.set_name("council")
        area = dlg.get_content_area()
        area.set_margin_top(10)
        area.set_margin_bottom(10)
        area.set_margin_start(10)
        area.set_margin_end(10)
        scroll, _ = _make_scrolled_text(text, editable=False, min_height=460)
        area.pack_start(scroll, True, True, 0)
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        dlg.show_all()
        dlg.run()
        dlg.destroy()

    # ------------------------------------------------------------------
    # Window close protection (clean thread/subprocess shutdown)
    # ------------------------------------------------------------------

    def _on_delete_event(self, *_args) -> bool:
        if self.session is not None and not self.session.revealed:
            has_output = self.session.has_any_output()
            cur = self.session.current_round()
            any_running = bool(
                cur and any(e.status == "running" for e in cur.entries.values())
            )
            if has_output or any_running:
                dlg = Gtk.Dialog(
                    title="Session in progress",
                    transient_for=self,
                    modal=True,
                )
                dlg.set_name("council")
                area = dlg.get_content_area()
                area.set_margin_top(12)
                area.set_margin_bottom(12)
                area.set_margin_start(14)
                area.set_margin_end(14)
                area.pack_start(
                    Gtk.Label(
                        label="A Council session is still open. Cancel active workers and save an aborted transcript, or discard?",
                        xalign=0,
                        wrap=True,
                    ),
                    False,
                    False,
                    0,
                )
                keep_btn = dlg.add_button("Keep open", Gtk.ResponseType.CANCEL)
                dlg.add_button("Discard", Gtk.ResponseType.REJECT)
                save_btn = dlg.add_button("Save aborted session", Gtk.ResponseType.ACCEPT)
                _add_class(save_btn, "council-primary")
                dlg.show_all()
                keep_btn.grab_focus()
                resp = dlg.run()
                dlg.destroy()
                if resp == Gtk.ResponseType.CANCEL or resp == Gtk.ResponseType.DELETE_EVENT:
                    return True
                self._runner.cancel_all()
                if resp == Gtk.ResponseType.ACCEPT:
                    cast_verdict(
                        self.session, kind="aborted", notes="Aborted on window close."
                    )
                    save_session_archive(
                        self.session, archive_dir=self._effective_archive_dir()
                    )
        self._runner.shutdown()
        return False


def main() -> int:
    css = Gtk.CssProvider()
    css_path = Path(__file__).with_name("ribbon.css")
    if css_path.is_file():
        css.load_from_path(str(css_path))
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
    win = Council()
    win.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
