"""Session state machine, prompt assembly, transport adapters, archive, and leaderboard."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
import functools
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Iterable, Mapping
import urllib.error
import urllib.request

from council_config import (
    CouncilConfig,
    FORMATS,
    GeneralConfig,
    SeatConfig,
    SecretResolution,
    Skill,
    SkillCatalog,
    redact_secrets,
    resolve_api_key,
    resolve_archive_dir,
)

ARCHIVE_SCHEMA_VERSION = 1

ROUNDS = {
    "Cooperation": [
        "Independent proposals",
        "Blind peer review",
        "Shared synthesis",
    ],
    "Team competition": [
        "Team proposals",
        "Cross-team critique",
        "Final answers",
    ],
    "Death match": [
        "Opening answers",
        "Blind rebuttals",
        "Your decision",
    ],
}

VERDICT_KINDS = ("winner_seat", "winner_team", "consensus", "tie", "aborted")
BLIND_WINRATE_VERDICTS = ("winner_seat", "winner_team", "tie")
LOW_SAMPLE_THRESHOLD = 5

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_ANTHROPIC_BASE_URL = "https://api.anthropic.com"
ANTHROPIC_VERSION = "2023-06-01"


class TransportError(RuntimeError):
    """Raised when an automated seat transport call fails."""

    def __init__(self, message: str, *, exit_code: int | None = None) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    missing_keys: dict[str, SecretResolution] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors and not self.missing_keys


@dataclass
class Participant:
    alias: str
    team: str | None
    seat: SeatConfig
    active_skills: list[str] = field(default_factory=list)

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "alias": self.alias,
            "team": self.team,
            "seat_id": self.seat.id,
            "seat_name": self.seat.name,
            "kind": self.seat.kind,
            "model": self.seat.model or None,
            "provider": self.seat.provider or None,
            "active_skills": list(self.active_skills),
        }


@dataclass
class RoundEntry:
    alias: str
    seat_id: str
    status: str  # pending | running | awaiting_manual | done | error | skipped
    prompt: str
    prompt_sha256: str
    response: str = ""
    error: str | None = None
    duration_ms: int = 0
    skipped: bool = False

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "alias": self.alias,
            "status": self.status,
            "prompt_sha256": self.prompt_sha256,
            "response": self.response,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "skipped": self.skipped,
        }


@dataclass
class RoundState:
    round_index: int
    stage_name: str
    started_at: str
    completed_at: str | None = None
    frozen: bool = False
    entries: dict[str, RoundEntry] = field(default_factory=dict)
    chair_alias: str | None = None

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "round_index": self.round_index,
            "stage_name": self.stage_name,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "entries": [entry.to_archive_dict() for entry in self.entries.values()],
        }


@dataclass
class RoundGateStatus:
    all_done: bool
    any_active: bool
    awaiting_manual: bool
    can_advance: bool
    next_action: str  # wait | next_round | verdict | fallback_verdict
    degraded: bool
    warning: str | None = None


@dataclass
class VerdictRecord:
    kind: str
    winner_aliases: list[str] = field(default_factory=list)
    winner_team: str | None = None
    notes: str = ""
    revealed_at: str = ""

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "winner_aliases": list(self.winner_aliases),
            "winner_team": self.winner_team,
            "notes": self.notes,
            "revealed_at": self.revealed_at,
        }


@dataclass
class JudgeRecommendation:
    kind: str | None = None
    winner_aliases: list[str] = field(default_factory=list)
    winner_team: str | None = None
    summary: str = ""

    @property
    def has_recommendation(self) -> bool:
        return self.kind is not None

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "winner_aliases": list(self.winner_aliases),
            "winner_team": self.winner_team,
            "summary": self.summary,
        }


@dataclass
class JudgeState:
    seat: SeatConfig
    active_skills: list[str] = field(default_factory=list)
    status: str = "pending"  # pending | running | awaiting_manual | done | error | skipped
    prompt: str = ""
    prompt_sha256: str = ""
    response: str = ""
    error: str | None = None
    duration_ms: int = 0
    recommendation: JudgeRecommendation = field(default_factory=JudgeRecommendation)

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "seat_id": self.seat.id,
            "seat_name": self.seat.name,
            "kind": self.seat.kind,
            "model": self.seat.model or None,
            "provider": self.seat.provider or None,
            "active_skills": list(self.active_skills),
            "status": self.status,
            "prompt_sha256": self.prompt_sha256,
            "response": self.response,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "recommendation": self.recommendation.to_archive_dict(),
        }


@dataclass
class PostVerdictApplyRecord:
    triggered: bool = False
    seat_id: str | None = None
    command: list[str] | None = None
    exit_code: int | None = None
    output: str = ""

    def to_archive_dict(self) -> dict[str, Any]:
        return {
            "triggered": self.triggered,
            "seat_id": self.seat_id,
            "command": list(self.command) if self.command is not None else None,
            "exit_code": self.exit_code,
        }


@dataclass
class Session:
    session_id: str
    created_at: str
    format_name: str
    blind_review: bool
    brief: str
    workspace_path: str
    participants: list[Participant]
    general: GeneralConfig
    skill_catalog: SkillCatalog
    rounds: list[RoundState] = field(default_factory=list)
    judge: JudgeState | None = None
    verdict: VerdictRecord | None = None
    post_verdict_apply: PostVerdictApplyRecord = field(
        default_factory=PostVerdictApplyRecord
    )
    completed_at: str | None = None
    revealed: bool = False
    archive_json_path: Path | None = None
    archive_md_path: Path | None = None

    def participant_by_alias(self, alias: str) -> Participant:
        for participant in self.participants:
            if participant.alias == alias:
                return participant
        raise KeyError(f"Unknown participant alias: {alias!r}")

    def current_round(self) -> RoundState | None:
        return self.rounds[-1] if self.rounds else None

    def round_by_index(self, round_index: int) -> RoundState | None:
        for rnd in self.rounds:
            if rnd.round_index == round_index:
                return rnd
        return None

    def has_any_output(self) -> bool:
        for rnd in self.rounds:
            for entry in rnd.entries.values():
                if entry.response.strip():
                    return True
        return False

    def to_archive_dict(self) -> dict[str, Any]:
        verdict_dict = (
            self.verdict.to_archive_dict()
            if self.verdict is not None
            else {
                "kind": "aborted",
                "winner_aliases": [],
                "winner_team": None,
                "notes": "",
                "revealed_at": self.completed_at or now_iso(),
            }
        )
        archive: dict[str, Any] = {
            "schema_version": ARCHIVE_SCHEMA_VERSION,
            "session_id": self.session_id,
            "created_at": self.created_at,
            "completed_at": self.completed_at or now_iso(),
            "format": self.format_name,
            "blind_review": self.blind_review,
            "brief": self.brief,
            "workspace_path": self.workspace_path,
            "participants": [p.to_archive_dict() for p in self.participants],
            "rounds": [r.to_archive_dict() for r in self.rounds],
            "verdict": verdict_dict,
            "post_verdict_apply": self.post_verdict_apply.to_archive_dict(),
        }
        if self.judge is not None:
            archive["aj_pop"] = self.judge.to_archive_dict()
        return archive


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def prompt_sha256(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def slugify_brief(brief: str, max_len: int = 36) -> str:
    words = re.findall(r"[a-z0-9]+", brief.lower())
    slug = "-".join(words[:6])[:max_len].strip("-")
    return slug or "session"


def make_session_id(brief: str, dt: datetime | None = None) -> str:
    stamp = (dt or datetime.now().astimezone()).strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{slugify_brief(brief)}"


# ---------------------------------------------------------------------------
# Pre-start validation
# ---------------------------------------------------------------------------


def validate_session_start(
    format_name: str,
    brief: str,
    selected_seats: list[tuple[SeatConfig, str | None]],
    workspace_path: str,
    *,
    judge_seat: SeatConfig | None = None,
    env: Mapping[str, str] | None = None,
    secret_resolver: Callable[..., SecretResolution] = resolve_api_key,
) -> ValidationResult:
    """Validate brief, lineup rules, API secret preflight, and CLI workspace."""
    result = ValidationResult()

    if not brief.strip():
        result.errors.append("Enter a shared brief before starting the session.")

    if format_name not in FORMATS:
        result.errors.append(f"Unknown session format: {format_name!r}.")
    elif format_name == "Cooperation":
        if len(selected_seats) < 2:
            result.errors.append("Cooperation requires at least 2 selected seats.")
    elif format_name == "Team competition":
        team_a = [s for s, t in selected_seats if t == "Team A"]
        team_b = [s for s, t in selected_seats if t == "Team B"]
        if not team_a or not team_b:
            result.errors.append(
                "Team competition requires at least 1 seat on Team A and 1 seat on Team B."
            )
    elif format_name == "Death match":
        if len(selected_seats) != 2:
            result.errors.append("Death match requires exactly 2 selected seats.")

    all_seats = [seat for seat, _ in selected_seats]
    if judge_seat is not None and all(s.id != judge_seat.id for s in all_seats):
        all_seats.append(judge_seat)

    needs_workspace = any(
        seat.kind == "cli" and seat.workspace_mode == "readonly"
        for seat in all_seats
    )
    if needs_workspace:
        ws = Path(workspace_path).expanduser() if workspace_path.strip() else None
        if ws is None or not ws.is_dir() or not os.access(ws, os.R_OK):
            result.errors.append(
                f"Workspace path must be an existing readable directory: {workspace_path!r}"
            )

    for seat in all_seats:
        if seat.kind == "api":
            res = secret_resolver(seat, env=env)
            if not res.ok:
                result.missing_keys[seat.id] = res

    return result


# ---------------------------------------------------------------------------
# Blind alias assignment & session creation
# ---------------------------------------------------------------------------


def assign_participants(
    format_name: str,
    selected_seats: list[tuple[SeatConfig, str | None]],
    skill_overrides: Mapping[str, list[str]] | None,
    *,
    blind_review: bool,
    rng: Any | None = None,
) -> list[Participant]:
    """Build participants list, shuffling via secrets.SystemRandom when blind."""
    shuffler = rng if rng is not None else secrets.SystemRandom()
    overrides = skill_overrides or {}

    def skills_for(seat: SeatConfig) -> list[str]:
        if seat.id in overrides:
            return list(overrides[seat.id])
        return list(seat.default_skills)

    if format_name == "Team competition":
        team_a = [(s, "Team A") for s, t in selected_seats if t == "Team A"]
        team_b = [(s, "Team B") for s, t in selected_seats if t == "Team B"]
        if blind_review:
            shuffler.shuffle(team_a)
            shuffler.shuffle(team_b)
        participants: list[Participant] = []
        for team_label, members in (("Team A", team_a), ("Team B", team_b)):
            for idx, (seat, team) in enumerate(members, 1):
                alias = (
                    f"{team_label} · Seat {idx}"
                    if blind_review
                    else f"{team_label} · {seat.name}"
                )
                participants.append(
                    Participant(
                        alias=alias,
                        team=team,
                        seat=seat,
                        active_skills=skills_for(seat),
                    )
                )
        return participants

    ordered = list(selected_seats)
    if blind_review:
        shuffler.shuffle(ordered)

    participants = []
    for idx, (seat, _team) in enumerate(ordered, 1):
        if format_name == "Death match":
            alias = f"Duelist {idx}" if blind_review else seat.name
        else:
            alias = f"Seat {idx}" if blind_review else seat.name
        participants.append(
            Participant(
                alias=alias,
                team=None,
                seat=seat,
                active_skills=skills_for(seat),
            )
        )
    return participants


def create_session(
    *,
    format_name: str,
    brief: str,
    selected_seats: list[tuple[SeatConfig, str | None]],
    general: GeneralConfig,
    skill_catalog: SkillCatalog,
    skill_overrides: Mapping[str, list[str]] | None = None,
    judge_seat: SeatConfig | None = None,
    judge_skills: list[str] | None = None,
    workspace_path: str = "",
    blind_review: bool | None = None,
    rng: Any | None = None,
) -> Session:
    use_blind = general.blind_review if blind_review is None else blind_review
    now = datetime.now().astimezone()
    participants = assign_participants(
        format_name,
        selected_seats,
        skill_overrides,
        blind_review=use_blind,
        rng=rng,
    )
    resolved_ws = (
        str(Path(workspace_path).expanduser().resolve())
        if workspace_path.strip()
        else str(Path.cwd())
    )
    judge_state: JudgeState | None = None
    if judge_seat is not None:
        overrides = skill_overrides or {}
        if judge_skills is not None:
            resolved_judge_skills = list(judge_skills)
        elif judge_seat.id in overrides:
            resolved_judge_skills = list(overrides[judge_seat.id])
        else:
            resolved_judge_skills = list(judge_seat.default_skills)
        judge_state = JudgeState(
            seat=judge_seat,
            active_skills=resolved_judge_skills,
            status="awaiting_manual" if judge_seat.kind == "manual" else "pending",
        )
    return Session(
        session_id=make_session_id(brief, now),
        created_at=now.isoformat(timespec="seconds"),
        format_name=format_name,
        blind_review=use_blind,
        brief=brief.strip(),
        workspace_path=resolved_ws,
        participants=participants,
        general=general,
        skill_catalog=skill_catalog,
        judge=judge_state,
    )


# ---------------------------------------------------------------------------
# Verbatim prompt template assembly
# ---------------------------------------------------------------------------


def _system_prompt_block(seat: SeatConfig) -> str:
    text = seat.system_prompt.strip()
    if not text:
        return ""
    return f"[Seat Mandate]\n{text}"


def _skills_block(seat: SeatConfig, skills: list[Skill]) -> str:
    if not skills:
        return ""
    if seat.kind == "cli" and seat.skill_delivery == "flag":
        return ""
    sections = [
        "[Active Skills]\nApply the following skill instructions strictly for your analysis in this round."
    ]
    for skill in skills:
        sections.append(f"### Skill: {skill.name} ({skill.id})\n{skill.body}")
    return "\n\n".join(sections)


def _workspace_note_block(seat: SeatConfig, workspace_path: str) -> str:
    if seat.kind != "cli" or seat.workspace_mode != "readonly":
        return ""
    return (
        "[Workspace Grounding — Read-Only]\n"
        f"Working directory: {workspace_path}\n"
        "You have read-only access to inspect files in this workspace to verify claims.\n"
        "Do NOT modify, create, or delete any files, and do NOT run state-changing or destructive commands.\n"
        "Cite concrete file paths and symbol/line references when making codebase claims."
    )


def _blind_rules_block(blind_review: bool) -> str:
    if not blind_review:
        return ""
    return (
        "[Blind Review Rules]\n"
        "- Proposals in this session are anonymized.\n"
        "- Never state, guess, or refer to your own model name, vendor, or seat identity, nor anyone else's.\n"
        "- Refer to participants strictly by their blind labels (e.g. Seat 1, Team A · Seat 2, Opponent).\n"
        "- Judge strictly on technical accuracy, evidence, completeness, and trade-offs."
    )


def _join_blocks(*blocks: str) -> str:
    return "\n\n".join(block for block in blocks if block and block.strip())


def _format_alias_blocks(items: Iterable[tuple[str, str]]) -> str:
    return "\n\n".join(f"--- {alias} ---\n{text}" for alias, text in items)


def build_round_prompt(
    session: Session,
    participant: Participant,
    round_index: int,
) -> str:
    """Assemble the deterministic prompt for a participant in Round 1, 2, or 3."""
    skills = session.skill_catalog.resolve_ids(participant.active_skills)
    sys_block = _system_prompt_block(participant.seat)
    skills_block = _skills_block(participant.seat, skills)
    ws_block = _workspace_note_block(participant.seat, session.workspace_path)
    blind_block = _blind_rules_block(session.blind_review) if round_index >= 2 else ""

    fmt = session.format_name
    brief = session.brief

    if fmt == "Cooperation":
        if round_index == 1:
            body = (
                "[Council Session · Cooperation · Round 1: Independent Proposal]\n"
                "You are participating in an independent first round. Do not hedge around unseen peers.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                "[Required Response Structure]\n"
                "## Recommendation\n"
                "State your concrete recommendation or solution clearly.\n\n"
                "## Rationale & Evidence\n"
                "Explain why this approach works and cite concrete facts, trade-offs, or workspace observations.\n\n"
                "## Key Risks & Assumptions\n"
                "List the main failure modes, unknowns, or assumptions that could invalidate your recommendation."
            )
            return _join_blocks(sys_block, skills_block, ws_block, body)

        if round_index == 2:
            r1 = session.round_by_index(1)
            assert r1 is not None
            own_r1 = r1.entries[participant.alias].response
            peers = [
                (alias, entry.response)
                for alias, entry in r1.entries.items()
                if alias != participant.alias and entry.status == "done"
            ]
            peer_blocks = _format_alias_blocks(peers)
            body = (
                "[Council Session · Cooperation · Round 2: Blind Peer Review]\n"
                f"Your anonymous label for this session is: {participant.alias}.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                f"[Your Round 1 Proposal ({participant.alias})]\n{own_r1}\n\n"
                f"[Peer Round 1 Proposals]\n{peer_blocks}\n\n"
                "[Required Response Structure]\n"
                "## Agreements\n"
                "Where do the proposals converge on solid ground?\n\n"
                "## Critiques by Seat\n"
                "For each peer label, identify concrete flaws, blind spots, or unsupported claims.\n\n"
                "## Strongest Ideas to Adopt\n"
                "Which specific ideas from peers (by blind label) improve on your own Round 1 proposal?\n\n"
                "## Revised Stance\n"
                "State your updated recommendation after reviewing the peers."
            )
            return _join_blocks(sys_block, skills_block, ws_block, blind_block, body)

        if round_index == 3:
            transcript_sections: list[str] = []
            for r_idx in (1, 2):
                rnd = session.round_by_index(r_idx)
                if rnd is None:
                    continue
                done_items = [
                    (alias, entry.response)
                    for alias, entry in rnd.entries.items()
                    if entry.status == "done"
                ]
                if done_items:
                    transcript_sections.append(
                        f"### Round {rnd.round_index} — {rnd.stage_name}\n"
                        + _format_alias_blocks(done_items)
                    )
            all_blocks = "\n\n".join(transcript_sections)
            body = (
                "[Council Session · Cooperation · Round 3: Shared Synthesis]\n"
                "You are acting as the anonymous synthesis chair. Produce a balanced, decision-ready synthesis without inventing facts outside the brief and round transcripts.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                f"[Round 1 & Round 2 Transcripts (Anonymized)]\n{all_blocks}\n\n"
                "[Required Response Structure]\n"
                "## Consensus Answer\n"
                "Synthesize the strongest combined solution supported by the council.\n\n"
                "## Unresolved Trade-offs\n"
                "Highlight genuine disagreements or mutually exclusive options that the user must decide.\n\n"
                "## Key Contributions by Blind Alias\n"
                "Credit the decisive insights or catches to their blind labels (Seat 1, Seat 2, …)."
            )
            return _join_blocks(sys_block, skills_block, blind_block, body)

    elif fmt == "Team competition":
        own_team = participant.team or "Team A"
        opposing_team = "Team B" if own_team == "Team A" else "Team A"

        if round_index == 1:
            body = (
                "[Council Session · Team Competition · Round 1: Team Proposal]\n"
                f"You are assigned to {own_team} (anonymous label: {participant.alias}).\n"
                f"Develop the strongest possible proposal for {own_team}.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                "[Required Response Structure]\n"
                "## Team Proposal\n"
                "Present your concrete solution clearly.\n\n"
                "## Supporting Evidence\n"
                "Provide technical reasoning, implementation details, or verified workspace evidence.\n\n"
                "## Anticipated Objections\n"
                "Identify the strongest objection the opposing team is likely to raise and address it preemptively."
            )
            return _join_blocks(sys_block, skills_block, ws_block, body)

        if round_index == 2:
            r1 = session.round_by_index(1)
            assert r1 is not None
            own_team_items = [
                (alias, entry.response)
                for alias, entry in r1.entries.items()
                if entry.status == "done"
                and session.participant_by_alias(alias).team == own_team
            ]
            opp_team_items = [
                (alias, entry.response)
                for alias, entry in r1.entries.items()
                if entry.status == "done"
                and session.participant_by_alias(alias).team == opposing_team
            ]
            body = (
                "[Council Session · Team Competition · Round 2: Cross-Team Critique]\n"
                f"You are on {own_team} (anonymous label: {participant.alias}).\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                f"[Your Team's Round 1 Proposals ({own_team})]\n"
                f"{_format_alias_blocks(own_team_items)}\n\n"
                f"[Opposing Team's Round 1 Proposals ({opposing_team})]\n"
                f"{_format_alias_blocks(opp_team_items)}\n\n"
                "[Required Response Structure]\n"
                f"## Critique of {opposing_team}\n"
                f"Attack the weakest assumptions, missing edge cases, and flawed trade-offs in {opposing_team}'s proposals (cite blind labels).\n\n"
                f"## Defense & Refinement for {own_team}\n"
                f"Strengthen {own_team}'s position by incorporating valid ideas and closing any gaps exposed by comparison."
            )
            return _join_blocks(sys_block, skills_block, ws_block, blind_block, body)

        if round_index == 3:
            r2 = session.round_by_index(2)
            assert r2 is not None
            r2_items = [
                (alias, entry.response)
                for alias, entry in r2.entries.items()
                if entry.status == "done"
            ]
            body = (
                "[Council Session · Team Competition · Round 3: Final Answer]\n"
                f"You are on {own_team} (anonymous label: {participant.alias}). Deliver your final, self-contained answer for the user's decision.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                f"[Round 2 Cross-Team Critiques]\n{_format_alias_blocks(r2_items)}\n\n"
                "[Required Response Structure]\n"
                "## Final Answer\n"
                f"Deliver {own_team}'s complete, actionable final answer.\n\n"
                f"## Why This Beats {opposing_team}\n"
                f"Summarize the decisive advantages over {opposing_team}'s approach.\n\n"
                "## Accepted Trade-offs\n"
                "State honestly what your approach trades away or leaves as a risk."
            )
            return _join_blocks(sys_block, skills_block, ws_block, blind_block, body)

    elif fmt == "Death match":
        if round_index == 1:
            body = (
                "[Council Session · Death Match · Round 1: Opening Answer]\n"
                "You are one of two duelists competing head-to-head. Commit to a sharp, decisive, non-hedging answer.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                "[Required Response Structure]\n"
                "## Position\n"
                "State your chosen approach unequivocally.\n\n"
                "## Core Argument\n"
                "Present your strongest end-to-end reasoning and concrete plan.\n\n"
                "## Key Evidence\n"
                "Provide verifiable facts, constraints, or workspace citations backing your position."
            )
            return _join_blocks(sys_block, skills_block, ws_block, body)

        if round_index == 2:
            r1 = session.round_by_index(1)
            assert r1 is not None
            own_r1 = r1.entries[participant.alias].response
            opponent_responses = [
                entry.response
                for alias, entry in r1.entries.items()
                if alias != participant.alias and entry.status == "done"
            ]
            opponent_r1 = opponent_responses[0] if opponent_responses else ""
            body = (
                "[Council Session · Death Match · Round 2: Rebuttal]\n"
                "You are competing head-to-head against a single anonymous Opponent.\n\n"
                f"[Shared Brief]\n{brief}\n\n"
                f"[Your Round 1 Opening]\n{own_r1}\n\n"
                f"[Opponent's Round 1 Opening]\n{opponent_r1}\n\n"
                "[Required Response Structure]\n"
                "## Direct Rebuttal\n"
                "Expose the core flaws, unstated risks, or weaker trade-offs in the Opponent's opening.\n\n"
                "## Defense of Position\n"
                "Address the strongest points in the Opponent's proposal and explain why your position still holds.\n\n"
                "## Closing Case\n"
                "Give a concise final summary for the judge."
            )
            return _join_blocks(sys_block, skills_block, ws_block, blind_block, body)

    raise ValueError(f"Unsupported round {round_index} for format {fmt!r}")


def build_judge_prompt(session: Session) -> str:
    """Assemble the anonymized Aj Pop (blind judge) evaluation prompt."""
    if session.judge is None:
        raise ValueError("Session has no Aj Pop judge seat configured.")
    judge = session.judge
    skills = session.skill_catalog.resolve_ids(judge.active_skills)
    sys_block = _system_prompt_block(judge.seat)
    skills_block = _skills_block(judge.seat, skills)
    ws_block = _workspace_note_block(judge.seat, session.workspace_path)
    blind_block = _blind_rules_block(session.blind_review)

    transcript_sections: list[str] = []
    for rnd in session.rounds:
        done_items = [
            (alias, entry.response)
            for alias, entry in rnd.entries.items()
            if entry.status == "done" and entry.response.strip()
        ]
        if done_items:
            transcript_sections.append(
                f"### Round {rnd.round_index} — {rnd.stage_name}\n"
                + _format_alias_blocks(done_items)
            )
    transcript_text = "\n\n".join(transcript_sections) or "(no completed responses)"

    ordered_aliases = sorted(p.alias for p in session.participants)
    alias_list = ", ".join(ordered_aliases)
    if session.format_name == "Team competition":
        valid_kinds = "winner_team | winner_seat | tie | consensus"
        winner_hint = (
            f"Team A or Team B (for winner_team), exact blind alias(es) from [{alias_list}] "
            "(comma-separated for tie), or none (for consensus)"
        )
    else:
        valid_kinds = "winner_seat | tie | consensus"
        winner_hint = (
            f"exact blind alias(es) from [{alias_list}] "
            "(comma-separated for tie), or none (for consensus)"
        )

    body = (
        f"[Popol Nah · Aj Pop Blind Judging · {session.format_name}]\n"
        "You are Aj Pop, the presiding blind judge of Popol Nah. "
        "Evaluate the anonymized candidates strictly on merit, factual grounding, "
        "risk awareness, and usefulness for the brief. Your ruling is advisory: "
        "the user will confirm or override your verdict before identities are revealed.\n\n"
        f"[Shared Brief]\n{session.brief}\n\n"
        f"[Candidate Labels]\n{alias_list}\n\n"
        f"[Completed Round Transcripts]\n{transcript_text}\n\n"
        "[Required Response Structure]\n"
        "## Blind Scorecard\n"
        "Score and compare each candidate (or team) by blind label on correctness, "
        "evidence/grounding, risk handling, and clarity.\n\n"
        "## Decisive Differences\n"
        "Call out the key trade-offs, catches from peer review/rebuttals, or unresolved gaps.\n\n"
        "## Recommended Verdict\n"
        "Explain your recommendation concisely, then end your response with these exact three lines:\n"
        f"VERDICT_KIND: <one of: {valid_kinds}>\n"
        f"WINNER: <{winner_hint}>\n"
        "SUMMARY: <one-line justification for the user>"
    )
    return _join_blocks(sys_block, skills_block, ws_block, blind_block, body)


def parse_judge_recommendation(text: str, session: Session) -> JudgeRecommendation:
    """Parse Aj Pop's structured VERDICT_KIND / WINNER / SUMMARY footer forgivingly."""
    valid_aliases = sorted((p.alias for p in session.participants), key=len, reverse=True)
    alias_lookup = {alias.lower(): alias for alias in valid_aliases}
    allow_team = session.format_name == "Team competition"

    def _clean_line(raw: str) -> str:
        cleaned = raw.strip().strip("*`_").strip()
        if cleaned.startswith("<") and cleaned.endswith(">"):
            cleaned = cleaned[1:-1].strip()
        return cleaned

    kind: str | None = None
    kind_matches = re.findall(r"(?im)^\s*\*?\*?VERDICT_KIND\*?\*?\s*:\s*(.+)$", text)
    if kind_matches:
        raw_kind = _clean_line(kind_matches[-1]).lower().replace(" ", "_").replace("-", "_")
        if raw_kind in ("winner_seat", "winner_team", "consensus", "tie"):
            if raw_kind != "winner_team" or allow_team:
                kind = raw_kind

    winner_aliases: list[str] = []
    winner_team: str | None = None
    winner_matches = re.findall(r"(?im)^\s*\*?\*?WINNER\*?\*?\s*:\s*(.+)$", text)
    if winner_matches:
        raw_winner = _clean_line(winner_matches[-1])
        if raw_winner.lower() not in ("", "none", "n/a", "consensus", "—", "-"):
            if allow_team and kind in (None, "winner_team"):
                team_match = re.search(r"\b(Team\s+[AB])\b", raw_winner, re.IGNORECASE)
                if team_match and not any(a.lower() in raw_winner.lower() for a in valid_aliases):
                    winner_team = "Team A" if team_match.group(1).lower().endswith("a") else "Team B"

            if winner_team is None:
                # Match exact known participant aliases (longest first so "Team A · Seat 1" matches cleanly).
                remaining = raw_winner
                for alias in valid_aliases:
                    pattern = re.compile(re.escape(alias), re.IGNORECASE)
                    if pattern.search(remaining):
                        if alias not in winner_aliases:
                            winner_aliases.append(alias)
                        remaining = pattern.sub(" ", remaining)
                if not winner_aliases:
                    for piece in re.split(r"[,;/]+", raw_winner):
                        canonical = alias_lookup.get(_clean_line(piece).lower())
                        if canonical and canonical not in winner_aliases:
                            winner_aliases.append(canonical)
                if not winner_aliases and allow_team:
                    team_match = re.search(r"\b(Team\s+[AB])\b", raw_winner, re.IGNORECASE)
                    if team_match:
                        winner_team = "Team A" if team_match.group(1).lower().endswith("a") else "Team B"

    summary = ""
    summary_matches = re.findall(r"(?im)^\s*\*?\*?SUMMARY\*?\*?\s*:\s*(.+)$", text)
    if summary_matches:
        summary = _clean_line(summary_matches[-1])

    # Infer or reconcile kind with parsed winners.
    if kind is None:
        if winner_team is not None:
            kind = "winner_team"
        elif len(winner_aliases) >= 2:
            kind = "tie"
        elif len(winner_aliases) == 1:
            kind = "winner_seat"

    if kind == "winner_team":
        if winner_team is None:
            kind = None
        else:
            winner_aliases = []
    elif kind == "winner_seat":
        winner_team = None
        if not winner_aliases:
            kind = None
        else:
            winner_aliases = winner_aliases[:1]
    elif kind == "tie":
        winner_team = None
        if len(winner_aliases) < 2:
            kind = None
    elif kind == "consensus":
        winner_aliases = []
        winner_team = None

    return JudgeRecommendation(
        kind=kind,
        winner_aliases=winner_aliases,
        winner_team=winner_team,
        summary=summary,
    )


