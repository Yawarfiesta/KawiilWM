"""Display themes for Popol Nah: the living council and the Council of the Dead.

Themes change only what the window shows. Prompts sent to seats are built by
council_engine and never read anything from this module, so blind sessions stay
comparable across themes (see docs/plans/council-master-sheet.md, Part F).

House names follow the trials of Xibalba in the Popol Vuh, given in English
until the K'iche' names are checked against Allen J. Christenson, *Popol Vuh:
The Sacred Book of the Maya* (2003).
"""

from __future__ import annotations

from datetime import date, timedelta
import re

from council_config import THEMES
from council_engine import load_tzolkin

DEFAULT_THEME = "living"

THEME_LABELS = {
    "living": "Living council",
    "dead": "Council of the Dead (Xibalba)",
}

# Living strings must match the original UI text exactly, so the default theme
# looks unchanged. Placeholders: {n} round number, {stage} engine stage name,
# {house} Xibalba house for that round.
STRINGS: dict[str, dict[str, str]] = {
    "living": {
        "window_title": "Popol Nah",
        "brief_label": "Shared brief",
        "start": "Start session",
        "round_tab": "Round {n}: {stage}",
        "round_heading": "Round {n} — {stage}",
        "advance": "Advance to Round {n}",
        "advance_degraded": "Advance to Round {n} (with available seats)",
        "advance_synthesis": "Advance to Round 3 (Synthesis)",
        "proceed_verdict": "Proceed to Verdict",
        "proceed_blind_verdict": "Proceed to Blind Verdict",
        "proceed_fallback": "Proceed straight to Verdict",
        "waiting": "Waiting for automated seats and manual handoffs to complete…",
        "skip_seat": "Skip seat",
        "skip_seat_round": "Skip seat for this round",
        "retry": "Retry",
        "cast_reveal": "Cast verdict & reveal",
        "cast_save": "Cast verdict & save",
        "abort_save": "Abort & Save",
        "new_session": "New session",
        "nav_leaderboard": "Leaderboard & History",
        "leaderboard_heading": "Blind Leaderboard",
        "archive_heading": "Archived Sessions",
        "low_sample": "low sample",
        "reveal_heading": "Verdict & Identity Reveal",
        "status_pending": "Pending",
        "status_running": "Running…",
        "status_done": "Done",
        "status_error": "Error",
        "status_skipped": "Skipped",
        "status_awaiting": "Awaiting manual response",
    },
    "dead": {
        "window_title": "Popol Nah · Council of the Dead",
        "brief_label": "The question put to the dead",
        "start": "Call the ancestors",
        "round_tab": "{house}: {stage}",
        "round_heading": "{house} — {stage}",
        "advance": "Pass on to the {house}",
        "advance_degraded": "Pass on to the {house} (with those who remain)",
        "advance_synthesis": "Pass on to the {house} (Synthesis)",
        "proceed_verdict": "Enter the Ballcourt",
        "proceed_blind_verdict": "Enter the Ballcourt",
        "proceed_fallback": "Go straight to the Ballcourt",
        "waiting": "The ancestors are still in the houses…",
        "skip_seat": "Let them rest",
        "skip_seat_round": "Let them rest this round",
        "retry": "Call again",
        "cast_reveal": "Choose their counsel · call the serpent",
        "cast_save": "Choose their counsel · seal the record",
        "abort_save": "Seal the tomb",
        "new_session": "New convocation",
        "nav_leaderboard": "Orchard & Tombs",
        "leaderboard_heading": "The ancestral orchard",
        "archive_heading": "The tombs",
        "low_sample": "sapling",
        "reveal_heading": "The Vision Serpent",
        "status_pending": "At the threshold",
        "status_running": "Within the {house}",
        "status_done": "Came out of the {house}",
        "status_error": "Fell in the {house}",
        "status_skipped": "Rests this round",
        "status_awaiting": "Waiting in the Cold House",
    },
}

# Round index -> Xibalba house, per format (Part F3).
HOUSES: dict[str, dict[int, str]] = {
    "Cooperation": {1: "Dark House", 2: "Razor House", 3: "Fire House"},
    "Team competition": {1: "Dark House", 2: "Jaguar House", 3: "Fire House"},
    "Death match": {1: "Dark House", 2: "Bat House", 3: "Ballcourt"},
}
COLD_HOUSE = "Cold House"
BALLCOURT = "Ballcourt"
VISION_SERPENT = "Vision Serpent"

_SEAT_WORD = re.compile(r"\bSeat\b")


def normalize_theme(theme: str | None) -> str:
    return theme if theme in THEMES else DEFAULT_THEME


def house_for(format_name: str, round_index: int) -> str:
    """Return the Xibalba house for a round, or an empty string if unknown."""
    return HOUSES.get(format_name, {}).get(round_index, "")


def text(theme: str | None, key: str, **values: object) -> str:
    """Return a UI string for the theme, filling any placeholders given."""
    table = STRINGS[normalize_theme(theme)]
    template = table.get(key, STRINGS[DEFAULT_THEME][key])
    return template.format(**values) if values else template


def display_alias(theme: str | None, alias: str) -> str:
    """Show a blind alias in the theme's words. Display only: prompts keep 'Seat'."""
    if normalize_theme(theme) == "dead":
        return _SEAT_WORD.sub("Ancestor", alias)
    return alias


def day_sign_for(alias_index: int, session_date: date) -> str:
    """Return the day-sign tile for a blind position, counted from the session day.

    Position 1 takes the session's own Tzolk'in day, position 2 the next day,
    and so on. The result depends only on the position and the date, so it
    cannot reveal which seat sits behind an alias.
    """
    if alias_index < 1:
        raise ValueError("alias_index starts at 1")
    number, name = load_tzolkin().calculate(session_date + timedelta(days=alias_index - 1))
    return f"{number} {name}"
