"""Configuration, skill discovery, and secret resolution for The Council."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
from typing import Any, Callable, Iterable, Mapping

SCHEMA_VERSION = 1

FORMATS = ("Cooperation", "Team competition", "Death match")
THEMES = ("living", "dead")
SEAT_KINDS = ("ollama", "api", "cli", "manual")
API_PROVIDERS = ("gemini", "openai_compat", "anthropic")
WORKSPACE_MODES = ("readonly", "none")
SKILL_DELIVERIES = ("prompt", "flag")

DEFAULT_ARCHIVE_DIR = "~/.local/share/kawiilwm/council/sessions"
DEFAULT_TIMEOUT_SECONDS = 180
MIN_TIMEOUT_SECONDS = 10
MAX_TIMEOUT_SECONDS = 1800
DEFAULT_OLLAMA_ENDPOINT = "http://127.0.0.1:11434"
DEFAULT_SKILL_ROOTS = (
    "~/.config/kawiilwm/council/skills",
    "~/.agents/skills",
)
SKILL_WARN_BYTES = 16384  # 16 KiB
KEYRING_SERVICE = "kawiilwm-council"
SEAT_ID_RE = re.compile(r"^[a-z0-9_-]+$")


class ConfigError(ValueError):
    """Raised when council config.toml cannot be parsed or fails validation."""

    def __init__(
        self,
        message: str,
        *,
        path: Path | None = None,
        line: int | None = None,
        col: int | None = None,
        is_toml_syntax: bool = False,
    ) -> None:
        super().__init__(message)
        self.path = path
        self.line = line
        self.col = col
        self.is_toml_syntax = is_toml_syntax


@dataclass
class GeneralConfig:
    default_format: str = "Cooperation"
    blind_review: bool = True
    archive_dir: str = DEFAULT_ARCHIVE_DIR
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    skill_roots: list[str] = field(default_factory=lambda: list(DEFAULT_SKILL_ROOTS))
    default_judge_seat_id: str = ""
    theme: str = "living"


@dataclass
class SeatConfig:
    id: str
    name: str
    kind: str
    access_label: str = ""
    enabled: bool = True
    default_skills: list[str] = field(default_factory=list)
    system_prompt: str = ""
    timeout_seconds: int | None = None
    # Ollama
    endpoint: str = DEFAULT_OLLAMA_ENDPOINT
    model: str = ""
    # API
    provider: str = ""
    base_url: str = ""
    api_key_env: str = ""
    api_key_keyring: str = ""
    # CLI
    command: list[str] = field(default_factory=list)
    workspace_mode: str = "readonly"
    skill_delivery: str = "prompt"

    def effective_timeout(self, general: GeneralConfig) -> int:
        if self.timeout_seconds is not None:
            return self.timeout_seconds
        return general.timeout_seconds


@dataclass
class CouncilConfig:
    version: int = SCHEMA_VERSION
    general: GeneralConfig = field(default_factory=GeneralConfig)
    seats: list[SeatConfig] = field(default_factory=list)

    def seat_by_id(self, seat_id: str) -> SeatConfig | None:
        for seat in self.seats:
            if seat.id == seat_id:
                return seat
        return None

    def enabled_seats(self) -> list[SeatConfig]:
        return [seat for seat in self.seats if seat.enabled]


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    description: str
    body: str
    path: Path
    root: Path
    size_bytes: int


@dataclass(frozen=True)
class SkillDuplicateWarning:
    skill_id: str
    kept_path: Path
    shadowed_path: Path


@dataclass
class SkillCatalog:
    skills: dict[str, Skill] = field(default_factory=dict)
    warnings: list[SkillDuplicateWarning] = field(default_factory=list)

    def get(self, skill_id: str) -> Skill | None:
        return self.skills.get(skill_id)

    def resolve_ids(self, skill_ids: Iterable[str]) -> list[Skill]:
        resolved: list[Skill] = []
        seen: set[str] = set()
        for sid in skill_ids:
            if sid in seen:
                continue
            seen.add(sid)
            skill = self.skills.get(sid)
            if skill is not None:
                resolved.append(skill)
        return resolved

    def combined_size_bytes(self, skill_ids: Iterable[str]) -> int:
        return sum(skill.size_bytes for skill in self.resolve_ids(skill_ids))

    def is_oversized(self, skill_ids: Iterable[str]) -> bool:
        return self.combined_size_bytes(skill_ids) > SKILL_WARN_BYTES

    def oversized_warning(self, skill_ids: Iterable[str]) -> str | None:
        total = self.combined_size_bytes(skill_ids)
        if total <= SKILL_WARN_BYTES:
            return None
        kib = total / 1024.0
        if kib >= 100 or abs(kib - round(kib)) < 0.05:
            return f"Large skill payload: {round(kib)} KiB"
        return f"Large skill payload: {kib:.1f} KiB"

    def duplicate_map(self) -> dict[str, list[SkillDuplicateWarning]]:
        mapping: dict[str, list[SkillDuplicateWarning]] = {}
        for warning in self.warnings:
            mapping.setdefault(warning.skill_id, []).append(warning)
        return mapping


@dataclass(frozen=True)
class SecretResolution:
    ok: bool
    secret: str | None = None
    source: str | None = None
    error: str | None = None
    setup_hints: tuple[str, ...] = ()

    def __repr__(self) -> str:
        redacted = "<redacted>" if self.secret else None
        return (
            f"SecretResolution(ok={self.ok!r}, secret={redacted!r}, "
            f"source={self.source!r}, error={self.error!r}, "
            f"setup_hints={self.setup_hints!r})"
        )


def default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "kawiilwm" / "council" / "config.toml"


def resolve_archive_dir(general: GeneralConfig) -> Path:
    raw = (general.archive_dir or DEFAULT_ARCHIVE_DIR).strip()
    if raw == DEFAULT_ARCHIVE_DIR:
        xdg = os.environ.get("XDG_DATA_HOME", "").strip()
        if xdg:
            return Path(xdg) / "kawiilwm" / "council" / "sessions"
    return Path(raw).expanduser()


def default_seats() -> list[SeatConfig]:
    """Return the 9 default seats matching the original prototype."""
    return [
        SeatConfig(
            id="chatgpt-web",
            name="ChatGPT",
            kind="manual",
            access_label="Web · Manual handoff",
            enabled=True,
        ),
        SeatConfig(
            id="claude-web",
            name="Claude",
            kind="manual",
            access_label="Web · Manual handoff",
            enabled=True,
        ),
        SeatConfig(
            id="antigravity-web",
            name="Antigravity",
            kind="manual",
            access_label="Web · Manual handoff",
            enabled=True,
        ),
        SeatConfig(
            id="deepseek-r1-local",
            name="DeepSeek R1",
            kind="ollama",
            access_label="Local · Ollama",
            enabled=True,
            endpoint=DEFAULT_OLLAMA_ENDPOINT,
            model="deepseek-r1:latest",
            timeout_seconds=240,
        ),
        SeatConfig(
            id="gemini-free",
            name="Gemini",
            kind="api",
            provider="gemini",
            access_label="API free tier",
            enabled=True,
            model="gemini-2.5-flash",
            base_url="",
            api_key_env="GEMINI_API_KEY",
            api_key_keyring="kawiilwm/gemini",
            timeout_seconds=120,
        ),
        SeatConfig(
            id="deepseek-api",
            name="DeepSeek",
            kind="api",
            provider="openai_compat",
            access_label="Metered API",
            enabled=True,
            model="deepseek-chat",
            base_url="https://api.deepseek.com/v1",
            api_key_env="DEEPSEEK_API_KEY",
            api_key_keyring="kawiilwm/deepseek",
            timeout_seconds=120,
        ),
        SeatConfig(
            id="grok-api",
            name="Grok",
            kind="api",
            provider="openai_compat",
            access_label="Metered API",
            enabled=True,
            model="grok-3",
            base_url="https://api.x.ai/v1",
            api_key_env="XAI_API_KEY",
            api_key_keyring="kawiilwm/grok",
            timeout_seconds=120,
        ),
        SeatConfig(
            id="opencode-cli",
            name="OpenCode",
            kind="cli",
            access_label="CLI",
            enabled=True,
            command=["opencode", "run", "{prompt}"],
            workspace_mode="readonly",
            skill_delivery="prompt",
            timeout_seconds=300,
        ),
        SeatConfig(
            id="factory-droid-cli",
            name="Factory Droid",
            kind="cli",
            access_label="CLI",
            enabled=True,
            command=["droid", "exec", "{prompt}"],
            workspace_mode="readonly",
            skill_delivery="prompt",
            timeout_seconds=300,
        ),
    ]


def default_config() -> CouncilConfig:
    return CouncilConfig(
        version=SCHEMA_VERSION,
        general=GeneralConfig(),
        seats=default_seats(),
    )


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _expect_str(value: Any, field_name: str, *, allow_empty: bool = True) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{field_name} must be a string")
    if not allow_empty and not value.strip():
        raise ConfigError(f"{field_name} must be a non-empty string")
    return value


def _expect_str_list(value: Any, field_name: str, *, non_empty_items: bool = False) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{field_name} must be a list of strings")
    if non_empty_items and any(not item.strip() for item in value):
        raise ConfigError(f"{field_name} entries must be non-empty strings")
    return list(value)


def _expect_timeout(value: Any, field_name: str) -> int:
    if not _is_strict_int(value):
        raise ConfigError(f"{field_name} must be an integer")
    if not (MIN_TIMEOUT_SECONDS <= value <= MAX_TIMEOUT_SECONDS):
        raise ConfigError(
            f"{field_name} must be between {MIN_TIMEOUT_SECONDS} and {MAX_TIMEOUT_SECONDS}"
        )
    return int(value)


def validate_config(cfg: CouncilConfig) -> CouncilConfig:
    """Validate a CouncilConfig instance in place and return it."""
    if not _is_strict_int(cfg.version) or cfg.version != SCHEMA_VERSION:
        raise ConfigError(
            f"Unsupported config schema version {cfg.version!r} (expected {SCHEMA_VERSION})"
        )

    general = cfg.general
    if general.default_format not in FORMATS:
        raise ConfigError(
            f"general.default_format must be one of {', '.join(FORMATS)} (got {general.default_format!r})"
        )
    if not isinstance(general.blind_review, bool):
        raise ConfigError("general.blind_review must be a boolean")
    _expect_str(general.archive_dir, "general.archive_dir", allow_empty=False)
    _expect_timeout(general.timeout_seconds, "general.timeout_seconds")
    _expect_str_list(general.skill_roots, "general.skill_roots", non_empty_items=True)
    _expect_str(general.default_judge_seat_id, "general.default_judge_seat_id")
    if general.theme not in THEMES:
        raise ConfigError(
            f"general.theme must be one of {', '.join(THEMES)} (got {general.theme!r})"
        )

    seen_ids: set[str] = set()
    for idx, seat in enumerate(cfg.seats):
        label = f"seats[{idx}]"
        _expect_str(seat.id, f"{label}.id", allow_empty=False)
        if not SEAT_ID_RE.fullmatch(seat.id):
            raise ConfigError(
                f"{label}.id {seat.id!r} must match [a-z0-9_-]+"
            )
        if seat.id in seen_ids:
            raise ConfigError(f"Duplicate seat id: {seat.id!r}")
        seen_ids.add(seat.id)

        _expect_str(seat.name, f"{label}.name", allow_empty=False)
        if seat.kind not in SEAT_KINDS:
            raise ConfigError(
                f"{label}.kind must be one of {', '.join(SEAT_KINDS)} (got {seat.kind!r})"
            )
        _expect_str(seat.access_label, f"{label}.access_label")
        if not isinstance(seat.enabled, bool):
            raise ConfigError(f"{label}.enabled must be a boolean")
        _expect_str_list(seat.default_skills, f"{label}.default_skills", non_empty_items=True)
        _expect_str(seat.system_prompt, f"{label}.system_prompt")
        if seat.timeout_seconds is not None:
            _expect_timeout(seat.timeout_seconds, f"{label}.timeout_seconds")

        if seat.kind == "ollama":
            _expect_str(seat.endpoint, f"{label}.endpoint", allow_empty=False)
            _expect_str(seat.model, f"{label}.model", allow_empty=False)
        elif seat.kind == "api":
            if seat.provider not in API_PROVIDERS:
                raise ConfigError(
                    f"{label}.provider must be one of {', '.join(API_PROVIDERS)} (got {seat.provider!r})"
                )
            _expect_str(seat.model, f"{label}.model", allow_empty=False)
            _expect_str(seat.base_url, f"{label}.base_url")
            _expect_str(seat.api_key_env, f"{label}.api_key_env")
            _expect_str(seat.api_key_keyring, f"{label}.api_key_keyring")
        elif seat.kind == "cli":
            cmd = _expect_str_list(seat.command, f"{label}.command", non_empty_items=True)
            if not cmd:
                raise ConfigError(f"{label}.command must be a non-empty list of arguments")
            if seat.workspace_mode not in WORKSPACE_MODES:
                raise ConfigError(
                    f"{label}.workspace_mode must be one of {', '.join(WORKSPACE_MODES)}"
                )
            if seat.skill_delivery not in SKILL_DELIVERIES:
                raise ConfigError(
                    f"{label}.skill_delivery must be one of {', '.join(SKILL_DELIVERIES)}"
                )
    if general.default_judge_seat_id and general.default_judge_seat_id not in seen_ids:
        raise ConfigError(
            f"general.default_judge_seat_id {general.default_judge_seat_id!r} does not match any seat id"
        )
    return cfg


def parse_config_dict(data: Mapping[str, Any], *, path: Path | None = None) -> CouncilConfig:
    """Parse a decoded TOML dictionary into a validated CouncilConfig."""
    if not isinstance(data, Mapping):
        raise ConfigError("Config root must be a TOML table", path=path)
    if "version" not in data:
        raise ConfigError("Missing required root key 'version'", path=path)
    version = data["version"]
    if not _is_strict_int(version) or version != SCHEMA_VERSION:
        raise ConfigError(
            f"Unsupported config version {version!r}; expected {SCHEMA_VERSION}",
            path=path,
        )

    raw_general = data.get("general", {})
    if not isinstance(raw_general, Mapping):
        raise ConfigError("[general] must be a table", path=path)
    general = GeneralConfig(
        default_format=_expect_str(
            raw_general.get("default_format", "Cooperation"),
            "general.default_format",
            allow_empty=False,
        ),
        blind_review=raw_general.get("blind_review", True),
        archive_dir=_expect_str(
            raw_general.get("archive_dir", DEFAULT_ARCHIVE_DIR),
            "general.archive_dir",
            allow_empty=False,
        ),
        timeout_seconds=_expect_timeout(
            raw_general.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS),
            "general.timeout_seconds",
        ),
        skill_roots=_expect_str_list(
            raw_general.get("skill_roots", list(DEFAULT_SKILL_ROOTS)),
            "general.skill_roots",
            non_empty_items=True,
        ),
        default_judge_seat_id=_expect_str(
            raw_general.get("default_judge_seat_id", ""),
            "general.default_judge_seat_id",
        ),
        theme=_expect_str(
            raw_general.get("theme", "living"),
            "general.theme",
            allow_empty=False,
        ),
    )

    raw_seats = data.get("seats", [])
    if not isinstance(raw_seats, list):
        raise ConfigError("[[seats]] must be an array of tables", path=path)

    seats: list[SeatConfig] = []
    for idx, entry in enumerate(raw_seats):
        if not isinstance(entry, Mapping):
            raise ConfigError(f"seats[{idx}] must be a table", path=path)
        if "id" not in entry or "name" not in entry or "kind" not in entry:
            raise ConfigError(
                f"seats[{idx}] requires 'id', 'name', and 'kind'", path=path
            )
        timeout_raw = entry.get("timeout_seconds")
        timeout_val = (
            _expect_timeout(timeout_raw, f"seats[{idx}].timeout_seconds")
            if timeout_raw is not None
            else None
        )
        kind = _expect_str(entry["kind"], f"seats[{idx}].kind", allow_empty=False)
        seat = SeatConfig(
            id=_expect_str(entry["id"], f"seats[{idx}].id", allow_empty=False),
            name=_expect_str(entry["name"], f"seats[{idx}].name", allow_empty=False),
            kind=kind,
            access_label=_expect_str(entry.get("access_label", ""), f"seats[{idx}].access_label"),
            enabled=entry.get("enabled", True),
            default_skills=_expect_str_list(
                entry.get("default_skills", []),
                f"seats[{idx}].default_skills",
                non_empty_items=True,
            ),
            system_prompt=_expect_str(
                entry.get("system_prompt", ""), f"seats[{idx}].system_prompt"
            ),
            timeout_seconds=timeout_val,
            endpoint=_expect_str(
                entry.get("endpoint", DEFAULT_OLLAMA_ENDPOINT),
                f"seats[{idx}].endpoint",
            ),
            model=_expect_str(entry.get("model", ""), f"seats[{idx}].model"),
            provider=_expect_str(entry.get("provider", ""), f"seats[{idx}].provider"),
            base_url=_expect_str(entry.get("base_url", ""), f"seats[{idx}].base_url"),
            api_key_env=_expect_str(
                entry.get("api_key_env", ""), f"seats[{idx}].api_key_env"
            ),
            api_key_keyring=_expect_str(
                entry.get("api_key_keyring", ""), f"seats[{idx}].api_key_keyring"
            ),
            command=_expect_str_list(
                entry.get("command", []),
                f"seats[{idx}].command",
                non_empty_items=True,
            ),
            workspace_mode=_expect_str(
                entry.get("workspace_mode", "readonly"), f"seats[{idx}].workspace_mode"
            ),
            skill_delivery=_expect_str(
                entry.get("skill_delivery", "prompt"), f"seats[{idx}].skill_delivery"
            ),
        )
        seats.append(seat)

    cfg = CouncilConfig(version=version, general=general, seats=seats)
    try:
        return validate_config(cfg)
    except ConfigError as exc:
        raise ConfigError(str(exc), path=path) from exc


def parse_toml_text(text: str, *, path: Path | None = None) -> CouncilConfig:
    """Parse TOML text into a validated CouncilConfig."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        line = getattr(exc, "lineno", None)
        col = getattr(exc, "colno", None)
        msg = str(exc)
        if line is None or col is None:
            match = re.search(r"line\s+(\d+),\s*column\s+(\d+)", msg)
            if match:
                line = int(match.group(1))
                col = int(match.group(2))
        raise ConfigError(
            f"TOML syntax error: {msg}",
            path=path,
            line=line,
            col=col,
            is_toml_syntax=True,
        ) from exc
    return parse_config_dict(data, path=path)