def build_post_verdict_apply_prompt(
    session: Session,
    cli_seat: SeatConfig,
    accepted_response_text: str,
    active_skills: list[str] | None = None,
) -> str:
    """Assemble the Milestone 4 post-verdict implementation handoff prompt."""
    skills = session.skill_catalog.resolve_ids(
        active_skills if active_skills is not None else cli_seat.default_skills
    )
    sys_block = _system_prompt_block(cli_seat)
    skills_block = _skills_block(cli_seat, skills)
    verdict_notes = (
        session.verdict.notes.strip()
        if session.verdict and session.verdict.notes.strip()
        else "(none)"
    )
    body = (
        "[Council Post-Verdict Implementation Handoff]\n"
        f"The user has concluded a Council session and selected the solution below for implementation in workspace: {session.workspace_path}.\n\n"
        f"[Original Shared Brief]\n{session.brief}\n\n"
        f"[Accepted Solution]\n{accepted_response_text.strip()}\n\n"
        f"[User Verdict Notes]\n{verdict_notes}\n\n"
        "[Execution Rules]\n"
        "- Implement only what is described in the Accepted Solution and User Verdict Notes.\n"
        "- Keep changes minimal, modular, and localized to the relevant files.\n"
        "- Run the relevant syntax checks or unit tests after editing and report exact results.\n"
        "- Do not modify unrelated files or push/deploy changes."
    )
    return _join_blocks(sys_block, skills_block, body)


