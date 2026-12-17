"""Workspace catalog, category lanes, Hyprland IPC snapshot, and navigation for Overview."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess as sp

ROOT = Path(__file__).resolve().parents[2]

COMPARTMENT_WALLS = ROOT / "config" / "wallpaper" / "compartments"
OBSIDIAN_WALL = ROOT / "config" / "wallpaper" / "creative" / "obsidian.png"


@dataclass(frozen=True)
class CategorySpec:
    """One vertical category lane with an invented associative glyph key."""

    key: str
    title: str
    subtitle: str
    glyph: str  # Invented Cairo vector glyph ID (see transformer.draw_category_glyph)
    sub_style: str = "branch"  # "branch" (parent -> sub-workspaces) or "sequence" (linked peer stages)


# Category definitions stacked vertically on the Overview rail.
COMPARTMENT_CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec("media", "Media", "Audio · Video · Web", "media", "branch"),
    CategorySpec("dev", "DEV", "Code & AI Sub-spaces", "dev", "branch"),
    CategorySpec("system", "System", "Monitors & Tools", "system", "branch"),
    CategorySpec("private", "Private", "Vault & Privacy", "private", "branch"),
)

CREATIVE_CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec("arc", "Creation Arc", "Primary · 01–05", "arc", "sequence"),
    CategorySpec("practice", "Exploration", "Primary · 06–08", "practice", "sequence"),
    CategorySpec("companion", "Companion", "Portrait · 09–12", "companion", "sequence"),
)

DYNAMIC_CATEGORY = CategorySpec("dynamic", "Dynamic", "Additional", "dynamic")

# (id, name, shortcut, wallpaper, category_key, is_subworkspace, private)
COMPARTMENT_SPECS: tuple[tuple[int, str, str, Path, str, bool, bool], ...] = (
    (1, "Media", "1", COMPARTMENT_WALLS / "chaacux-chacmool-ember-4k.png", "media", False, False),
    (2, "DEV", "2", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "dev", False, False),
    (5, "ChatGPT", "5", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "dev", True, False),
    (6, "Claude", "6", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "dev", True, False),
    (7, "Gemini", "7", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "dev", True, False),
    (8, "Factory/Droid", "8", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "dev", True, False),
    (3, "System", "3", COMPARTMENT_WALLS / "chaacux-kinich-ahau-crimson-4k.png", "system", False, False),
    (4, "Private", "4", COMPARTMENT_WALLS / "chaacux-ah-puch-jade-4k.png", "private", False, True),
)

CREATIVE_SPECS: tuple[tuple[int, str, str, Path, str, bool, bool], ...] = (
    (1, "Inspiration", "1", COMPARTMENT_WALLS / "chaacux-kawiil-maya-blue-4k.png", "arc", False, False),
    (2, "Knowledge", "2", ROOT / "config/wallpaper/creative/knowledge.webp", "arc", True, False),
    (3, "Creation", "3", ROOT / "config/wallpaper/creative/creation.webp", "arc", True, False),
    (4, "Execution", "4", ROOT / "config/wallpaper/creative/execution.webp", "arc", True, False),
    (5, "Fruition", "5", ROOT / "config/wallpaper/creative/fruition.webp", "arc", True, False),
    (6, "Experimentation", "6", ROOT / "config/wallpaper/creative/experimentation.webp", "practice", False, False),
    (7, "Reflection", "7", ROOT / "prototypes/hyprland-v0.0.2/wallpapers/chaacux-ixchel-amethyst-4k.png", "practice", True, False),
    (8, "Renewal", "8", ROOT / "config/wallpaper/creative/renewal.webp", "practice", True, False),
    (9, "Read", "9", OBSIDIAN_WALL, "companion", False, False),
    (10, "Dialogue", "0", OBSIDIAN_WALL, "companion", True, False),
    (11, "Memory", "F11", OBSIDIAN_WALL, "companion", True, False),
    (12, "Witness", "F12", OBSIDIAN_WALL, "companion", True, False),
)

DIRECT_KEY_TO_ID = {
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6,
    "7": 7, "8": 8, "9": 9, "0": 10, "F11": 11, "F12": 12,
}

HYPR_WORKSPACE_EVENTS = frozenset({
    "workspace",
    "workspacev2",
    "focusedmon",
    "focusedmonv2",
    "createworkspace",
    "createworkspacev2",
    "destroyworkspace",
    "destroyworkspacev2",
    "moveworkspace",
    "moveworkspacev2",
    "openwindow",
    "closewindow",
    "movewindow",
    "movewindowv2",
    "activewindow",
    "activewindowv2",
    "activespecial",
    "activespecialv2",
})


@dataclass(frozen=True)
class ClientTile:
    """Normalized window geometry and safe display metadata inside a workspace card."""

    address: str
    app_class: str
    title: str
    nx: float
    ny: float
    nw: float
    nh: float
    floating: bool = False
    focused: bool = False
    private: bool = False

    @property
    def label(self) -> str:
        return _friendly_class(self.app_class)


@dataclass
class WorkspaceCard:
    """One revealed workspace (root or sub-workspace) inside a vertical category lane."""

    id: int
    name: str
    shortcut: str
    wallpaper: Path | None
    category: str
    group: str
    is_subworkspace: bool = False
    private: bool = False
    scene_dir: Path | None = None
    monitor: str = ""
    active: bool = False
    occupied: bool = False
    clients: list[ClientTile] = field(default_factory=list)
    special_name: str | None = None

    @property
    def target_spec(self) -> str:
        return self.special_name if self.special_name else str(self.id)

    @property
    def display_number(self) -> str:
        if self.special_name:
            return "SP"
        return f"{self.id:02d}"

    def matches_filter(self, query: str) -> bool:
        needle = query.strip().casefold()
        if not needle:
            return True
        haystack = [self.name, str(self.id), self.display_number, self.group, self.category, self.shortcut]
        for client in self.clients:
            haystack.append(client.app_class)
            haystack.append(_friendly_class(client.app_class))
            if not (self.private or client.private):
                haystack.append(client.title)
        return any(needle in part.casefold() for part in haystack if part)


@dataclass(frozen=True)
class CategoryLane:
    """A vertical category row containing its root workspace and horizontal sub-workspaces."""

    spec: CategorySpec
    cards: list[WorkspaceCard]


@dataclass
class OverviewSnapshot:
    """Live or demo snapshot of all workspaces for Overview rendering."""

    profile: str
    active_workspace_id: int
    focused_monitor: str
    cards: list[WorkspaceCard]
    categories: tuple[CategorySpec, ...]


def _friendly_class(app_class: str) -> str:
    if not app_class:
        return "App"
    token = app_class.rsplit(".", 1)[-1]
    token = token.replace("_", " ").replace("-", " ").strip()
    if not token:
        return app_class
    if token.islower():
        return token.title()
    return token


def detect_profile(explicit: str | None = None) -> str:
    raw = (explicit or os.environ.get("KAWIILWM_PROFILE") or "compartments").strip().lower()
    return "creative" if raw == "creative" else "compartments"


def category_specs(profile: str) -> tuple[CategorySpec, ...]:
    return CREATIVE_CATEGORIES if profile == "creative" else COMPARTMENT_CATEGORIES


def _adjacent_scene_dir(wallpaper: Path | None) -> Path | None:
    if wallpaper is None:
        return None
    candidate = wallpaper.parent / "scene.toml"
    return wallpaper.parent if candidate.is_file() else None


def base_cards(profile: str) -> list[WorkspaceCard]:
    specs = CREATIVE_SPECS if profile == "creative" else COMPARTMENT_SPECS
    cat_titles = {cat.key: cat.title for cat in category_specs(profile)}
    cards: list[WorkspaceCard] = []
    for ws_id, name, shortcut, wallpaper, cat_key, is_sub, private in specs:
        wall_path = wallpaper if wallpaper.is_file() else (OBSIDIAN_WALL if OBSIDIAN_WALL.is_file() else None)
        cards.append(
            WorkspaceCard(
                id=ws_id,
                name=name,
                shortcut=shortcut,
                wallpaper=wall_path,
                category=cat_key,
                group=cat_titles.get(cat_key, cat_key.title()),
                is_subworkspace=is_sub,
                private=private,
                scene_dir=_adjacent_scene_dir(wall_path),
            )
        )
    return cards


def build_lanes(cards: list[WorkspaceCard], profile: str) -> list[CategoryLane]:
    """Group visible cards into ordered vertical category lanes."""
    specs = list(category_specs(profile))
    known_keys = {spec.key for spec in specs}
    grouped: dict[str, list[WorkspaceCard]] = {spec.key: [] for spec in specs}
    extras: list[WorkspaceCard] = []
    for card in cards:
        if card.category in known_keys:
            grouped[card.category].append(card)
        else:
            extras.append(card)
    lanes = [CategoryLane(spec=spec, cards=grouped[spec.key]) for spec in specs if grouped[spec.key]]
    if extras:
        lanes.append(CategoryLane(spec=DYNAMIC_CATEGORY, cards=extras))
    return lanes


def flatten_lanes(lanes: list[CategoryLane]) -> list[WorkspaceCard]:
    return [card for lane in lanes for card in lane.cards]


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _normalize_client(
    raw: dict,
    monitors: dict[str, dict],
    fallback_monitor: dict,
    *,
    focused_address: str,
    private_workspace: bool,
) -> ClientTile:
    mon_name = str(raw.get("monitor", ""))
    mon = monitors.get(mon_name, fallback_monitor)
    mon_x = float(mon.get("x", 0))
    mon_y = float(mon.get("y", 0))
    scale = float(mon.get("scale", 1.0)) or 1.0
    transform = int(mon.get("transform", 0))
    raw_w = float(mon.get("width", 1920)) / scale
    raw_h = float(mon.get("height", 1080)) / scale
    mon_w, mon_h = (raw_h, raw_w) if transform % 2 == 1 else (raw_w, raw_h)
    mon_w = max(1.0, mon_w)
    mon_h = max(1.0, mon_h)

    at = raw.get("at") or [mon_x, mon_y]
    size = raw.get("size") or [mon_w * 0.5, mon_h * 0.8]
    nx = _clamp01((float(at[0]) - mon_x) / mon_w)
    ny = _clamp01((float(at[1]) - mon_y) / mon_h)
    nw = max(0.06, min(1.0 - nx, float(size[0]) / mon_w))
    nh = max(0.08, min(1.0 - ny, float(size[1]) / mon_h))

    address = str(raw.get("address", ""))
    app_class = str(raw.get("class") or raw.get("initialClass") or "")
    ws_name = str((raw.get("workspace") or {}).get("name", ""))
    is_private = private_workspace or ws_name.startswith("special:") or "keepassxc" in app_class.casefold()
    title = "" if is_private else str(raw.get("title") or "")
    return ClientTile(
        address=address,
        app_class=app_class,
        title=title,
        nx=nx,
        ny=ny,
        nw=nw,
        nh=nh,
        floating=bool(raw.get("floating", False)),
        focused=bool(address and address == focused_address),
        private=is_private,
    )


def build_snapshot(
    profile: str,
    *,
    workspaces: list[dict],
    clients: list[dict],
    monitors: list[dict],
    active_workspace: dict | None = None,
    active_window: dict | None = None,
) -> OverviewSnapshot:
    """Merge live Hyprland JSON structures into ordered Overview cards."""
    cards = base_cards(profile)
    by_id: dict[int, WorkspaceCard] = {card.id: card for card in cards}

    monitors_by_name: dict[str, dict] = {}
    monitors_by_id: dict[str, dict] = {}
    focused_monitor_name = ""
    fallback_monitor = {"x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 0}
    for mon in monitors:
        name = str(mon.get("name", ""))
        if name:
            monitors_by_name[name] = mon
        if "id" in mon:
            monitors_by_id[str(mon["id"])] = mon
        if mon.get("focused"):
            focused_monitor_name = name
            fallback_monitor = mon
    if not focused_monitor_name and monitors:
        fallback_monitor = monitors[0]
        focused_monitor_name = str(fallback_monitor.get("name", ""))

    active_ws_id = int((active_workspace or {}).get("id", 0))
    if not active_ws_id:
        for mon in monitors:
            if mon.get("focused"):
                active_ws_id = int((mon.get("activeWorkspace") or {}).get("id", 1))
                break
    if not active_ws_id:
        active_ws_id = 1

    focused_address = str((active_window or {}).get("address", ""))

    for ws in workspaces:
        ws_id = int(ws.get("id", 0))
        if ws_id <= 0:
            continue
        card = by_id.get(ws_id)
        if card is None:
            ws_name = str(ws.get("name") or f"Workspace {ws_id}")
            fallback_wall = OBSIDIAN_WALL if OBSIDIAN_WALL.is_file() else None
            card = WorkspaceCard(
                id=ws_id,
                name=ws_name,
                shortcut=str(ws_id) if ws_id <= 9 else "",
                wallpaper=fallback_wall,
                category="dynamic",
                group="Dynamic",
                is_subworkspace=False,
                private=False,
                scene_dir=_adjacent_scene_dir(fallback_wall),
            )
            by_id[ws_id] = card
            cards.append(card)
        card.monitor = str(ws.get("monitor", card.monitor))
        if int(ws.get("windows", 0)) > 0:
            card.occupied = True

    combined_monitors = {**monitors_by_id, **monitors_by_name}
    for raw in clients:
        if not raw.get("mapped", True):
            continue
        ws_info = raw.get("workspace") or {}
        ws_id = int(ws_info.get("id", 0))
        if ws_id <= 0:
            continue
        card = by_id.get(ws_id)
        if card is None:
            ws_name = str(ws_info.get("name") or f"Workspace {ws_id}")
            fallback_wall = OBSIDIAN_WALL if OBSIDIAN_WALL.is_file() else None
            card = WorkspaceCard(
                id=ws_id,
                name=ws_name,
                shortcut=str(ws_id) if ws_id <= 9 else "",
                wallpaper=fallback_wall,
                category="dynamic",
                group="Dynamic",
            )
            by_id[ws_id] = card
            cards.append(card)
        tile = _normalize_client(
            raw,
            combined_monitors,
            fallback_monitor,
            focused_address=focused_address,
            private_workspace=card.private,
        )
        card.clients.append(tile)
        card.occupied = True

    # Preserve canonical category-lane order (root then sub-workspaces).
    ordered = flatten_lanes(build_lanes(cards, profile))
    for card in ordered:
        card.active = card.id == active_ws_id
        card.clients.sort(key=lambda item: (item.floating, item.nx, item.ny))

    return OverviewSnapshot(
        profile=profile,
        active_workspace_id=active_ws_id,
        focused_monitor=focused_monitor_name,
        cards=ordered,
        categories=category_specs(profile),
    )


def _hyprctl_json(subcommand: str, timeout: float = 1.5) -> object:
    result = sp.run(
        ["hyprctl", "-j", subcommand],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return json.loads(result.stdout)


def query_hyprland_snapshot(profile: str | None = None) -> OverviewSnapshot:
    """Query live Hyprland state via hyprctl JSON endpoints."""
    resolved = detect_profile(profile)
    workspaces = _hyprctl_json("workspaces")
    clients = _hyprctl_json("clients")
    monitors = _hyprctl_json("monitors")
    try:
        active_ws = _hyprctl_json("activeworkspace")
    except (OSError, sp.SubprocessError, ValueError):
        active_ws = None
    try:
        active_win = _hyprctl_json("activewindow")
    except (OSError, sp.SubprocessError, ValueError):
        active_win = None
    return build_snapshot(
        resolved,
        workspaces=workspaces if isinstance(workspaces, list) else [],
        clients=clients if isinstance(clients, list) else [],
        monitors=monitors if isinstance(monitors, list) else [],
        active_workspace=active_ws if isinstance(active_ws, dict) else None,
        active_window=active_win if isinstance(active_win, dict) else None,
    )


def demo_snapshot(profile: str | None = None, active_workspace_id: int | None = None) -> OverviewSnapshot:
    """Offline sample snapshot for headless rendering, previews, and tests."""
    resolved = detect_profile(profile)
    monitors = [
        {"id": 0, "name": "HDMI-A-2", "x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 0, "focused": True},
        {"id": 1, "name": "HDMI-A-1", "x": 1920, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 1, "focused": False},
    ]
    if resolved == "creative":
        active_id = active_workspace_id or 3
        clients = [
            {"address": "0x1", "class": "org.mozilla.firefox", "title": "Maya Epigraphy Archive", "workspace": {"id": 1, "name": "Inspiration"}, "monitor": "HDMI-A-2", "at": [64, 52], "size": [1120, 960], "mapped": True},
            {"address": "0x2", "class": "com.mitchellh.ghostty", "title": "notes — research", "workspace": {"id": 2, "name": "Knowledge"}, "monitor": "HDMI-A-2", "at": [64, 52], "size": [880, 960], "mapped": True},
            {"address": "0x3", "class": "com.mitchellh.ghostty", "title": "nvim overview.py", "workspace": {"id": 3, "name": "Creation"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [940, 976], "mapped": True},
            {"address": "0x4", "class": "org.inkscape.Inkscape", "title": "stela-glyph.svg", "workspace": {"id": 3, "name": "Creation"}, "monitor": "HDMI-A-2", "at": [1024, 48], "size": [840, 976], "mapped": True},
            {"address": "0x5", "class": "com.mitchellh.ghostty", "title": "./scripts/check.sh", "workspace": {"id": 4, "name": "Execution"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1808, 976], "mapped": True},
            {"address": "0x6", "class": "org.gnome.Evince", "title": "Codex Dresden.pdf", "workspace": {"id": 9, "name": "Read"}, "monitor": "HDMI-A-1", "at": [1960, 48], "size": [1000, 1820], "mapped": True},
            {"address": "0x7", "class": "org.kawiilwm.Claude", "title": "Dialogue", "workspace": {"id": 10, "name": "Dialogue"}, "monitor": "HDMI-A-1", "at": [1960, 48], "size": [1000, 1820], "mapped": True},
        ]
    else:
        active_id = active_workspace_id or 2
        clients = [
            {"address": "0x10", "class": "org.mozilla.firefox", "title": "KawiilWM Architecture", "workspace": {"id": 1, "name": "Media"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1180, 976], "mapped": True},
            {"address": "0x11", "class": "mpv", "title": "Copan Stela C", "workspace": {"id": 1, "name": "Media"}, "monitor": "HDMI-A-2", "at": [1264, 48], "size": [600, 520], "mapped": True},
            {"address": "0x12", "class": "com.mitchellh.ghostty", "title": "KawiilWM — nvim", "workspace": {"id": 2, "name": "DEV"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [920, 976], "mapped": True},
            {"address": "0x13", "class": "com.mitchellh.ghostty", "title": "git status & tests", "workspace": {"id": 2, "name": "DEV"}, "monitor": "HDMI-A-2", "at": [1004, 48], "size": [860, 976], "mapped": True},
            {"address": "0x14", "class": "org.gnome.SystemMonitor", "title": "System Monitor", "workspace": {"id": 3, "name": "System"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1200, 976], "mapped": True},
            {"address": "0x15", "class": "Tor Browser", "title": "Sensitive Onion Page", "workspace": {"id": 4, "name": "Private"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1400, 976], "mapped": True},
            {"address": "0x16", "class": "org.kawiilwm.Claude", "title": "claude", "workspace": {"id": 6, "name": "Claude"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1808, 976], "mapped": True},
            {"address": "0x17", "class": "org.kawiilwm.Gemini", "title": "gemini", "workspace": {"id": 7, "name": "Gemini"}, "monitor": "HDMI-A-2", "at": [56, 48], "size": [1808, 976], "mapped": True},
        ]
    workspaces = [{"id": ws_id, "name": name, "monitor": "HDMI-A-2"} for ws_id, name, *_ in (CREATIVE_SPECS if resolved == "creative" else COMPARTMENT_SPECS)]
    return build_snapshot(
        resolved,
        workspaces=workspaces,
        clients=clients,
        monitors=monitors,
        active_workspace={"id": active_id},
        active_window={"address": clients[2]["address"] if len(clients) > 2 else ""},
    )


def is_hyprland_refresh_event(line: bytes | str) -> bool:
    """Return True if a Hyprland Socket 2 line affects workspace or window state."""
    text = line.decode("utf-8", errors="ignore") if isinstance(line, bytes) else line
    event, sep, _payload = text.partition(">>")
    return bool(sep and event.strip() in HYPR_WORKSPACE_EVENTS)


def hyprland_socket2_path() -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not runtime or not signature:
        return None
    path = Path(runtime) / "hypr" / signature / ".socket2.sock"
    return path if path.exists() else None


def locate_in_lanes(lanes: list[CategoryLane], flat_index: int) -> tuple[int, int]:
    """Convert a flat index into (lane_index, col_index) within lanes."""
    if not lanes:
        return 0, 0
    cursor = 0
    for lane_idx, lane in enumerate(lanes):
        if flat_index < cursor + len(lane.cards):
            return lane_idx, max(0, flat_index - cursor)
        cursor += len(lane.cards)
    last_lane = len(lanes) - 1
    return last_lane, max(0, len(lanes[last_lane].cards) - 1)


def lane_coords_to_flat(lanes: list[CategoryLane], lane_idx: int, col_idx: int) -> int:
    """Convert (lane_index, col_index) back to a flat index across lanes."""
    if not lanes:
        return 0
    lane_idx = max(0, min(len(lanes) - 1, lane_idx))
    col_idx = max(0, min(len(lanes[lane_idx].cards) - 1, col_idx))
    return sum(len(lane.cards) for lane in lanes[:lane_idx]) + col_idx


def move_lane_index(lanes: list[CategoryLane], flat_index: int, direction: str) -> int:
    """Navigate vertically across categories (up/down) and horizontally across sub-workspaces (left/right)."""
    total = sum(len(lane.cards) for lane in lanes)
    if total <= 0:
        return 0
    flat_index = max(0, min(total - 1, flat_index))
    if direction == "next":
        return (flat_index + 1) % total
    if direction == "prev":
        return (flat_index - 1) % total

    lane_idx, col_idx = locate_in_lanes(lanes, flat_index)
    lane = lanes[lane_idx]

    if direction == "left":
        if len(lane.cards) > 1:
            return lane_coords_to_flat(lanes, lane_idx, (col_idx - 1) % len(lane.cards))
        return (flat_index - 1) % total
    if direction == "right":
        if len(lane.cards) > 1:
            return lane_coords_to_flat(lanes, lane_idx, (col_idx + 1) % len(lane.cards))
        return (flat_index + 1) % total
    if direction == "up":
        target_lane = (lane_idx - 1) % len(lanes)
        target_col = min(col_idx, len(lanes[target_lane].cards) - 1)
        return lane_coords_to_flat(lanes, target_lane, target_col)
    if direction == "down":
        target_lane = (lane_idx + 1) % len(lanes)
        target_col = min(col_idx, len(lanes[target_lane].cards) - 1)
        return lane_coords_to_flat(lanes, target_lane, target_col)
    return flat_index


def normalized_lane_pan(lanes: list[CategoryLane], flat_index: int) -> tuple[float, float]:
    """Map (lane_index, col_index) to normalized (-1..1, -1..1) background parallax coordinates."""
    if not lanes:
        return 0.0, 0.0
    lane_idx, col_idx = locate_in_lanes(lanes, flat_index)
    lane = lanes[lane_idx]
    pan_y = 0.0 if len(lanes) <= 1 else (lane_idx / (len(lanes) - 1)) * 2.0 - 1.0
    pan_x = 0.0 if len(lane.cards) <= 1 else (col_idx / (len(lane.cards) - 1)) * 2.0 - 1.0
    return pan_x, pan_y


def dispatch_workspace(workspace_id: int) -> bool:
    try:
        sp.run(["hyprctl", "dispatch", "workspace", str(workspace_id)], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        return True
    except (OSError, sp.SubprocessError):
        return False


def dispatch_move_to_workspace(workspace_id: int) -> bool:
    try:
        sp.run(["hyprctl", "dispatch", "movetoworkspace", str(workspace_id)], check=True, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        return True
    except (OSError, sp.SubprocessError):
        return False