def _toml_str(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\b":
            out.append("\\b")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\f":
            out.append("\\f")
        elif ch == "\r":
            out.append("\\r")
        elif code < 0x20 or code == 0x7F:
            out.append(f"\\u{code:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _toml_bool(value: bool) -> str:
    return "true" if value else "false"


def _toml_str_list(values: list[str], *, multiline: bool = False) -> str:
    if not values:
        return "[]"
    if multiline:
        inner = "\n".join(f"  {_toml_str(v)}," for v in values)
        return f"[\n{inner}\n]"
    return "[" + ", ".join(_toml_str(v) for v in values) + "]"


def serialize_config(cfg: CouncilConfig) -> str:
    """Deterministically serialize a CouncilConfig into TOML and round-trip verify."""
    validate_config(cfg)
    lines: list[str] = [
        f"version = {cfg.version}",
        "",
        "[general]",
        f"default_format = {_toml_str(cfg.general.default_format)}",
        f"blind_review = {_toml_bool(cfg.general.blind_review)}",
        f"archive_dir = {_toml_str(cfg.general.archive_dir)}",
        f"timeout_seconds = {cfg.general.timeout_seconds}",
        f"skill_roots = {_toml_str_list(cfg.general.skill_roots, multiline=True)}",
        f"default_judge_seat_id = {_toml_str(cfg.general.default_judge_seat_id)}",
        f"theme = {_toml_str(cfg.general.theme)}",
    ]

    for seat in cfg.seats:
        lines.extend(
            [
                "",
                "[[seats]]",
                f"id = {_toml_str(seat.id)}",
                f"name = {_toml_str(seat.name)}",
                f"kind = {_toml_str(seat.kind)}",
                f"access_label = {_toml_str(seat.access_label)}",
                f"enabled = {_toml_bool(seat.enabled)}",
            ]
        )
        if seat.kind == "ollama":
            lines.append(f"endpoint = {_toml_str(seat.endpoint)}")
            lines.append(f"model = {_toml_str(seat.model)}")
        elif seat.kind == "api":
            lines.append(f"provider = {_toml_str(seat.provider)}")
            lines.append(f"model = {_toml_str(seat.model)}")
            lines.append(f"base_url = {_toml_str(seat.base_url)}")
            lines.append(f"api_key_env = {_toml_str(seat.api_key_env)}")
            lines.append(f"api_key_keyring = {_toml_str(seat.api_key_keyring)}")
        elif seat.kind == "cli":
            lines.append(f"command = {_toml_str_list(seat.command)}")
            lines.append(f"workspace_mode = {_toml_str(seat.workspace_mode)}")
            lines.append(f"skill_delivery = {_toml_str(seat.skill_delivery)}")

        lines.append(f"default_skills = {_toml_str_list(seat.default_skills)}")
        lines.append(f"system_prompt = {_toml_str(seat.system_prompt)}")
        if seat.timeout_seconds is not None and seat.kind != "manual":
            lines.append(f"timeout_seconds = {seat.timeout_seconds}")

    rendered = "\n".join(lines) + "\n"
    # Round-trip validation contract: every serialization must parse cleanly via tomllib.
    parsed = tomllib.loads(rendered)
    parse_config_dict(parsed)
    return rendered


def save_config(cfg: CouncilConfig, path: Path | None = None) -> Path:
    """Round-trip validate and atomically save config.toml via os.replace()."""
    target = Path(path) if path is not None else default_config_path()
    rendered = serialize_config(cfg)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".config.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(rendered)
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
    return target


def load_config(path: Path | None = None) -> CouncilConfig:
    """Load and validate an existing config.toml. Raises ConfigError on errors."""
    target = Path(path) if path is not None else default_config_path()
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Could not read config {target}: {exc}", path=target) from exc
    return parse_toml_text(text, path=target)


def load_or_init_config(
    path: Path | None = None,
) -> tuple[CouncilConfig, ConfigError | None, bool]:
    """Load config.toml, seeding on first run and preserving malformed files intact.

    Returns (config, error, created). When error is non-None, the existing file
    was left completely untouched on disk and config is an in-memory fallback.
    """
    target = Path(path) if path is not None else default_config_path()
    if not target.exists():
        cfg = default_config()
        save_config(cfg, target)
        return cfg, None, True
    try:
        return load_config(target), None, False
    except ConfigError as exc:
        return default_config(), exc, False


def _strip_matching_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def parse_skill_markdown(text: str, skill_id: str) -> tuple[str, str, str]:
    """Extract (name, description, stripped_body) from a SKILL.md / .md file."""
    lines = text.splitlines()
    name = ""
    description = ""
    body_lines = lines

    if lines and lines[0].strip() == "---":
        close_idx = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                close_idx = idx
                break
        if close_idx is not None:
            fm_lines = lines[1:close_idx]
            body_lines = lines[close_idx + 1 :]
            i = 0
            while i < len(fm_lines):
                raw = fm_lines[i]
                stripped = raw.strip()
                if not stripped or stripped.startswith("#") or ":" not in stripped:
                    i += 1
                    continue
                key, rest = stripped.split(":", 1)
                key = key.strip().lower()
                val = rest.strip()
                if val in {">", "|", ">-", "|-"}:
                    block: list[str] = []
                    i += 1
                    while i < len(fm_lines) and (
                        fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()
                    ):
                        if fm_lines[i].strip():
                            block.append(fm_lines[i].strip())
                        i += 1
                    val = " ".join(block)
                else:
                    val = _strip_matching_quotes(val)
                    i += 1
                if key == "name" and val:
                    name = val
                elif key == "description" and val:
                    description = val

    body = "\n".join(body_lines).lstrip("\n")

    heading_idx = None
    for idx, line in enumerate(body_lines):
        s = line.strip()
        if s.startswith("# "):
            heading_idx = idx
            if not name:
                name = s[2:].strip()
            break
    if not name:
        name = skill_id

    if not description:
        start = heading_idx + 1 if heading_idx is not None else 0
        for line in body_lines[start:]:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            description = s[:237] + "..." if len(s) > 240 else s
            break

    return name, description, body.strip()


def discover_skills(skill_roots: Iterable[str | Path]) -> SkillCatalog:
    """Scan skill_roots in order for <root>/<id>/SKILL.md and <root>/<id>.md."""
    catalog = SkillCatalog()
    for raw_root in skill_roots:
        root = Path(raw_root).expanduser()
        if not root.is_dir():
            continue

        candidates: list[tuple[str, Path]] = []
        try:
            entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue

        # 1. Directory skills: <root>/<skill-id>/SKILL.md
        for entry in entries:
            if entry.is_dir():
                skill_file = entry / "SKILL.md"
                if skill_file.is_file():
                    candidates.append((entry.name, skill_file))

        # 2. Standalone Markdown skills: <root>/<skill-id>.md
        for entry in entries:
            if entry.is_file() and entry.suffix.lower() == ".md" and entry.name != "SKILL.md":
                candidates.append((entry.stem, entry))

        for skill_id, skill_path in candidates:
            if skill_id in catalog.skills:
                catalog.warnings.append(
                    SkillDuplicateWarning(
                        skill_id=skill_id,
                        kept_path=catalog.skills[skill_id].path,
                        shadowed_path=skill_path,
                    )
                )
                continue
            try:
                content = skill_path.read_text(encoding="utf-8")
            except OSError:
                continue
            name, description, body = parse_skill_markdown(content, skill_id)
            catalog.skills[skill_id] = Skill(
                id=skill_id,
                name=name,
                description=description,
                body=body,
                path=skill_path,
                root=root,
                size_bytes=len(body.encode("utf-8")),
            )

    return catalog


def format_secret_setup_hints(seat: SeatConfig) -> tuple[str, ...]:
    hints: list[str] = []
    if seat.api_key_env.strip():
        hints.append(f'export {seat.api_key_env.strip()}="..."')
    if seat.api_key_keyring.strip():
        hints.append(
            f'secret-tool store --label="KawiilWM Council ({seat.name})" '
            f"service {KEYRING_SERVICE} key {seat.api_key_keyring.strip()}"
        )
    if not hints:
        hints.append("Configure api_key_env or api_key_keyring in Seats & Skills.")
    return tuple(hints)


def resolve_api_key(
    seat: SeatConfig,
    *,
    env: Mapping[str, str] | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> SecretResolution:
    """Resolve an API seat's key via env -> secret-tool -> Missing key."""
    env_map = os.environ if env is None else env
    env_var = seat.api_key_env.strip()
    if env_var:
        value = env_map.get(env_var, "").strip()
        if value:
            return SecretResolution(ok=True, secret=value, source="env")

    keyring_key = seat.api_key_keyring.strip()
    if keyring_key:
        try:
            proc = runner(
                [
                    "secret-tool",
                    "lookup",
                    "service",
                    KEYRING_SERVICE,
                    "key",
                    keyring_key,
                ],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0 and proc.stdout and proc.stdout.strip():
                return SecretResolution(
                    ok=True, secret=proc.stdout.strip(), source="keyring"
                )
        except (OSError, subprocess.SubprocessError):
            pass

    return SecretResolution(
        ok=False,
        secret=None,
        source=None,
        error=f"Missing key for {seat.name}",
        setup_hints=format_secret_setup_hints(seat),
    )


def redact_secrets(text: str, secrets_values: Iterable[str | None]) -> str:
    """Replace any resolved secret values with [REDACTED] before logging or display."""
    cleaned = text
    for secret in secrets_values:
        if secret:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def slugify_seat_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.strip().lower()).strip("-_")
    return slug or "seat"