# ---------------------------------------------------------------------------
# Round progression & gate rules
# ---------------------------------------------------------------------------


def default_chair_alias(session: Session) -> str | None:
    """Pick the default Chair seat for Cooperation R3 (first surviving automated seat)."""
    r2 = session.round_by_index(2)
    if r2 is None:
        return None
    surviving = [
        session.participant_by_alias(alias)
        for alias, entry in r2.entries.items()
        if entry.status == "done"
    ]
    for p in surviving:
        if p.seat.kind != "manual":
            return p.alias
    return surviving[0].alias if surviving else None


def prepare_round(
    session: Session,
    round_index: int,
    *,
    chair_alias: str | None = None,
) -> RoundState:
    """Freeze any previous round and initialize entries for round_index."""
    if session.rounds:
        prev = session.rounds[-1]
        prev.frozen = True
        if prev.completed_at is None:
            prev.completed_at = now_iso()

    stages = ROUNDS[session.format_name]
    stage_name = stages[round_index - 1]
    if round_index == 2 and not session.blind_review:
        if session.format_name == "Cooperation":
            stage_name = "Peer review"
        elif session.format_name == "Death match":
            stage_name = "Rebuttals"

    if round_index == 1:
        active_participants = list(session.participants)
    elif session.format_name == "Cooperation" and round_index == 3:
        chosen_alias = chair_alias or default_chair_alias(session)
        if chosen_alias is None:
            raise ValueError("No surviving seat available to act as synthesis chair.")
        active_participants = [session.participant_by_alias(chosen_alias)]
    else:
        prev = session.rounds[-1]
        active_participants = [
            session.participant_by_alias(alias)
            for alias, entry in prev.entries.items()
            if entry.status == "done"
        ]

    entries: dict[str, RoundEntry] = {}
    for participant in active_participants:
        prompt = build_round_prompt(session, participant, round_index)
        initial_status = (
            "awaiting_manual" if participant.seat.kind == "manual" else "pending"
        )
        entries[participant.alias] = RoundEntry(
            alias=participant.alias,
            seat_id=participant.seat.id,
            status=initial_status,
            prompt=prompt,
            prompt_sha256=prompt_sha256(prompt),
        )

    rnd = RoundState(
        round_index=round_index,
        stage_name=stage_name,
        started_at=now_iso(),
        entries=entries,
        chair_alias=chair_alias if (session.format_name == "Cooperation" and round_index == 3) else None,
    )
    session.rounds.append(rnd)
    return rnd


