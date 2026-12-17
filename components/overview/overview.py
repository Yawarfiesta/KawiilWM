#!/usr/bin/env python3
"""KawiilWM Overview mode and Background Transformer for Hyprland.

Reveals all configured and active workspaces on a full-screen GTK3 LayerShell
overlay while smoothly transforming (crossfading, zooming, and panning) the
full-bleed background as the user navigates across workspaces.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import signal
import socket
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from catalog import (
    CategoryLane,
    DIRECT_KEY_TO_ID,
    OverviewSnapshot,
    WorkspaceCard,
    build_lanes,
    demo_snapshot,
    detect_profile,
    dispatch_move_to_workspace,
    dispatch_workspace,
    flatten_lanes,
    hyprland_socket2_path,
    is_hyprland_refresh_event,
    move_lane_index,
    query_hyprland_snapshot,
)
from transformer import (
    BackgroundTransformer,
    CardRect,
    LaneHeaderRect,
    render_overview_frame,
    render_snapshot_to_png,
)


def control_socket_path() -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        return None
    display = Path(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY") or "default").name
    return Path(runtime) / f"kawiilwm-overview-{display}.sock"


def send_control_command(command: str, sock_path: Path | None = None) -> bool:
    """Send a control command ('toggle', 'open', 'close') to a running instance."""
    path = sock_path or control_socket_path()
    if path is None or not path.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.sendto(command.encode("utf-8"), str(path))
        return True
    except OSError:
        return False


def open_control_socket(stack: ExitStack, path: Path) -> socket.socket:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.setblocking(False)
    path.unlink(missing_ok=True)
    sock.bind(str(path))
    stack.callback(sock.close)
    stack.callback(path.unlink, missing_ok=True)
    return sock


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--toggle",
        action="store_true",
        help="Toggle Overview (signals a running instance if present, otherwise opens)",
    )
    mode.add_argument(
        "--daemon",
        action="store_true",
        help="Run warm in the background and open instantaneously on --toggle",
    )
    mode.add_argument(
        "--render-png",
        type=Path,
        metavar="PATH",
        help="Render a single Overview frame headlessly to PNG and exit",
    )
    parser.add_argument(
        "--profile",
        choices=("compartments", "creative"),
        default=None,
        help="Workspace profile (defaults to KAWIILWM_PROFILE or compartments)",
    )
    parser.add_argument(
        "--reduced-motion",
        action="store_true",
        help="Snap background and reveal transitions immediately without animation",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use realistic sample workspaces instead of querying Hyprland IPC",
    )
    parser.add_argument("--width", type=int, default=1920, help="Output width for --render-png")
    parser.add_argument("--height", type=int, default=1080, help="Output height for --render-png")
    parser.add_argument("--selected", type=int, default=None, help="Selected card index for --render-png")
    parser.add_argument("--filter", dest="filter_text", default="", help="Initial filter text for --render-png")
    return parser.parse_args(argv)


def load_snapshot(profile: str, *, demo: bool) -> OverviewSnapshot:
    if demo:
        return demo_snapshot(profile)
    try:
        return query_hyprland_snapshot(profile)
    except Exception:
        return demo_snapshot(profile)


def run_interactive(args: argparse.Namespace) -> int:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GLib, GLibUnix, Gtk, GtkLayerShell as Layer

    if not Layer.is_supported():
        print("overview.py: Wayland layer-shell is not supported on this display", file=sys.stderr)
        return 1

    profile = detect_profile(args.profile)
    animate = not args.reduced_motion
    transformer = BackgroundTransformer(animate=animate)

    state = {
        "snapshot": load_snapshot(profile, demo=args.demo),
        "lanes": [],
        "visible": [],
        "selected": 0,
        "filter_text": "",
        "filtering": False,
        "open": False,
        "closing": False,
        "rects": [],
        "lane_headers": [],
        "tick_id": None,
    }

    window = Gtk.Window()
    window.set_name("kawiilwm-overview")
    window.set_app_paintable(True)
    visual = window.get_screen().get_rgba_visual()
    if visual is not None:
        window.set_visual(visual)

    Layer.init_for_window(window)
    Layer.set_namespace(window, "kawiilwm-overview")
    Layer.set_layer(window, Layer.Layer.OVERLAY)
    Layer.set_exclusive_zone(window, -1)
    for edge in (Layer.Edge.TOP, Layer.Edge.RIGHT, Layer.Edge.BOTTOM, Layer.Edge.LEFT):
        Layer.set_anchor(window, edge, True)

    drawing = Gtk.DrawingArea()
    drawing.set_can_focus(True)
    drawing.add_events(
        Gdk.EventMask.POINTER_MOTION_MASK
        | Gdk.EventMask.BUTTON_PRESS_MASK
        | Gdk.EventMask.SCROLL_MASK
    )
    window.add(drawing)

    def now_us() -> int:
        return int(GLib.get_monotonic_time())

    def rebuild_visible() -> None:
        query = state["filter_text"]
        filtered = [c for c in state["snapshot"].cards if c.matches_filter(query)]
        lanes = build_lanes(filtered, state["snapshot"].profile)
        state["lanes"] = lanes
        state["visible"] = flatten_lanes(lanes)

    def ensure_tick() -> None:
        if state["tick_id"] is None and transformer.moving(now_us()):
            state["tick_id"] = drawing.add_tick_callback(on_tick)

    def sync_focus(*, instant: bool = False) -> None:
        cards = state["visible"]
        if not cards:
            state["selected"] = 0
            drawing.queue_draw()
            return
        state["selected"] = max(0, min(len(cards) - 1, state["selected"]))
        transformer.focus_card(
            cards[state["selected"]],
            lanes=state["lanes"],
            index=state["selected"],
            now_us=now_us(),
            instant=instant,
        )
        drawing.queue_draw()
        ensure_tick()

    def refresh_snapshot(*, reset_selection: bool = False) -> None:
        snap = load_snapshot(profile, demo=args.demo)
        prev_id = None
        if not reset_selection and state["visible"] and 0 <= state["selected"] < len(state["visible"]):
            prev_id = state["visible"][state["selected"]].id
        state["snapshot"] = snap
        rebuild_visible()
        if reset_selection:
            active_idx = next((i for i, c in enumerate(state["visible"]) if c.active), 0)
            state["selected"] = active_idx
        elif prev_id is not None:
            idx = next((i for i, c in enumerate(state["visible"]) if c.id == prev_id), 0)
            state["selected"] = idx
        sync_focus(instant=reset_selection)

    def finish_close() -> None:
        state["open"] = False
        state["closing"] = False
        state["filter_text"] = ""
        state["filtering"] = False
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
        if args.daemon:
            window.hide()
        else:
            Gtk.main_quit()

    def open_overview() -> None:
        state["filter_text"] = ""
        state["filtering"] = False
        state["closing"] = False
        state["open"] = True
        refresh_snapshot(reset_selection=True)
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.EXCLUSIVE)
        window.show_all()
        drawing.grab_focus()
        transformer.set_reveal(1.0, now_us())
        drawing.queue_draw()
        ensure_tick()

    def close_overview(*, immediate: bool = False) -> None:
        if not state["open"] and not window.get_visible():
            return
        if immediate or not animate:
            transformer.set_reveal(0.0, now_us())
            finish_close()
            return
        state["closing"] = True
        transformer.set_reveal(0.0, now_us())
        drawing.queue_draw()
        ensure_tick()

    def toggle_overview() -> None:
        if state["open"] and not state["closing"]:
            close_overview()
        else:
            open_overview()

    def activate_selected(*, move_window: bool = False) -> None:
        cards = state["visible"]
        if not cards or not (0 <= state["selected"] < len(cards)):
            return
        target = cards[state["selected"]]
        if not args.demo:
            if move_window:
                dispatch_move_to_workspace(target.id)
            else:
                dispatch_workspace(target.id)
        close_overview()

    def on_tick(widget, _clock) -> bool:
        t = now_us()
        widget.queue_draw()
        if transformer.moving(t):
            return True
        state["tick_id"] = None
        if state["closing"] and transformer.reveal.value(t) <= 0.01:
            finish_close()
        return False

    def on_draw(widget, ctx) -> bool:
        w = float(widget.get_allocated_width())
        h = float(widget.get_allocated_height())
        rects, lane_headers = render_overview_frame(
            ctx,
            w,
            h,
            state["snapshot"],
            state["lanes"],
            state["selected"],
            transformer,
            now_us(),
            filter_text=state["filter_text"],
            filtering=state["filtering"],
        )
        state["rects"] = rects
        state["lane_headers"] = lane_headers
        return False

    def on_key_press(_widget, event) -> bool:
        keyname = Gdk.keyval_name(event.keyval) or ""
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)

        if keyname == "Escape":
            if state["filtering"] or state["filter_text"]:
                state["filtering"] = False
                state["filter_text"] = ""
                rebuild_visible()
                state["selected"] = next((i for i, c in enumerate(state["visible"]) if c.active), 0)
                sync_focus()
                return True
            close_overview()
            return True

        if keyname in ("Return", "KP_Enter"):
            activate_selected(move_window=shift)
            return True

        if state["filtering"]:
            if keyname == "BackSpace":
                state["filter_text"] = state["filter_text"][:-1]
                rebuild_visible()
                state["selected"] = 0
                sync_focus()
                return True
            if keyname in ("Left", "Right", "Up", "Down", "Tab", "ISO_Left_Tab"):
                direction = {
                    "Left": "left",
                    "Right": "right",
                    "Up": "up",
                    "Down": "down",
                    "Tab": "prev" if shift else "next",
                    "ISO_Left_Tab": "prev",
                }[keyname]
                state["selected"] = move_lane_index(state["lanes"], state["selected"], direction)
                sync_focus()
                return True
            char = event.string
            if char and char.isprintable():
                state["filter_text"] += char
                rebuild_visible()
                state["selected"] = 0
                sync_focus()
                return True
            return False

        if keyname == "slash":
            state["filtering"] = True
            drawing.queue_draw()
            return True

        nav_map = {
            "Left": "left", "h": "left", "H": "left",
            "Right": "right", "l": "right", "L": "right",
            "Up": "up", "k": "up", "K": "up",
            "Down": "down", "j": "down", "J": "down",
            "Tab": "prev" if shift else "next",
            "ISO_Left_Tab": "prev",
        }
        if keyname in nav_map:
            state["selected"] = move_lane_index(state["lanes"], state["selected"], nav_map[keyname])
            sync_focus()
            return True

        if keyname == "space":
            activate_selected(move_window=False)
            return True

        if keyname in ("m", "M"):
            activate_selected(move_window=True)
            return True

        if keyname in DIRECT_KEY_TO_ID:
            ws_id = DIRECT_KEY_TO_ID[keyname]
            idx = next((i for i, c in enumerate(state["visible"]) if c.id == ws_id), None)
            if idx is not None:
                state["selected"] = idx
                sync_focus()
                activate_selected(move_window=shift)
                return True

        return False

    def on_motion(_widget, event) -> bool:
        for rect in state["rects"]:
            if rect.contains(event.x, event.y):
                if rect.index != state["selected"]:
                    state["selected"] = rect.index
                    sync_focus()
                return False
        for header in state["lane_headers"]:
            if header.contains(event.x, event.y):
                if header.first_flat_index != state["selected"]:
                    state["selected"] = header.first_flat_index
                    sync_focus()
                return False
        return False

    def on_button_press(_widget, event) -> bool:
        if event.button != 1:
            return False
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        for rect in state["rects"]:
            if rect.contains(event.x, event.y):
                state["selected"] = rect.index
                sync_focus()
                activate_selected(move_window=shift)
                return True
        for header in state["lane_headers"]:
            if header.contains(event.x, event.y):
                state["selected"] = header.first_flat_index
                sync_focus()
                activate_selected(move_window=shift)
                return True
        close_overview()
        return True

    def on_scroll(_widget, event) -> bool:
        if event.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.LEFT):
            direction = "prev"
        elif event.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.RIGHT):
            direction = "next"
        else:
            return False
        state["selected"] = move_lane_index(state["lanes"], state["selected"], direction)
        sync_focus()
        return True

    drawing.connect("draw", on_draw)
    drawing.connect("motion-notify-event", on_motion)
    drawing.connect("button-press-event", on_button_press)
    drawing.connect("scroll-event", on_scroll)
    window.connect("key-press-event", on_key_press)

    # Warm thumbnails during idle in daemon mode so toggle is instantaneous.
    def preload_thumbnails() -> bool:
        for card in state["snapshot"].cards:
            transformer.cache.get_thumbnail(card.wallpaper)
        return False

    with ExitStack() as stack:
        sources: list[int] = []
        sock_path = control_socket_path()
        control_sock = None
        if sock_path is not None:
            lock_file = stack.enter_context(sock_path.with_suffix(".lock").open("a"))
            try:
                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if args.toggle:
                    send_control_command("toggle", sock_path)
                return 0
            control_sock = open_control_socket(stack, sock_path)

            def on_control(*_) -> bool:
                try:
                    cmd = control_sock.recv(64).decode("utf-8", errors="ignore").strip()
                except OSError:
                    return True
                if cmd == "toggle":
                    toggle_overview()
                elif cmd == "open":
                    if not state["open"]:
                        open_overview()
                elif cmd == "close":
                    close_overview()
                return True

            sources.append(GLibUnix.fd_add_full(GLib.PRIORITY_DEFAULT, control_sock.fileno(), GLib.IO_IN, on_control))

        # Subscribe to Hyprland Socket 2 when running live so card tiles stay fresh.
        s2_path = None if args.demo else hyprland_socket2_path()
        if s2_path is not None:
            try:
                s2 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s2.connect(str(s2_path))
                s2.setblocking(False)
                stack.callback(s2.close)
                pending = bytearray()

                def on_hypr_event(*_) -> bool:
                    try:
                        chunk = s2.recv(8192)
                    except BlockingIOError:
                        return True
                    except OSError:
                        return False
                    if not chunk:
                        return False
                    pending.extend(chunk)
                    lines = bytes(pending).split(b"\n")
                    pending[:] = lines.pop()
                    if state["open"] and any(is_hyprland_refresh_event(line) for line in lines):
                        refresh_snapshot(reset_selection=False)
                    return True

                sources.append(GLibUnix.fd_add_full(GLib.PRIORITY_DEFAULT, s2.fileno(), GLib.IO_IN | GLib.IO_HUP, on_hypr_event))
            except OSError:
                pass

        def on_quit(*_) -> bool:
            Gtk.main_quit()
            return True

        def on_usr1(*_) -> bool:
            toggle_overview()
            return True

        sources.append(GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, on_quit))
        sources.append(GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, on_quit))
        sources.append(GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, on_usr1))

        try:
            GLib.idle_add(preload_thumbnails)
            if not args.daemon:
                open_overview()
            Gtk.main()
        finally:
            for source_id in sources:
                GLib.source_remove(source_id)
            window.destroy()

    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    profile = detect_profile(args.profile)

    if args.render_png is not None:
        snapshot = load_snapshot(profile, demo=args.demo or not hyprland_socket2_path())
        render_snapshot_to_png(
            args.render_png,
            snapshot,
            width=args.width,
            height=args.height,
            selected_index=args.selected,
            filter_text=args.filter_text,
        )
        return 0

    if args.toggle and send_control_command("toggle"):
        return 0

    return run_interactive(args)


if __name__ == "__main__":
    raise SystemExit(main())