def evaluate_round_gate(session: Session) -> RoundGateStatus:
    """Evaluate whether the current round can advance, degrade, or must wait."""
    rnd = session.current_round()
    if rnd is None:
        return RoundGateStatus(
            all_done=False,
            any_active=False,
            awaiting_manual=False,
            can_advance=False,
            next_action="wait",
            degraded=False,
        )

    statuses = [entry.status for entry in rnd.entries.values()]
    any_running = any(s in ("pending", "running") for s in statuses)
    awaiting_manual = any(s == "awaiting_manual" for s in statuses)
    all_done = bool(statuses) and all(s == "done" for s in statuses)
    degraded = any(s in ("error", "skipped") for s in statuses)

    if any_running or awaiting_manual:
        return RoundGateStatus(
            all_done=False,
            any_active=any_running,
            awaiting_manual=awaiting_manual,
            can_advance=False,
            next_action="wait",
            degraded=degraded,
        )

    done_aliases = [alias for alias, e in rnd.entries.items() if e.status == "done"]
    fmt = session.format_name
    r_idx = rnd.round_index

    if fmt == "Cooperation":
        if r_idx == 1:
            if len(done_aliases) >= 2:
                return RoundGateStatus(
                    all_done=all_done,
                    any_active=False,
                    awaiting_manual=False,
                    can_advance=True,
                    next_action="next_round",
                    degraded=degraded,
                    warning=(
                        f"Advancing with {len(done_aliases)} surviving seats."
                        if degraded
                        else None
                    ),
                )
            return RoundGateStatus(
                all_done=False,
                any_active=False,
                awaiting_manual=False,
                can_advance=False,
                next_action="fallback_verdict",
                degraded=True,
                warning=(
                    "Fewer than 2 seats completed Round 1; cannot run peer review. "
                    "Retry a seat, proceed straight to Verdict, or Abort & Save."
                ),
            )
        if r_idx == 2:
            if len(done_aliases) >= 1:
                return RoundGateStatus(
                    all_done=all_done,
                    any_active=False,
                    awaiting_manual=False,
                    can_advance=True,
                    next_action="next_round",
                    degraded=degraded,
                    warning=(
                        f"{len(done_aliases)} seat(s) completed Round 2."
                        if degraded
                        else None
                    ),
                )
            return RoundGateStatus(
                all_done=False,
                any_active=False,
                awaiting_manual=False,
                can_advance=False,
                next_action="fallback_verdict",
                degraded=True,
                warning=(
                    "No seats completed Round 2. Retry a seat, proceed to Verdict with "
                    "Round 1 output, or Abort & Save."
                ),
            )
        # Round 3
        if len(done_aliases) >= 1:
            return RoundGateStatus(
                all_done=all_done,
                any_active=False,
                awaiting_manual=False,
                can_advance=True,
                next_action="verdict",
                degraded=degraded,
            )
        return RoundGateStatus(
            all_done=False,
            any_active=False,
            awaiting_manual=False,
            can_advance=False,
            next_action="fallback_verdict",
            degraded=True,
            warning="Chair synthesis did not complete. Retry, proceed to Verdict, or Abort & Save.",
        )

    if fmt == "Team competition":
        if r_idx == 1:
            done_a = [
                a for a in done_aliases if session.participant_by_alias(a).team == "Team A"
            ]
            done_b = [
                a for a in done_aliases if session.participant_by_alias(a).team == "Team B"
            ]
            if done_a and done_b:
                return RoundGateStatus(
                    all_done=all_done,
                    any_active=False,
                    awaiting_manual=False,
                    can_advance=True,
                    next_action="next_round",
                    degraded=degraded,
                    warning=(
                        f"Advancing with Team A ({len(done_a)}) vs Team B ({len(done_b)})."
                        if degraded
                        else None
                    ),
                )
            return RoundGateStatus(
                all_done=False,
                any_active=False,
                awaiting_manual=False,
                can_advance=False,
                next_action="fallback_verdict",
                degraded=True,
                warning=(
                    "Both Team A and Team B need at least 1 completed Round 1 proposal "
                    "for cross-team critique. Retry, proceed to Verdict, or Abort & Save."
                ),
            )
        if r_idx == 2:
            if len(done_aliases) >= 1:
                return RoundGateStatus(
                    all_done=all_done,
                    any_active=False,
                    awaiting_manual=False,
                    can_advance=True,
                    next_action="next_round",
                    degraded=degraded,
                    warning=(
                        f"Advancing to Final answers with {len(done_aliases)} surviving seat(s)."
                        if degraded
                        else None
                    ),
                )
            return RoundGateStatus(
                all_done=False,
                any_active=False,
                awaiting_manual=False,
                can_advance=False,
                next_action="fallback_verdict",
                degraded=True,
                warning="No seats completed Round 2. Retry, proceed to Verdict, or Abort & Save.",
            )
        # Round 3
        if len(done_aliases) >= 1:
            return RoundGateStatus(
                all_done=all_done,
                any_active=False,
                awaiting_manual=False,
                can_advance=True,
                next_action="verdict",
                degraded=degraded,
            )
        return RoundGateStatus(
            all_done=False,
            any_active=False,
            awaiting_manual=False,
            can_advance=False,
            next_action="fallback_verdict",
            degraded=True,
            warning="No seats completed Final answers. Retry, proceed to Verdict, or Abort & Save.",
        )

    if fmt == "Death match":
        if r_idx == 1:
            if len(done_aliases) == 2:
                return RoundGateStatus(
                    all_done=True,
                    any_active=False,
                    awaiting_manual=False,
                    can_advance=True,
                    next_action="next_round",
                    degraded=False,
                )
            return RoundGateStatus(
                all_done=False,
                any_active=False,
                awaiting_manual=False,
                can_advance=False,
                next_action="fallback_verdict",
                degraded=True,
                warning=(
                    "Both duelists must complete Round 1 to run blind rebuttals. "
                    "Retry the failed duelist, proceed to Verdict, or Abort & Save."
                ),
            )
        # Round 2 -> Verdict directly (no Round 3 LLM round)
        if len(done_aliases) >= 1:
            return RoundGateStatus(
                all_done=all_done,
                any_active=False,
                awaiting_manual=False,
                can_advance=True,
                next_action="verdict",
                degraded=degraded,
                warning=(
                    "One duelist dropped in Round 2; proceeding to Verdict with available rebuttal."
                    if degraded
                    else None
                ),
            )
        return RoundGateStatus(
            all_done=False,
            any_active=False,
            awaiting_manual=False,
            can_advance=False,
            next_action="fallback_verdict",
            degraded=True,
            warning="No rebuttals completed. Retry, proceed to Verdict, or Abort & Save.",
        )

    raise ValueError(f"Unknown format {fmt!r}")


def submit_manual_response(session: Session, alias: str, response_text: str) -> RoundEntry:
    rnd = session.current_round()
    if rnd is None or rnd.frozen:
        raise RuntimeError("Cannot submit response to a frozen or missing round.")
    entry = rnd.entries[alias]
    cleaned = response_text.strip()
    if not cleaned:
        raise ValueError("Response cannot be empty.")
    entry.response = cleaned
    entry.error = None
    entry.skipped = False
    entry.status = "done"
    return entry


def skip_seat_in_round(session: Session, alias: str) -> RoundEntry:
    rnd = session.current_round()
    if rnd is None or rnd.frozen:
        raise RuntimeError("Cannot skip a seat in a frozen or missing round.")
    entry = rnd.entries[alias]
    entry.status = "skipped"
    entry.skipped = True
    entry.error = None
    return entry


def reset_seat_for_retry(session: Session, alias: str) -> RoundEntry:
    rnd = session.current_round()
    if rnd is None or rnd.frozen:
        raise RuntimeError("Cannot retry a seat in a frozen or missing round.")
    entry = rnd.entries[alias]
    participant = session.participant_by_alias(alias)
    entry.error = None
    entry.skipped = False
    entry.response = ""
    entry.duration_ms = 0
    entry.status = "awaiting_manual" if participant.seat.kind == "manual" else "pending"
    return entry


def prepare_judge(session: Session) -> JudgeState:
    """Build Aj Pop's blind prompt from completed rounds and ready the judge seat."""
    if session.judge is None:
        raise ValueError("Session has no Aj Pop judge seat configured.")
    judge = session.judge
    prompt = build_judge_prompt(session)
    judge.prompt = prompt
    judge.prompt_sha256 = prompt_sha256(prompt)
    judge.response = ""
    judge.error = None
    judge.duration_ms = 0
    judge.recommendation = JudgeRecommendation()
    judge.status = "awaiting_manual" if judge.seat.kind == "manual" else "pending"
    return judge


def submit_manual_judge_response(session: Session, response_text: str) -> JudgeState:
    if session.judge is None:
        raise ValueError("Session has no Aj Pop judge seat configured.")
    if session.revealed:
        raise RuntimeError("Cannot submit Aj Pop ruling after verdict reveal.")
    cleaned = response_text.strip()
    if not cleaned:
        raise ValueError("Aj Pop response cannot be empty.")
    judge = session.judge
    judge.response = cleaned
    judge.error = None
    judge.status = "done"
    judge.recommendation = parse_judge_recommendation(cleaned, session)
    return judge


def skip_judge(session: Session) -> JudgeState:
    if session.judge is None:
        raise ValueError("Session has no Aj Pop judge seat configured.")
    judge = session.judge
    judge.status = "skipped"
    judge.error = None
    return judge


def reset_judge_for_retry(session: Session) -> JudgeState:
    if session.judge is None:
        raise ValueError("Session has no Aj Pop judge seat configured.")
    if session.revealed:
        raise RuntimeError("Cannot retry Aj Pop after verdict reveal.")
    return prepare_judge(session)


def cast_verdict(
    session: Session,
    *,
    kind: str,
    winner_aliases: list[str] | None = None,
    winner_team: str | None = None,
    notes: str = "",
) -> VerdictRecord:
    """Lock the verdict and perform the one-way blind reveal."""
    if kind not in VERDICT_KINDS:
        raise ValueError(f"Invalid verdict kind: {kind!r}")
    if session.rounds:
        last = session.rounds[-1]
        last.frozen = True
        if last.completed_at is None:
            last.completed_at = now_iso()
    ts = now_iso()
    verdict = VerdictRecord(
        kind=kind,
        winner_aliases=list(winner_aliases or []),
        winner_team=winner_team,
        notes=notes.strip(),
        revealed_at=ts,
    )
    session.verdict = verdict
    session.completed_at = ts
    session.revealed = True
    return verdict


# ---------------------------------------------------------------------------
# Transport adapters (Ollama, API [Gemini/OpenAI-compat/Anthropic], CLI)
# ---------------------------------------------------------------------------


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: float,
    *,
    secrets_to_redact: Iterable[str | None] = (),
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with opener(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace").strip()[:300]
        except Exception:
            pass
        detail = f"HTTP {exc.code} {exc.reason}"
        if body:
            detail = f"{detail}: {body}"
        raise TransportError(redact_secrets(detail, secrets_to_redact)) from exc
    except urllib.error.URLError as exc:
        raise TransportError(
            redact_secrets(f"Connection failed: {exc.reason}", secrets_to_redact)
        ) from exc
    except TimeoutError as exc:
        raise TransportError(f"Request timed out after {timeout}s") from exc
    except OSError as exc:
        raise TransportError(redact_secrets(str(exc), secrets_to_redact)) from exc

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TransportError(f"Invalid JSON response: {exc}") from exc
    if not isinstance(parsed, dict):
        raise TransportError("Unexpected non-object JSON response.")
    return parsed


def call_ollama(
    seat: SeatConfig,
    prompt: str,
    timeout: float,
    *,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    endpoint = seat.endpoint.rstrip("/")
    reply = _http_post_json(
        f"{endpoint}/api/chat",
        {
            "model": seat.model,
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
        },
        {},
        timeout,
        opener=opener,
    )
    message = reply.get("message")
    content = message.get("content", "") if isinstance(message, dict) else ""
    text = (content or "").strip()
    if not text:
        raise TransportError("Ollama returned an empty response.")
    return text


def call_api(
    seat: SeatConfig,
    prompt: str,
    timeout: float,
    *,
    env: Mapping[str, str] | None = None,
    secret_resolver: Callable[..., SecretResolution] = resolve_api_key,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    resolution = secret_resolver(seat, env=env)
    if not resolution.ok or not resolution.secret:
        raise TransportError(resolution.error or f"Missing API key for {seat.name}")
    api_key = resolution.secret
    provider = seat.provider

    if provider == "gemini":
        base = seat.base_url.strip().rstrip("/")
        if base and "/openai" in base.lower():
            reply = _http_post_json(
                f"{base}/chat/completions",
                {
                    "model": seat.model,
                    "messages": [{"role": "user", "content": prompt}],
                },
                {"Authorization": f"Bearer {api_key}"},
                timeout,
                secrets_to_redact=(api_key,),
                opener=opener,
            )
            choices = reply.get("choices") or []
            msg = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
            text = (msg.get("content") or "").strip()
        else:
            api_base = base or DEFAULT_GEMINI_BASE_URL
            url = f"{api_base}/models/{seat.model}:generateContent"
            reply = _http_post_json(
                url,
                {"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
                {"x-goog-api-key": api_key},
                timeout,
                secrets_to_redact=(api_key,),
                opener=opener,
            )
            candidates = reply.get("candidates") or []
            parts = (
                candidates[0].get("content", {}).get("parts", [])
                if candidates and isinstance(candidates[0], dict)
                else []
            )
            text = "".join(
                p.get("text", "") for p in parts if isinstance(p, dict)
            ).strip()
    elif provider == "openai_compat":
        base = seat.base_url.strip().rstrip("/") or DEFAULT_OPENAI_BASE_URL
        reply = _http_post_json(
            f"{base}/chat/completions",
            {
                "model": seat.model,
                "messages": [{"role": "user", "content": prompt}],
            },
            {"Authorization": f"Bearer {api_key}"},
            timeout,
            secrets_to_redact=(api_key,),
            opener=opener,
        )
        choices = reply.get("choices") or []
        msg = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
        text = (msg.get("content") or "").strip()
    elif provider == "anthropic":
        base = seat.base_url.strip().rstrip("/") or DEFAULT_ANTHROPIC_BASE_URL
        url = f"{base}/messages" if base.endswith("/v1") else f"{base}/v1/messages"
        reply = _http_post_json(
            url,
            {
                "model": seat.model,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
            },
            {
                "x-api-key": api_key,
                "anthropic-version": ANTHROPIC_VERSION,
            },
            timeout,
            secrets_to_redact=(api_key,),
            opener=opener,
        )
        blocks = reply.get("content") or []
        text = "".join(
            b.get("text", "")
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text"
        ).strip()
    else:
        raise TransportError(f"Unsupported API provider: {provider!r}")

    if not text:
        raise TransportError(f"{seat.name} API returned an empty response.")
    return text


def build_cli_invocation(
    seat: SeatConfig,
    prompt: str,
    skills: list[Skill],
    *,
    write_enabled: bool = False,
) -> tuple[list[str], str | None]:
    """Build (argv, stdin_text) for a CLI seat."""
    template = list(seat.command)
    if not template:
        raise TransportError(f"CLI seat {seat.name} has an empty command.")

    if write_enabled:
        binary = Path(template[0]).name
        if binary == "droid" and "--auto" not in template:
            # Droid exec is read-only unless --auto is explicitly provided.
            insert_at = 2 if len(template) >= 2 and template[1] == "exec" else 1
            template = template[:insert_at] + ["--auto", "medium"] + template[insert_at:]

    if seat.skill_delivery == "flag" and skills:
        flag_args: list[str] = []
        for skill in skills:
            flag_args.extend(["--skill", str(skill.path)])
        prompt_idx = next(
            (i for i, part in enumerate(template) if "{prompt}" in part), None
        )
        if prompt_idx is not None:
            template = template[:prompt_idx] + flag_args + template[prompt_idx:]
        else:
            template = template + flag_args

    uses_placeholder = any("{prompt}" in part for part in template)
    argv: list[str] = []
    for part in template:
        if seat.model:
            part = part.replace("{model}", seat.model)
        if "{prompt}" in part:
            part = part.replace("{prompt}", prompt)
        argv.append(part)

    stdin_text = None if uses_placeholder else prompt
    return argv, stdin_text


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
    except OSError:
        return
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass


def call_cli(
    seat: SeatConfig,
    prompt: str,
    timeout: float,
    *,
    workspace_path: str,
    skills: list[Skill] | None = None,
    write_enabled: bool = False,
    cancel_event: threading.Event | None = None,
    register_proc: Callable[[subprocess.Popen[str]], None] | None = None,
    unregister_proc: Callable[[subprocess.Popen[str]], None] | None = None,
    popen_factory: Callable[..., subprocess.Popen[str]] = subprocess.Popen,
) -> tuple[str, list[str], int]:
    """Run a CLI agent subprocess with clean timeout & cancellation handling.

    Returns (stdout_text, argv, exit_code). Raises TransportError on failure.
    """
    argv, stdin_text = build_cli_invocation(
        seat, prompt, list(skills or []), write_enabled=write_enabled
    )

    scratch: tempfile.TemporaryDirectory[str] | None = None
    try:
        if write_enabled or seat.workspace_mode == "readonly":
            cwd = str(Path(workspace_path).expanduser())
        else:
            scratch = tempfile.TemporaryDirectory(prefix="kawiilwm-council-cli-")
            cwd = scratch.name

        try:
            proc = popen_factory(
                argv,
                cwd=cwd,
                stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            raise TransportError(f"Failed to launch {argv[0]}: {exc}") from exc

        if register_proc is not None:
            register_proc(proc)
        try:
            if stdin_text is not None and proc.stdin is not None:
                try:
                    proc.stdin.write(stdin_text)
                    proc.stdin.close()
                except OSError:
                    pass

            deadline = time.monotonic() + timeout
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    _terminate_process(proc)
                    raise TransportError("Cancelled.")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _terminate_process(proc)
                    raise TransportError(
                        f"{argv[0]} timed out after {int(timeout)}s."
                    )
                try:
                    stdout, stderr = proc.communicate(timeout=min(0.2, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if unregister_proc is not None:
                unregister_proc(proc)

        exit_code = proc.returncode if proc.returncode is not None else -1
        if exit_code != 0:
            err_msg = (stderr or stdout or "").strip()[:400]
            raise TransportError(
                f"{argv[0]} exited {exit_code}" + (f": {err_msg}" if err_msg else ""),
                exit_code=exit_code,
            )
        text = (stdout or "").strip()
        if not text:
            raise TransportError(f"{argv[0]} produced empty output.")
        return text, argv, exit_code
    finally:
        if scratch is not None:
            scratch.cleanup()


# ---------------------------------------------------------------------------
# Concurrent Round Runner
# ---------------------------------------------------------------------------


class RoundRunner:
    """Executes automated seats concurrently with clean cancellation & callbacks."""

    def __init__(
        self,
        *,
        opener: Callable[..., Any] = urllib.request.urlopen,
        popen_factory: Callable[..., subprocess.Popen[str]] = subprocess.Popen,
        secret_resolver: Callable[..., SecretResolution] = resolve_api_key,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self._opener = opener
        self._popen_factory = popen_factory
        self._secret_resolver = secret_resolver
        self._env = env
        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._active_procs: set[subprocess.Popen[str]] = set()
        self._executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="council")
        self._closed = False

    def _register_proc(self, proc: subprocess.Popen[str]) -> None:
        with self._lock:
            self._active_procs.add(proc)

    def _unregister_proc(self, proc: subprocess.Popen[str]) -> None:
        with self._lock:
            self._active_procs.discard(proc)

    def reset_cancel(self) -> None:
        self._cancel_event.clear()

    def cancel_all(self) -> None:
        """Signal cancellation and terminate any running CLI subprocesses."""
        self._cancel_event.set()
        with self._lock:
            procs = list(self._active_procs)
        for proc in procs:
            _terminate_process(proc)

    def shutdown(self) -> None:
        self.cancel_all()
        if not self._closed:
            self._closed = True
            self._executor.shutdown(wait=False, cancel_futures=True)

    def start_round_workers(
        self,
        session: Session,
        on_update: Callable[[int, str], None],
        *,
        only_alias: str | None = None,
    ) -> list[Any]:
        """Launch background workers for pending automated seats in current round."""
        rnd = session.current_round()
        if rnd is None or rnd.frozen:
            return []
        self.reset_cancel()
        futures = []
        for alias, entry in rnd.entries.items():
            if only_alias is not None and alias != only_alias:
                continue
            participant = session.participant_by_alias(alias)
            if participant.seat.kind == "manual":
                continue
            if entry.status not in ("pending",):
                continue
            entry.status = "running"
            on_update(rnd.round_index, alias)
            fut = self._executor.submit(
                self._run_seat_worker, session, rnd, participant, entry, on_update
            )
            futures.append(fut)
        return futures

    def _run_seat_worker(
        self,
        session: Session,
        rnd: RoundState,
        participant: Participant,
        entry: RoundEntry,
        on_update: Callable[[int, str], None],
    ) -> None:
        start = time.monotonic()
        seat = participant.seat
        timeout = float(seat.effective_timeout(session.general))
        skills = session.skill_catalog.resolve_ids(participant.active_skills)
        try:
            if seat.kind == "ollama":
                text = call_ollama(seat, entry.prompt, timeout, opener=self._opener)
            elif seat.kind == "api":
                text = call_api(
                    seat,
                    entry.prompt,
                    timeout,
                    env=self._env,
                    secret_resolver=self._secret_resolver,
                    opener=self._opener,
                )
            elif seat.kind == "cli":
                text, _argv, _code = call_cli(
                    seat,
                    entry.prompt,
                    timeout,
                    workspace_path=session.workspace_path,
                    skills=skills,
                    write_enabled=False,
                    cancel_event=self._cancel_event,
                    register_proc=self._register_proc,
                    unregister_proc=self._unregister_proc,
                    popen_factory=self._popen_factory,
                )
            else:
                raise TransportError(f"Unsupported automated seat kind: {seat.kind!r}")
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            if not rnd.frozen:
                entry.duration_ms = elapsed_ms
                entry.error = str(exc)
                entry.status = "error"
                on_update(rnd.round_index, entry.alias)
            return

        elapsed_ms = int((time.monotonic() - start) * 1000)
        if not rnd.frozen:
            entry.duration_ms = elapsed_ms
            entry.response = text
            entry.error = None
            entry.status = "done"
            on_update(rnd.round_index, entry.alias)

    def start_judge_worker(
        self,
        session: Session,
        on_update: Callable[[], None],
    ) -> Any | None:
        """Launch a background worker for an automated Aj Pop blind judge seat."""
        judge = session.judge
        if judge is None or session.revealed:
            return None
        if judge.seat.kind == "manual" or judge.status != "pending":
            return None
        if not judge.prompt:
            prepare_judge(session)
        self.reset_cancel()
        judge.status = "running"
        on_update()
        return self._executor.submit(self._run_judge_worker, session, judge, on_update)

    def _run_judge_worker(
        self,
        session: Session,
        judge: JudgeState,
        on_update: Callable[[], None],
    ) -> None:
        start = time.monotonic()
        seat = judge.seat
        timeout = float(seat.effective_timeout(session.general))
        skills = session.skill_catalog.resolve_ids(judge.active_skills)
        try:
            if seat.kind == "ollama":
                text = call_ollama(seat, judge.prompt, timeout, opener=self._opener)
            elif seat.kind == "api":
                text = call_api(
                    seat,
                    judge.prompt,
                    timeout,
                    env=self._env,
                    secret_resolver=self._secret_resolver,
                    opener=self._opener,
                )
            elif seat.kind == "cli":
                text, _argv, _code = call_cli(
                    seat,
                    judge.prompt,
                    timeout,
                    workspace_path=session.workspace_path,
                    skills=skills,
                    write_enabled=False,
                    cancel_event=self._cancel_event,
                    register_proc=self._register_proc,
                    unregister_proc=self._unregister_proc,
                    popen_factory=self._popen_factory,
                )
            else:
                raise TransportError(f"Unsupported automated seat kind: {seat.kind!r}")
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            if not session.revealed:
                judge.duration_ms = elapsed_ms
                judge.error = str(exc)
                judge.status = "error"
                on_update()
            return

        elapsed_ms = int((time.monotonic() - start) * 1000)
        if not session.revealed:
            judge.duration_ms = elapsed_ms
            judge.response = text
            judge.error = None
            judge.recommendation = parse_judge_recommendation(text, session)
            judge.status = "done"
            on_update()

    def run_post_verdict_apply(
        self,
        session: Session,
        cli_seat: SeatConfig,
        accepted_text: str,
        *,
        active_skills: list[str] | None = None,
        on_complete: Callable[[PostVerdictApplyRecord], None] | None = None,
    ) -> Any:
        """Run a write-enabled CLI handoff after explicit post-verdict confirmation."""
        prompt = build_post_verdict_apply_prompt(
            session, cli_seat, accepted_text, active_skills=active_skills
        )
        skills = session.skill_catalog.resolve_ids(
            active_skills if active_skills is not None else cli_seat.default_skills
        )
        timeout = float(cli_seat.effective_timeout(session.general))

        def _worker() -> PostVerdictApplyRecord:
            argv_preview, _ = build_cli_invocation(
                cli_seat, "<prompt>", skills, write_enabled=True
            )
            try:
                stdout, _argv, code = call_cli(
                    cli_seat,
                    prompt,
                    timeout,
                    workspace_path=session.workspace_path,
                    skills=skills,
                    write_enabled=True,
                    cancel_event=self._cancel_event,
                    register_proc=self._register_proc,
                    unregister_proc=self._unregister_proc,
                    popen_factory=self._popen_factory,
                )
                record = PostVerdictApplyRecord(
                    triggered=True,
                    seat_id=cli_seat.id,
                    command=argv_preview,
                    exit_code=code,
                    output=stdout,
                )
            except TransportError as exc:
                record = PostVerdictApplyRecord(
                    triggered=True,
                    seat_id=cli_seat.id,
                    command=argv_preview,
                    exit_code=exc.exit_code if exc.exit_code is not None else 1,
                    output=str(exc),
                )
            except Exception as exc:
                record = PostVerdictApplyRecord(
                    triggered=True,
                    seat_id=cli_seat.id,
                    command=argv_preview,
                    exit_code=1,
                    output=str(exc),
                )
            session.post_verdict_apply = record
            if on_complete is not None:
                on_complete(record)
            return record

        return self._executor.submit(_worker)


# ---------------------------------------------------------------------------
# Archive (.json & .md) atomic persistence
# ---------------------------------------------------------------------------


def _atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


@functools.lru_cache(maxsize=1)
def load_tzolkin():
    """Load the calendar from components/tzolkin without touching sys.path."""
    path = Path(__file__).resolve().parent.parent / "tzolkin" / "tzolkin.py"
    spec = importlib.util.spec_from_file_location("kawiilwm_tzolkin", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Fixed English names: GTK sets the process locale, which would change %A/%B.
_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)


def calendar_header_lines(label: str, stamp: Any) -> list[str]:
    """Return the Gregorian and written Maya date lines for an ISO timestamp.

    The Maya date uses the session's own local civil date (GMT 584283).
    Missing or malformed timestamps produce no lines.
    """
    try:
        moment = datetime.fromisoformat(str(stamp))
        maya = load_tzolkin().written_date(moment.date())
    except (ValueError, ImportError, OSError):
        return []
    weekday = _WEEKDAYS[moment.weekday()]
    month = _MONTHS[moment.month - 1]
    gregorian = f"{weekday} {moment.day} {month} {moment.year} · {moment:%H:%M}"
    offset = moment.strftime("%z")
    if offset:
        gregorian += f" (UTC{offset[:3]}:{offset[3:]})"
    return [
        f"- **{label} (Gregorian):** {gregorian}",
        f"- **{label} (Maya):** {maya}",
    ]


def render_session_markdown(data: Mapping[str, Any]) -> str:
    """Render the readable Markdown folio from canonical session JSON data."""
    participants = data.get("participants", [])
    by_alias = {p["alias"]: p for p in participants if isinstance(p, Mapping)}

    lines: list[str] = [
        f"# Popol Nah Session — {data.get('session_id', '')}",
        "",
        *calendar_header_lines("Convened", data.get("created_at")),
        *calendar_header_lines("Closed", data.get("completed_at")),
        "- **Calendar:** Long Count · Tzolk’in · Haab’ (GMT 584283 correlation)",
        "",
        f"- **Format:** {data.get('format', '')}",
        f"- **Date:** {data.get('created_at', '')}",
        f"- **Blind:** {'Yes' if data.get('blind_review') else 'No'}",
        f"- **Workspace:** `{data.get('workspace_path', '')}`",
        "",
        "## Shared brief",
        "",
        str(data.get("brief", "")),
        "",
        "## Participants (Post-Reveal)",
        "",
        "| Alias | Team | Seat | Kind | Model | Skills |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for p in participants:
        skills_str = ", ".join(p.get("active_skills") or []) or "(none)"
        lines.append(
            f"| {p.get('alias', '')} | {p.get('team') or '—'} | "
            f"{p.get('seat_name', '')} | {p.get('kind', '')} | "
            f"{p.get('model') or '—'} | {skills_str} |"
        )

    for rnd in data.get("rounds", []):
        lines.extend(
            [
                "",
                f"## Round {rnd.get('round_index')} — {rnd.get('stage_name', '')}",
            ]
        )
        for entry in rnd.get("entries", []):
            alias = entry.get("alias", "")
            p = by_alias.get(alias, {})
            seat_name = p.get("seat_name", alias)
            skills_str = ", ".join(p.get("active_skills") or []) or "no skills"
            lines.extend(["", f"### {alias} ({seat_name} · {skills_str})", ""])
            status = entry.get("status", "")
            if status == "done":
                lines.append(str(entry.get("response", "")))
            elif status == "skipped":
                lines.append("*(Skipped)*")
            elif status == "error":
                lines.append(f"*(Error: {entry.get('error') or 'unknown error'})*")
            else:
                lines.append(f"*(Status: {status})*")

    aj_pop = data.get("aj_pop")
    if isinstance(aj_pop, Mapping):
        j_name = aj_pop.get("seat_name", "")
        j_model = aj_pop.get("model") or aj_pop.get("kind", "")
        j_skills = ", ".join(aj_pop.get("active_skills") or []) or "no skills"
        j_status = aj_pop.get("status", "")
        lines.extend(
            [
                "",
                "## Aj Pop (Blind Judge)",
                "",
                f"- **Judge seat:** {j_name} (`{j_model}` · {j_skills})",
                f"- **Status:** `{j_status}`",
            ]
        )
        rec = aj_pop.get("recommendation") or {}
        if isinstance(rec, Mapping) and rec.get("kind"):
            rec_parts = [f"`{rec.get('kind')}`"]
            if rec.get("winner_aliases"):
                rec_parts.append(", ".join(rec["winner_aliases"]))
            if rec.get("winner_team"):
                rec_parts.append(str(rec["winner_team"]))
            lines.append(f"- **Recommended verdict:** {' · '.join(rec_parts)}")
            if rec.get("summary"):
                lines.append(f"- **Summary:** {rec['summary']}")
        lines.append("")
        if j_status == "done":
            lines.append(str(aj_pop.get("response", "")))
        elif j_status == "skipped":
            lines.append("*(Skipped)*")
        elif j_status == "error":
            lines.append(f"*(Error: {aj_pop.get('error') or 'unknown error'})*")
        else:
            lines.append(f"*(Status: {j_status})*")

    verdict = data.get("verdict") or {}
    lines.extend(["", "## Verdict & Notes", ""])
    lines.append(f"- **Verdict kind:** `{verdict.get('kind', 'aborted')}`")
    winners = verdict.get("winner_aliases") or []
    if winners:
        resolved = [
            f"{a} ({by_alias[a]['seat_name']})" if a in by_alias else a
            for a in winners
        ]
        lines.append(f"- **Winner(s):** {', '.join(resolved)}")
    if verdict.get("winner_team"):
        lines.append(f"- **Winning team:** {verdict['winner_team']}")
    if verdict.get("revealed_at"):
        lines.append(f"- **Revealed at:** {verdict['revealed_at']}")
    notes = (verdict.get("notes") or "").strip()
    lines.append("")
    lines.append(notes if notes else "*(No verdict notes recorded.)*")

    apply_info = data.get("post_verdict_apply") or {}
    if apply_info.get("triggered"):
        lines.extend(
            [
                "",
                "## Post-Verdict Apply",
                "",
                f"- **Seat ID:** `{apply_info.get('seat_id')}`",
                f"- **Command:** `{' '.join(apply_info.get('command') or [])}`",
                f"- **Exit code:** `{apply_info.get('exit_code')}`",
            ]
        )

    return "\n".join(lines) + "\n"


def save_session_archive(
    session: Session,
    *,
    archive_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Save canonical JSON and Markdown folio atomically to archive_dir."""
    target_dir = (
        Path(archive_dir).expanduser()
        if archive_dir is not None
        else resolve_archive_dir(session.general)
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    if session.archive_json_path is not None and session.archive_md_path is not None:
        json_path = session.archive_json_path
        md_path = session.archive_md_path
    else:
        base_stem = session.session_id
        candidate = base_stem
        suffix = 2
        while (target_dir / f"{candidate}.json").exists() or (
            target_dir / f"{candidate}.md"
        ).exists():
            candidate = f"{base_stem}-{suffix}"
            suffix += 1
        session.session_id = candidate
        json_path = target_dir / f"{candidate}.json"
        md_path = target_dir / f"{candidate}.md"
        session.archive_json_path = json_path
        session.archive_md_path = md_path

    data = session.to_archive_dict()
    json_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    md_text = render_session_markdown(data)

    _atomic_write_text(json_path, json_text)
    _atomic_write_text(md_path, md_text)
    return json_path, md_path


# ---------------------------------------------------------------------------
# Blind Leaderboard & Session History Aggregator
# ---------------------------------------------------------------------------


@dataclass
class LeaderboardRow:
    key: str
    label: str
    wins: int = 0
    ties: int = 0
    losses: int = 0
    eligible_sessions: int = 0
    consensus_count: int = 0

    @property
    def win_rate(self) -> float:
        if self.eligible_sessions == 0:
            return 0.0
        return (self.wins + 0.5 * self.ties) / self.eligible_sessions

    @property
    def low_sample(self) -> bool:
        return self.eligible_sessions < LOW_SAMPLE_THRESHOLD


@dataclass
class SessionSummary:
    session_id: str
    created_at: str
    format_name: str
    blind_review: bool
    verdict_kind: str
    brief_preview: str
    json_path: Path
    md_path: Path | None


@dataclass
class LeaderboardReport:
    group_by: str
    rows: list[LeaderboardRow] = field(default_factory=list)
    total_sessions: int = 0
    eligible_blind_sessions: int = 0
    consensus_sessions: int = 0
    excluded_sessions: int = 0
    corrupt_files: int = 0
    recent_sessions: list[SessionSummary] = field(default_factory=list)


def _is_valid_archive_record(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if data.get("schema_version") != ARCHIVE_SCHEMA_VERSION:
        return False
    required = ("session_id", "format", "blind_review", "participants", "rounds", "verdict")
    if any(k not in data for k in required):
        return False
    if not isinstance(data["participants"], list) or not isinstance(data["rounds"], list):
        return False
    if not isinstance(data["verdict"], dict):
        return False
    return True


def aggregate_leaderboard(
    archive_dir: Path | str,
    *,
    group_by: str = "seat_model",
    format_filter: str | None = None,
) -> LeaderboardReport:
    """Read archive JSON files and compute blind leaderboard + session history."""
    if group_by not in ("seat_model", "skill_set", "format"):
        raise ValueError(f"Unsupported group_by: {group_by!r}")

    report = LeaderboardReport(group_by=group_by)
    directory = Path(archive_dir).expanduser()
    if not directory.is_dir():
        return report

    buckets: dict[str, LeaderboardRow] = {}
    summaries: list[SessionSummary] = []

    for json_file in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(json_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            report.corrupt_files += 1
            continue
        if not _is_valid_archive_record(raw):
            report.corrupt_files += 1
            continue

        fmt = str(raw.get("format", ""))
        blind = bool(raw.get("blind_review", False))
        verdict = raw["verdict"]
        verdict_kind = str(verdict.get("kind", "aborted"))

        md_candidate = json_file.with_suffix(".md")
        brief_text = str(raw.get("brief", "")).strip().splitlines()
        brief_preview = (brief_text[0] if brief_text else "")[:90]
        summaries.append(
            SessionSummary(
                session_id=str(raw["session_id"]),
                created_at=str(raw.get("created_at", "")),
                format_name=fmt,
                blind_review=blind,
                verdict_kind=verdict_kind,
                brief_preview=brief_preview,
                json_path=json_file,
                md_path=md_candidate if md_candidate.is_file() else None,
            )
        )

        if format_filter and fmt != format_filter:
            continue

        report.total_sessions += 1

        # Determine Round 1 completed aliases
        r1_done_aliases: set[str] = set()
        for rnd in raw["rounds"]:
            if isinstance(rnd, dict) and rnd.get("round_index") == 1:
                for entry in rnd.get("entries", []):
                    if isinstance(entry, dict) and entry.get("status") == "done":
                        r1_done_aliases.add(str(entry.get("alias", "")))
                break

        participants = [
            p
            for p in raw["participants"]
            if isinstance(p, dict) and str(p.get("alias", "")) in r1_done_aliases
        ]

        def bucket_for(p: Mapping[str, Any]) -> LeaderboardRow:
            if group_by == "seat_model":
                seat_id = str(p.get("seat_id", "unknown"))
                seat_name = str(p.get("seat_name") or seat_id)
                model = str(p.get("model") or "")
                key = f"{seat_id}::{model}"
                label = f"{seat_name} · {model}" if model else f"{seat_name} ({p.get('kind', '')})"
            elif group_by == "skill_set":
                skills = sorted(str(s) for s in (p.get("active_skills") or []))
                key = ",".join(skills) if skills else "(none)"
                label = ", ".join(skills) if skills else "(none)"
            else:
                key = fmt
                label = fmt
            if key not in buckets:
                buckets[key] = LeaderboardRow(key=key, label=label)
            return buckets[key]

        if not blind or verdict_kind == "aborted":
            report.excluded_sessions += 1
            continue

        if verdict_kind == "consensus":
            report.consensus_sessions += 1
            seen_keys: set[str] = set()
            for p in participants:
                row = bucket_for(p)
                if row.key not in seen_keys:
                    row.consensus_count += 1
                    seen_keys.add(row.key)
            continue

        if verdict_kind not in BLIND_WINRATE_VERDICTS:
            report.excluded_sessions += 1
            continue

        report.eligible_blind_sessions += 1
        winner_aliases = {str(a) for a in (verdict.get("winner_aliases") or [])}
        winner_team = verdict.get("winner_team")

        for p in participants:
            row = bucket_for(p)
            alias = str(p.get("alias", ""))
            team = p.get("team")
            row.eligible_sessions += 1
            if verdict_kind == "winner_seat":
                if alias in winner_aliases:
                    row.wins += 1
                else:
                    row.losses += 1
            elif verdict_kind == "winner_team":
                if winner_team and team == winner_team:
                    row.wins += 1
                else:
                    row.losses += 1
            elif verdict_kind == "tie":
                if alias in winner_aliases:
                    row.ties += 1
                else:
                    row.losses += 1

    report.rows = sorted(
        buckets.values(),
        key=lambda r: (
            r.eligible_sessions == 0,
            -r.win_rate,
            -r.eligible_sessions,
            r.label.lower(),
        ),
    )
    report.recent_sessions = sorted(
        summaries, key=lambda s: s.created_at, reverse=True
    )
    return report
