"""Background Transformer, invented category glyphs, and vertical-lane Overview renderer.

Evolves the smoothstep easing, viewport framing, and depth-layer compositing
from config/wallpaper/animated_preview.py into a compositor-agnostic Overview
backdrop transformer and vertical category-lane workspace navigator.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import sys

import cairo
from PIL import Image

from catalog import (
    CategoryLane,
    CategorySpec,
    OverviewSnapshot,
    ROOT,
    WorkspaceCard,
    build_lanes,
    flatten_lanes,
    locate_in_lanes,
    normalized_lane_pan,
)

# Palette anchors from themes/palette.toml
OBSIDIAN = (17 / 255, 22 / 255, 25 / 255)
SLATE = (36 / 255, 50 / 255, 56 / 255)
JADE = (79 / 255, 174 / 255, 145 / 255)
COPPER = (196 / 255, 139 / 255, 89 / 255)
GOLD = (215 / 255, 175 / 255, 89 / 255)
LIMESTONE = (229 / 255, 221 / 255, 201 / 255)

REVEAL_DURATION_US = 260_000
CROSSFADE_DURATION_US = 320_000
PAN_DURATION_US = 360_000


def _import_wallpaper_colors():
    waybar_dir = str(ROOT / "config" / "waybar")
    if waybar_dir not in sys.path:
        sys.path.append(waybar_dir)
    try:
        from wallpaper_style import wallpaper_colors  # type: ignore
        return wallpaper_colors
    except ImportError:
        return None


def _import_load_scene():
    preview_dir = str(ROOT / "components" / "realm-preview")
    if preview_dir not in sys.path:
        sys.path.append(preview_dir)
    try:
        from bake import load_scene  # type: ignore
        return load_scene
    except ImportError:
        return None


_WALLPAPER_COLORS = _import_wallpaper_colors()
_LOAD_SCENE = _import_load_scene()


def hex_to_rgb(color: str) -> tuple[float, float, float]:
    value = color.lstrip("#")
    if len(value) != 6:
        return COPPER
    return (
        int(value[0:2], 16) / 255.0,
        int(value[2:4], 16) / 255.0,
        int(value[4:6], 16) / 255.0,
    )


def smoothstep(progress: float) -> float:
    clamped = max(0.0, min(1.0, progress))
    return clamped * clamped * (3.0 - 2.0 * clamped)


@dataclass
class Tween:
    """Reversible smoothstep tween in microseconds (reduced-motion aware)."""

    start: float = 0.0
    target: float = 0.0
    started_at: int = 0
    duration_us: int = PAN_DURATION_US

    def value(self, now_us: int) -> float:
        if self.duration_us <= 0 or self.start == self.target:
            return self.target
        progress = (now_us - self.started_at) / self.duration_us
        if progress >= 1.0:
            return self.target
        if progress <= 0.0:
            return self.start
        return self.start + (self.target - self.start) * smoothstep(progress)

    def moving(self, now_us: int) -> bool:
        if self.start == self.target or self.duration_us <= 0:
            return False
        return (now_us - self.started_at) < self.duration_us

    def set(self, target: float, now_us: int, *, animate: bool = True) -> bool:
        if math.isclose(target, self.target, abs_tol=1e-5) and not self.moving(now_us):
            return False
        current = self.value(now_us)
        if not animate or self.duration_us <= 0:
            self.start = target
            self.target = target
            self.started_at = now_us
            return not math.isclose(current, target, abs_tol=1e-5)
        self.start = current
        self.target = target
        self.started_at = now_us
        return True


def pil_to_cairo_surface(image: Image.Image) -> cairo.ImageSurface:
    """Convert a Pillow image into a premultiplied ARGB32 Cairo ImageSurface."""
    rgba = image.convert("RGBA")
    width, height = rgba.size
    buf = bytearray(rgba.tobytes("raw", "BGRa"))
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, width, height, width * 4)


def cover_viewport(src_size: tuple[int, int], dst_size: tuple[float, float], zoom: float = 1.0) -> tuple[float, float, float]:
    """Compute (x, y, scale) to cover dst_size while preserving aspect ratio."""
    src_w, src_h = max(1, src_size[0]), max(1, src_size[1])
    dst_w, dst_h = max(1.0, dst_size[0]), max(1.0, dst_size[1])
    scale = max(dst_w / src_w, dst_h / src_h) * zoom
    return (dst_w - src_w * scale) / 2.0, (dst_h - src_h * scale) / 2.0, scale


@dataclass
class BackdropMedia:
    """Decoded backdrop asset: either a single raster image or 3-layer parallax stack."""

    key: str
    size: tuple[int, int]
    dominant: tuple[float, float, float]
    accent: tuple[float, float, float]
    surface: cairo.ImageSurface | None = None
    layers: list[tuple[cairo.ImageSurface, float, float]] | None = None
    max_shift_px: float = 0.0


class BackdropCache:
    """Decode and cache wallpaper backdrops, card thumbnails, and accent colors."""

    def __init__(self, *, max_backdrop_width: int = 1600, max_thumb_width: int = 560) -> None:
        self.max_backdrop_width = max_backdrop_width
        self.max_thumb_width = max_thumb_width
        self._backdrops: dict[tuple[str, bool], BackdropMedia] = {}
        self._thumbs: dict[str, BackdropMedia] = {}

    def _sample_colors(self, path: Path | None) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        if path is None or not path.is_file() or _WALLPAPER_COLORS is None:
            return COPPER, GOLD
        try:
            info = path.stat()
            dom_hex, acc_hex = _WALLPAPER_COLORS(path, info.st_mtime_ns, info.st_size)
            return hex_to_rgb(dom_hex), hex_to_rgb(acc_hex)
        except Exception:
            return COPPER, GOLD

    def get_backdrop(self, wallpaper: Path | None, scene_dir: Path | None = None) -> BackdropMedia | None:
        key = (str(scene_dir or wallpaper or ""), bool(scene_dir))
        if key in self._backdrops:
            return self._backdrops[key]

        dominant, accent = self._sample_colors(wallpaper)

        if scene_dir is not None and _LOAD_SCENE is not None:
            try:
                size, shift, raw_layers = _LOAD_SCENE(scene_dir, layer_count=3)
                scale = min(1.0, self.max_backdrop_width / max(1, size[0]))
                scaled_size = (max(1, round(size[0] * scale)), max(1, round(size[1] * scale)))
                cairo_layers = []
                for image, depth, opacity in raw_layers:
                    if scale < 1.0:
                        image = image.resize(scaled_size, Image.Resampling.LANCZOS)
                    cairo_layers.append((pil_to_cairo_surface(image), depth, opacity))
                media = BackdropMedia(
                    key=key[0],
                    size=scaled_size,
                    dominant=dominant,
                    accent=accent,
                    layers=cairo_layers,
                    max_shift_px=shift * scale,
                )
                self._backdrops[key] = media
                return media
            except Exception:
                pass

        if wallpaper is None or not wallpaper.is_file():
            return None

        try:
            with Image.open(wallpaper) as source:
                source.thumbnail((self.max_backdrop_width, self.max_backdrop_width), Image.Resampling.LANCZOS)
                surface = pil_to_cairo_surface(source)
                media = BackdropMedia(
                    key=key[0],
                    size=source.size,
                    dominant=dominant,
                    accent=accent,
                    surface=surface,
                )
                self._backdrops[key] = media
                return media
        except Exception:
            return None

    def get_thumbnail(self, wallpaper: Path | None) -> BackdropMedia | None:
        if wallpaper is None or not wallpaper.is_file():
            return None
        key = str(wallpaper)
        if key in self._thumbs:
            return self._thumbs[key]
        dominant, accent = self._sample_colors(wallpaper)
        try:
            with Image.open(wallpaper) as source:
                source.thumbnail((self.max_thumb_width, self.max_thumb_width), Image.Resampling.LANCZOS)
                surface = pil_to_cairo_surface(source)
                media = BackdropMedia(
                    key=key,
                    size=source.size,
                    dominant=dominant,
                    accent=accent,
                    surface=surface,
                )
                self._thumbs[key] = media
                return media
        except Exception:
            return None


class BackgroundTransformer:
    """Animates Overview reveal, wallpaper crossfades, zoom, and spatial parallax pan."""

    def __init__(self, *, animate: bool = True, cache: BackdropCache | None = None) -> None:
        self.animate = animate
        self.cache = cache or BackdropCache()
        self.reveal = Tween(0.0, 0.0, 0, REVEAL_DURATION_US)
        self.crossfade = Tween(1.0, 1.0, 0, CROSSFADE_DURATION_US)
        self.pan_x = Tween(0.0, 0.0, 0, PAN_DURATION_US)
        self.pan_y = Tween(0.0, 0.0, 0, PAN_DURATION_US)
        self.current_backdrop: BackdropMedia | None = None
        self.previous_backdrop: BackdropMedia | None = None
        self._current_key: str = ""

    def set_reveal(self, target: float, now_us: int) -> bool:
        return self.reveal.set(max(0.0, min(1.0, target)), now_us, animate=self.animate)

    def focus_card(
        self,
        card: WorkspaceCard | None,
        *,
        lanes: list[CategoryLane],
        index: int,
        now_us: int,
        instant: bool = False,
    ) -> bool:
        changed = False
        target_x, target_y = normalized_lane_pan(lanes, index)
        animate = self.animate and not instant
        changed |= self.pan_x.set(target_x, now_us, animate=animate)
        changed |= self.pan_y.set(target_y, now_us, animate=animate)

        if card is not None:
            next_key = str(card.scene_dir or card.wallpaper or "")
            if next_key != self._current_key:
                next_media = self.cache.get_backdrop(card.wallpaper, card.scene_dir)
                if self.current_backdrop is not None and animate and next_media is not None:
                    self.previous_backdrop = self.current_backdrop
                    self.crossfade = Tween(0.0, 1.0, now_us, CROSSFADE_DURATION_US)
                else:
                    self.previous_backdrop = None
                    self.crossfade = Tween(1.0, 1.0, now_us, CROSSFADE_DURATION_US)
                self.current_backdrop = next_media
                self._current_key = next_key
                changed = True
        return changed

    def moving(self, now_us: int) -> bool:
        return (
            self.reveal.moving(now_us)
            or self.crossfade.moving(now_us)
            or self.pan_x.moving(now_us)
            or self.pan_y.moving(now_us)
        )

    def state_at(self, now_us: int) -> dict[str, float]:
        reveal = self.reveal.value(now_us)
        fade = self.crossfade.value(now_us)
        px = self.pan_x.value(now_us)
        py = self.pan_y.value(now_us)
        zoom = 1.0 + 0.065 * reveal
        scrim_alpha = 0.56 * reveal
        return {
            "reveal": reveal,
            "crossfade": fade,
            "pan_x": px,
            "pan_y": py,
            "zoom": zoom,
            "scrim_alpha": scrim_alpha,
        }

    def current_colors(self) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        if self.current_backdrop is not None:
            return self.current_backdrop.dominant, self.current_backdrop.accent
        return JADE, GOLD

    def draw_backdrop(self, ctx: cairo.Context, width: float, height: float, now_us: int) -> None:
        state = self.state_at(now_us)
        reveal = state["reveal"]
        fade = state["crossfade"]
        px = state["pan_x"]
        py = state["pan_y"]
        zoom = state["zoom"]

        ctx.set_source_rgb(*OBSIDIAN)
        ctx.paint()

        if self.previous_backdrop is not None and fade < 1.0:
            self._paint_media(ctx, self.previous_backdrop, width, height, px, py, zoom, alpha=1.0)
            if self.current_backdrop is not None:
                self._paint_media(ctx, self.current_backdrop, width, height, px, py, zoom, alpha=fade)
        elif self.current_backdrop is not None:
            self._paint_media(ctx, self.current_backdrop, width, height, px, py, zoom, alpha=1.0)

        ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], state["scrim_alpha"])
        ctx.paint()

        dominant, accent = self.current_colors()
        cx = width * (0.52 + 0.14 * px)
        cy = height * (0.48 + 0.14 * py)
        radius = max(width, height) * 0.72
        glow = cairo.RadialGradient(cx, cy, radius * 0.04, cx, cy, radius)
        glow.add_color_stop_rgba(0.0, dominant[0], dominant[1], dominant[2], 0.24 * reveal)
        glow.add_color_stop_rgba(0.55, accent[0], accent[1], accent[2], 0.08 * reveal)
        glow.add_color_stop_rgba(1.0, OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.44 * reveal)
        ctx.set_source(glow)
        ctx.paint()

    def _paint_media(
        self,
        ctx: cairo.Context,
        media: BackdropMedia,
        width: float,
        height: float,
        pan_x: float,
        pan_y: float,
        zoom: float,
        *,
        alpha: float,
    ) -> None:
        if alpha <= 0.0:
            return
        if media.layers:
            x, y, scale = cover_viewport(media.size, (width, height), zoom=zoom)
            overscan = 1.0 + 2.0 * media.max_shift_px / max(1, media.size[0])
            margin_y = media.size[1] * (overscan - 1.0) / 2.0
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(scale, scale)
            for surface, depth, opacity in media.layers:
                ctx.save()
                ctx.translate(pan_x * media.max_shift_px * depth - media.max_shift_px, pan_y * 14.0 * depth - margin_y)
                ctx.scale(overscan, overscan)
                ctx.set_source_surface(surface, 0, 0)
                ctx.paint_with_alpha(opacity * alpha)
                ctx.restore()
            ctx.restore()
        elif media.surface is not None:
            x, y, scale = cover_viewport(media.size, (width, height), zoom=zoom)
            shift_x = -pan_x * min(30.0, width * 0.018)
            shift_y = -pan_y * min(22.0, height * 0.022)
            ctx.save()
            ctx.translate(x + shift_x, y + shift_y)
            ctx.scale(scale, scale)
            ctx.set_source_surface(media.surface, 0, 0)
            ctx.paint_with_alpha(alpha)
            ctx.restore()


@dataclass(frozen=True)
class CardRect:
    """Screen-space rectangle for one workspace card inside a category lane."""

    card: WorkspaceCard
    index: int
    lane_index: int
    col_index: int
    x: float
    y: float
    width: float
    height: float
    recessed: bool = False

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height


@dataclass(frozen=True)
class LaneHeaderRect:
    """Screen-space hitbox for a vertical category glyph header on the left rail."""

    spec: CategorySpec
    lane_index: int
    first_flat_index: int
    x: float
    y: float
    width: float
    height: float
    medallion_cx: float
    medallion_cy: float
    medallion_r: float

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height


def compute_lane_layout(
    lanes: list[CategoryLane],
    width: float,
    height: float,
    *,
    reveal: float = 1.0,
) -> tuple[list[CardRect], list[LaneHeaderRect]]:
    """Lay out workspace categories vertically with horizontal sub-workspace lanes."""
    if not lanes:
        return [], []

    header_h = max(56.0, min(68.0, height * 0.064))
    footer_h = max(44.0, min(54.0, height * 0.050))
    margin_x = max(32.0, width * 0.034)
    margin_y = max(18.0, height * 0.024)

    rail_w = max(180.0, min(232.0, width * 0.135))
    rail_gap = max(18.0, width * 0.014)
    track_x = margin_x + rail_w + rail_gap
    track_w = max(240.0, width - track_x - margin_x)

    avail_h = max(200.0, height - header_h - footer_h - 2 * margin_y)
    lane_count = len(lanes)
    lane_gap = max(12.0, min(22.0, avail_h * 0.024))
    lane_h = (avail_h - lane_gap * (lane_count - 1)) / lane_count

    max_cols = max(len(lane.cards) for lane in lanes)
    has_branch = any(
        lane.spec.sub_style == "branch" and any(c.is_subworkspace for c in lane.cards)
        for lane in lanes
    )
    branch_gap = max(24.0, min(36.0, track_w * 0.022)) if has_branch else 0.0
    card_gap = max(12.0, min(18.0, track_w * 0.011))

    # Compute uniform primary card size across all vertical lanes so Column 0 aligns cleanly.
    total_gaps = card_gap * max(0, max_cols - 1) + (branch_gap - card_gap if has_branch and max_cols > 1 else 0.0)
    max_card_w_by_cols = (track_w - total_gaps) / max(1, max_cols)
    target_ratio = 1.62
    card_h = min(lane_h * 0.90, max_card_w_by_cols / target_ratio, 232.0)
    card_w = min(max_card_w_by_cols, card_h * target_ratio, 376.0)
    card_h = min(card_h, card_w / target_ratio)

    # Recessed sub-workspace dimensions for branched categories (e.g. DEV -> AI tools).
    sub_scale = 0.91
    sub_w = card_w * sub_scale
    sub_h = card_h * sub_scale

    # Vertical centering of the stacked lanes block inside avail_h.
    block_h = lane_count * lane_h + (lane_count - 1) * lane_gap
    origin_y = header_h + margin_y + (avail_h - block_h) / 2.0

    # Smooth entrance slide/scale driven by reveal.
    scale_t = 0.96 + 0.04 * reveal
    slide_x = (1.0 - reveal) * 16.0

    card_rects: list[CardRect] = []
    lane_headers: list[LaneHeaderRect] = []
    flat_cursor = 0

    for lane_idx, lane in enumerate(lanes):
        ly = origin_y + lane_idx * (lane_h + lane_gap)
        cy = ly + lane_h / 2.0
        medallion_r = max(20.0, min(25.0, lane_h * 0.16))
        medallion_cx = margin_x + medallion_r + 6.0 - slide_x * 0.5
        lane_headers.append(
            LaneHeaderRect(
                spec=lane.spec,
                lane_index=lane_idx,
                first_flat_index=flat_cursor,
                x=margin_x - slide_x * 0.5,
                y=ly + (lane_h - card_h) / 2.0,
                width=rail_w,
                height=card_h,
                medallion_cx=medallion_cx,
                medallion_cy=cy,
                medallion_r=medallion_r,
            )
        )

        cursor_x = track_x + slide_x
        for col_idx, card in enumerate(lane.cards):
            recessed = lane.spec.sub_style == "branch" and card.is_subworkspace and col_idx > 0
            if col_idx > 0:
                prev_sub = lane.cards[col_idx - 1].is_subworkspace
                is_branch_joint = lane.spec.sub_style == "branch" and card.is_subworkspace and not prev_sub
                cursor_x += branch_gap if is_branch_joint else card_gap

            w = (sub_w if recessed else card_w) * scale_t
            h = (sub_h if recessed else card_h) * scale_t
            y = cy - h / 2.0
            card_rects.append(
                CardRect(
                    card=card,
                    index=flat_cursor,
                    lane_index=lane_idx,
                    col_index=col_idx,
                    x=cursor_x,
                    y=y,
                    width=w,
                    height=h,
                    recessed=recessed,
                )
            )
            cursor_x += w
            flat_cursor += 1

    return card_rects, lane_headers


def draw_category_glyph(
    ctx: cairo.Context,
    glyph_id: str,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[float, float, float],
    alpha: float,
) -> None:
    """Draw an invented functional/associative vector glyph in Cairo (no font dependency)."""
    ctx.save()
    ctx.translate(cx, cy)
    s = radius * 0.56
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_width(max(1.5, radius * 0.085))

    if glyph_id == "media":
        # Play-aperture triangle + twin acoustic wave arcs
        ctx.move_to(-s * 0.72, -s * 0.56)
        ctx.line_to(s * 0.14, 0.0)
        ctx.line_to(-s * 0.72, s * 0.56)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.stroke()
        ctx.new_path()
        ctx.arc(s * 0.05, 0.0, s * 0.48, -0.68, 0.68)
        ctx.stroke()
        ctx.arc(s * 0.05, 0.0, s * 0.82, -0.78, 0.78)
        ctx.stroke()

    elif glyph_id == "dev":
        # Code chevrons < > framing a central Council diamond node
        ctx.move_to(-s * 0.36, -s * 0.54)
        ctx.line_to(-s * 0.88, 0.0)
        ctx.line_to(-s * 0.36, s * 0.54)
        ctx.stroke()
        ctx.move_to(s * 0.36, -s * 0.54)
        ctx.line_to(s * 0.88, 0.0)
        ctx.line_to(s * 0.36, s * 0.54)
        ctx.stroke()
        ctx.move_to(0.0, -s * 0.34)
        ctx.line_to(s * 0.28, 0.0)
        ctx.line_to(0.0, s * 0.34)
        ctx.line_to(-s * 0.28, 0.0)
        ctx.close_path()
        ctx.fill()

    elif glyph_id == "system":
        # Solar telemetry wheel (8 cardinal/intercardinal teeth + core ring)
        for i in range(8):
            angle = i * math.pi / 4.0
            ctx.move_to(math.cos(angle) * s * 0.56, math.sin(angle) * s * 0.56)
            ctx.line_to(math.cos(angle) * s * 0.90, math.sin(angle) * s * 0.90)
        ctx.stroke()
        ctx.arc(0.0, 0.0, s * 0.54, 0.0, math.tau)
        ctx.stroke()
        ctx.arc(0.0, 0.0, s * 0.18, 0.0, math.tau)
        ctx.fill()

    elif glyph_id == "private":
        # Stepped vault shield enclosing a keyhole seal
        ctx.move_to(0.0, -s * 0.86)
        ctx.line_to(s * 0.72, -s * 0.52)
        ctx.line_to(s * 0.64, s * 0.18)
        ctx.line_to(0.0, s * 0.88)
        ctx.line_to(-s * 0.64, s * 0.18)
        ctx.line_to(-s * 0.72, -s * 0.52)
        ctx.close_path()
        ctx.stroke()
        ctx.arc(0.0, -s * 0.12, s * 0.18, 0.0, math.tau)
        ctx.fill()
        ctx.move_to(0.0, s * 0.02)
        ctx.line_to(0.0, s * 0.42)
        ctx.stroke()

    elif glyph_id == "arc":
        # Ascending stepped creation arch + rising apex ember
        ctx.move_to(-s * 0.86, s * 0.52)
        ctx.line_to(-s * 0.48, s * 0.52)
        ctx.line_to(-s * 0.48, s * 0.14)
        ctx.line_to(-s * 0.16, s * 0.14)
        ctx.line_to(-s * 0.16, -s * 0.22)
        ctx.line_to(s * 0.16, -s * 0.22)
        ctx.line_to(s * 0.16, s * 0.14)
        ctx.line_to(s * 0.48, s * 0.14)
        ctx.line_to(s * 0.48, s * 0.52)
        ctx.line_to(s * 0.86, s * 0.52)
        ctx.stroke()
        ctx.arc(0.0, -s * 0.62, s * 0.18, 0.0, math.tau)
        ctx.fill()

    elif glyph_id == "practice":
        # Obsidian mirror ring + crescent + lower ripple
        ctx.arc(0.0, -s * 0.04, s * 0.66, 0.0, math.tau)
        ctx.stroke()
        ctx.arc(s * 0.18, -s * 0.04, s * 0.40, math.pi * 0.62, math.pi * 1.38)
        ctx.stroke()
        ctx.arc(0.0, s * 0.66, s * 0.34, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()

    elif glyph_id == "companion":
        # Upright portrait folio / witness eye
        ctx.rectangle(-s * 0.58, -s * 0.82, s * 1.16, s * 1.64)
        ctx.stroke()
        ctx.move_to(-s * 0.42, 0.0)
        ctx.curve_to(-s * 0.18, -s * 0.34, s * 0.18, -s * 0.34, s * 0.42, 0.0)
        ctx.curve_to(s * 0.18, s * 0.34, -s * 0.18, s * 0.34, -s * 0.42, 0.0)
        ctx.stroke()
        ctx.arc(0.0, 0.0, s * 0.13, 0.0, math.tau)
        ctx.fill()

    else:
        # Four-corner stepped diamond for dynamic lanes
        ctx.move_to(0.0, -s * 0.82)
        ctx.line_to(s * 0.82, 0.0)
        ctx.line_to(0.0, s * 0.82)
        ctx.line_to(-s * 0.82, 0.0)
        ctx.close_path()
        ctx.stroke()
        ctx.arc(0.0, 0.0, s * 0.18, 0.0, math.tau)
        ctx.fill()

    ctx.restore()


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    radius = min(r, w / 2.0, h / 2.0)
    ctx.new_sub_path()
    ctx.arc(x + w - radius, y + radius, radius, -math.pi / 2, 0)
    ctx.arc(x + w - radius, y + h - radius, radius, 0, math.pi / 2)
    ctx.arc(x + radius, y + h - radius, radius, math.pi / 2, math.pi)
    ctx.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def _truncate_text(ctx: cairo.Context, text: str, max_width: float) -> str:
    if not text or max_width <= 8:
        return ""
    if ctx.text_extents(text).width <= max_width:
        return text
    ellipsis = "…"
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if ctx.text_extents(text[:mid] + ellipsis).width <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return (text[:lo] + ellipsis) if lo > 0 else ellipsis


def _draw_pill(
    ctx: cairo.Context,
    x: float,
    y: float,
    text: str,
    *,
    font_size: float,
    bg: tuple[float, float, float, float],
    fg: tuple[float, float, float, float],
    border: tuple[float, float, float, float] | None = None,
    pad_x: float = 9.0,
    pad_y: float = 4.0,
    bold: bool = False,
    max_width: float | None = None,
) -> float:
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(font_size)
    label = _truncate_text(ctx, text, max_width - 2 * pad_x) if max_width else text
    ext = ctx.text_extents(label)
    w = ext.width + 2 * pad_x
    h = font_size + 2 * pad_y
    _rounded_rect(ctx, x, y, w, h, h / 2.0)
    ctx.set_source_rgba(*bg)
    ctx.fill_preserve()
    if border is not None:
        ctx.set_source_rgba(*border)
        ctx.set_line_width(1.0)
        ctx.stroke()
    else:
        ctx.new_path()
    ctx.set_source_rgba(*fg)
    ctx.move_to(x + pad_x - ext.x_bearing, y + pad_y + font_size * 0.82)
    ctx.show_text(label)
    return w


def _draw_lane_rail(
    ctx: cairo.Context,
    lanes: list[CategoryLane],
    lane_headers: list[LaneHeaderRect],
    card_rects: list[CardRect],
    *,
    selected_lane: int,
    transformer: BackgroundTransformer,
    alpha: float,
) -> None:
    if not lane_headers:
        return

    # Subtle vertical spine connecting category medallions down the left rail.
    if len(lane_headers) > 1:
        first_h = lane_headers[0]
        last_h = lane_headers[-1]
        spine = cairo.LinearGradient(first_h.medallion_cx, first_h.medallion_cy, last_h.medallion_cx, last_h.medallion_cy)
        spine.add_color_stop_rgba(0.0, COPPER[0], COPPER[1], COPPER[2], 0.18 * alpha)
        spine.add_color_stop_rgba(0.5, GOLD[0], GOLD[1], GOLD[2], 0.36 * alpha)
        spine.add_color_stop_rgba(1.0, COPPER[0], COPPER[1], COPPER[2], 0.18 * alpha)
        ctx.set_source(spine)
        ctx.set_line_width(1.5)
        ctx.move_to(first_h.medallion_cx, first_h.medallion_cy + first_h.medallion_r)
        ctx.line_to(last_h.medallion_cx, last_h.medallion_cy - last_h.medallion_r)
        ctx.stroke()

    rects_by_lane: dict[int, list[CardRect]] = {}
    for rect in card_rects:
        rects_by_lane.setdefault(rect.lane_index, []).append(rect)

    for header in lane_headers:
        lane = lanes[header.lane_index]
        is_focused_lane = header.lane_index == selected_lane
        if is_focused_lane:
            dominant, accent = transformer.current_colors()
        else:
            first_card = lane.cards[0] if lane.cards else None
            thumb = transformer.cache.get_thumbnail(first_card.wallpaper) if first_card else None
            dominant = thumb.dominant if thumb else COPPER
            accent = thumb.accent if thumb else GOLD

        cx, cy, r = header.medallion_cx, header.medallion_cy, header.medallion_r

        # Horizontal connector line between adjacent cards / branched sub-workspaces.
        lane_cards = rects_by_lane.get(header.lane_index, [])
        if lane_cards:
            first_rect = lane_cards[0]
            # Subtle lead-in tick from rail label into Column 0
            lead_x1 = header.x + header.width - 8.0
            lead_x2 = first_rect.x - 4.0
            if lead_x2 > lead_x1:
                ctx.set_source_rgba(
                    accent[0] if is_focused_lane else COPPER[0],
                    accent[1] if is_focused_lane else COPPER[1],
                    accent[2] if is_focused_lane else COPPER[2],
                    (0.75 if is_focused_lane else 0.25) * alpha,
                )
                ctx.set_line_width(1.6 if is_focused_lane else 1.0)
                ctx.move_to(lead_x1, cy)
                ctx.line_to(lead_x2, cy)
                ctx.stroke()

            for prev_rect, next_rect in zip(lane_cards, lane_cards[1:]):
                x1 = prev_rect.x + prev_rect.width + 2.0
                x2 = next_rect.x - 2.0
                if x2 <= x1:
                    continue
                is_branch_joint = lane.spec.sub_style == "branch" and next_rect.recessed and not prev_rect.recessed
                ctx.set_source_rgba(
                    accent[0] if is_focused_lane else COPPER[0],
                    accent[1] if is_focused_lane else COPPER[1],
                    accent[2] if is_focused_lane else COPPER[2],
                    (0.85 if is_branch_joint else 0.45 if is_focused_lane else 0.24) * alpha,
                )
                ctx.set_line_width(2.0 if is_branch_joint else 1.2)
                ctx.move_to(x1, cy)
                ctx.line_to(x2, cy)
                ctx.stroke()
                if is_branch_joint:
                    mid_x = (x1 + x2) / 2.0
                    ctx.arc(mid_x, cy, 3.2, 0.0, math.tau)
                    ctx.fill()

        # Medallion outer halo when focused
        if is_focused_lane:
            ctx.arc(cx, cy, r + 5.0, 0.0, math.tau)
            ctx.set_source_rgba(accent[0], accent[1], accent[2], 0.22 * alpha)
            ctx.fill()

        # Carved obsidian medallion background + ring
        ctx.arc(cx, cy, r, 0.0, math.tau)
        ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], (0.94 if is_focused_lane else 0.84) * alpha)
        ctx.fill_preserve()
        ctx.set_source_rgba(
            accent[0] if is_focused_lane else dominant[0],
            accent[1] if is_focused_lane else dominant[1],
            accent[2] if is_focused_lane else dominant[2],
            (0.95 if is_focused_lane else 0.48) * alpha,
        )
        ctx.set_line_width(2.0 if is_focused_lane else 1.2)
        ctx.stroke()

        # Invented associative category glyph inside medallion
        glyph_color = accent if is_focused_lane else LIMESTONE
        draw_category_glyph(ctx, header.spec.glyph, cx, cy, r, glyph_color, (0.98 if is_focused_lane else 0.78) * alpha)

        # Category title + subtitle + sub-space badge
        text_x = cx + r + 13.0
        text_max_w = max(40.0, header.x + header.width - text_x - 10.0)
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(13.0)
        ctx.set_source_rgba(
            GOLD[0] if is_focused_lane else LIMESTONE[0],
            GOLD[1] if is_focused_lane else LIMESTONE[1],
            GOLD[2] if is_focused_lane else LIMESTONE[2],
            (0.98 if is_focused_lane else 0.86) * alpha,
        )
        ctx.move_to(text_x, cy - 2.0)
        ctx.show_text(_truncate_text(ctx, header.spec.title.upper(), text_max_w))

        sub_count = sum(1 for c in lane.cards if c.is_subworkspace)
        subtitle = header.spec.subtitle
        if lane.spec.sub_style == "branch" and sub_count > 0:
            subtitle = f"1 core · {sub_count} sub"
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(10.5)
        ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], (0.76 if is_focused_lane else 0.50) * alpha)
        ctx.move_to(text_x, cy + 14.0)
        ctx.show_text(_truncate_text(ctx, subtitle, text_max_w))


def _draw_card(
    ctx: cairo.Context,
    rect: CardRect,
    *,
    selected: bool,
    transformer: BackgroundTransformer,
    alpha: float,
) -> None:
    card = rect.card
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    thumb = transformer.cache.get_thumbnail(card.wallpaper)
    dominant = thumb.dominant if thumb else COPPER
    accent = thumb.accent if thumb else GOLD
    radius = 10.0 if rect.recessed else 12.0

    # Soft elevation shadow
    for spread, shadow_alpha in ((11.0, 0.13), (4.5, 0.22)):
        _rounded_rect(ctx, x - spread * 0.35, y + spread * 0.45, w + spread * 0.7, h + spread * 0.6, radius + 2.0)
        ctx.set_source_rgba(0.02, 0.03, 0.04, shadow_alpha * alpha)
        ctx.fill()

    # Outer selection glow
    if selected:
        _rounded_rect(ctx, x - 3.5, y - 3.5, w + 7.0, h + 7.0, radius + 3.0)
        ctx.set_source_rgba(accent[0], accent[1], accent[2], 0.28 * alpha)
        ctx.fill()

    ctx.save()
    _rounded_rect(ctx, x, y, w, h, radius)
    ctx.clip()

    ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.96 * alpha)
    ctx.paint()

    if thumb is not None and thumb.surface is not None:
        zoom = 1.07 if selected else 1.02
        vx, vy, vscale = cover_viewport(thumb.size, (w, h), zoom=zoom)
        ctx.save()
        ctx.translate(x + vx, y + vy)
        ctx.scale(vscale, vscale)
        ctx.set_source_surface(thumb.surface, 0, 0)
        base_opacity = 0.92 if selected else (0.64 if rect.recessed else 0.76)
        ctx.paint_with_alpha(base_opacity * alpha)
        ctx.restore()

    scrim = cairo.LinearGradient(x, y, x, y + h)
    scrim.add_color_stop_rgba(0.0, OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], (0.16 if selected else 0.32) * alpha)
    scrim.add_color_stop_rgba(0.55, OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], (0.30 if selected else 0.46) * alpha)
    scrim.add_color_stop_rgba(1.0, OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.92 * alpha)
    ctx.set_source(scrim)
    ctx.paint()

    # Top shimmer bar
    top_grad = cairo.LinearGradient(x, y, x + w, y)
    top_grad.add_color_stop_rgba(0.0, dominant[0], dominant[1], dominant[2], 0.0)
    top_grad.add_color_stop_rgba(0.5, accent[0], accent[1], accent[2], (0.95 if selected else 0.50) * alpha)
    top_grad.add_color_stop_rgba(1.0, dominant[0], dominant[1], dominant[2], 0.0)
    ctx.set_source(top_grad)
    ctx.rectangle(x, y, w, 2.5 if selected else 1.5)
    ctx.fill()

    # Mini workspace viewport below the top badge row
    footer_band = max(46.0, min(58.0, h * 0.32))
    mini_pad = 10.0
    mini_x = x + mini_pad
    mini_y = y + 30.0
    mini_w = w - 2 * mini_pad
    mini_h = max(20.0, h - footer_band - 34.0)

    if card.clients:
        for tile in card.clients[:8]:
            tx = mini_x + tile.nx * mini_w + 2.0
            ty = mini_y + tile.ny * mini_h + 2.0
            tw = max(16.0, tile.nw * mini_w - 4.0)
            th = max(12.0, tile.nh * mini_h - 4.0)
            tw = min(tw, mini_x + mini_w - tx)
            th = min(th, mini_y + mini_h - ty)
            if tw <= 4 or th <= 4:
                continue
            _rounded_rect(ctx, tx, ty, tw, th, 4.0)
            ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], (0.74 if tile.focused else 0.62) * alpha)
            ctx.fill_preserve()
            border_col = JADE if tile.focused else (accent if selected else COPPER)
            ctx.set_source_rgba(border_col[0], border_col[1], border_col[2], (0.92 if tile.focused else 0.55) * alpha)
            ctx.set_line_width(1.3 if tile.focused else 1.0)
            ctx.stroke()

            if tw >= 44 and th >= 20:
                ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(9.0)
                tile_label = _truncate_text(ctx, tile.label, tw - 8)
                ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.90 * alpha)
                ctx.move_to(tx + 5.0, ty + 12.5)
                ctx.show_text(tile_label)

    # Top-left SUB tag for recessed sub-workspaces
    badge_y = y + 8.0
    if rect.recessed:
        _draw_pill(
            ctx,
            x + 9.0,
            badge_y,
            "SUB",
            font_size=8.5,
            bg=(SLATE[0], SLATE[1], SLATE[2], 0.78 * alpha),
            fg=(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.78 * alpha),
            border=(accent[0], accent[1], accent[2], 0.40 * alpha),
            pad_x=6.0,
            pad_y=2.5,
            bold=True,
        )

    # Top-right badges: ACTIVE + shortcut
    cursor_right = x + w - 8.0
    if card.shortcut:
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(9.5)
        key_w = ctx.text_extents(card.shortcut).width + 13.0
        _draw_pill(
            ctx,
            cursor_right - key_w,
            badge_y,
            card.shortcut,
            font_size=9.5,
            bg=(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.80 * alpha),
            fg=(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.92 * alpha),
            border=(COPPER[0], COPPER[1], COPPER[2], 0.55 * alpha),
            pad_x=6.5,
            pad_y=2.5,
            bold=True,
        )
        cursor_right -= key_w + 5.0

    if card.active:
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(9.0)
        live_w = ctx.text_extents("ACTIVE").width + 13.0
        _draw_pill(
            ctx,
            cursor_right - live_w,
            badge_y,
            "ACTIVE",
            font_size=9.0,
            bg=(JADE[0], JADE[1], JADE[2], 0.26 * alpha),
            fg=(JADE[0], JADE[1], JADE[2], 1.0 * alpha),
            border=(JADE[0], JADE[1], JADE[2], 0.78 * alpha),
            pad_x=6.5,
            pad_y=2.5,
            bold=True,
        )

    # Bottom metadata: number pill + name + apps/empty summary
    meta_y = y + h - footer_band
    num_w = _draw_pill(
        ctx,
        x + 10.0,
        meta_y + 4.0,
        card.display_number,
        font_size=10.5,
        bg=(accent[0], accent[1], accent[2], (0.28 if selected else 0.16) * alpha),
        fg=(GOLD[0] if selected else LIMESTONE[0], GOLD[1] if selected else LIMESTONE[1], GOLD[2] if selected else LIMESTONE[2], 0.98 * alpha),
        border=(accent[0], accent[1], accent[2], (0.80 if selected else 0.40) * alpha),
        pad_x=6.5,
        pad_y=2.5,
        bold=True,
    )

    name_x = x + 10.0 + num_w + 7.0
    name_max_w = x + w - 10.0 - name_x
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(13.0 if rect.recessed else 14.0)
    ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.98 * alpha)
    ctx.move_to(name_x, meta_y + 17.0)
    ctx.show_text(_truncate_text(ctx, card.name, name_max_w))

    sub_y = meta_y + 33.0
    if card.clients:
        if card.private:
            count_word = "window" if len(card.clients) == 1 else "windows"
            summary = f"Private · {len(card.clients)} {count_word}"
        else:
            unique_apps: list[str] = []
            for tile in card.clients:
                if tile.label not in unique_apps:
                    unique_apps.append(tile.label)
            summary = " · ".join(unique_apps[:3])
            if len(card.clients) > 3:
                summary += f" +{len(card.clients) - 3}"
    else:
        summary = "Empty"

    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(10.5)
    ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], (0.82 if card.clients else 0.54) * alpha)
    ctx.move_to(x + 10.0, sub_y)
    ctx.show_text(_truncate_text(ctx, summary, w - 20.0))

    ctx.restore()

    # Crisp card border
    _rounded_rect(ctx, x, y, w, h, radius)
    if selected:
        ctx.set_source_rgba(accent[0], accent[1], accent[2], 0.98 * alpha)
        ctx.set_line_width(2.3)
    elif card.active:
        ctx.set_source_rgba(JADE[0], JADE[1], JADE[2], 0.85 * alpha)
        ctx.set_line_width(1.8)
    else:
        ctx.set_source_rgba(COPPER[0], COPPER[1], COPPER[2], (0.28 if rect.recessed else 0.38) * alpha)
        ctx.set_line_width(1.0 if rect.recessed else 1.1)
    ctx.stroke()


def render_overview_frame(
    ctx: cairo.Context,
    width: float,
    height: float,
    snapshot: OverviewSnapshot,
    lanes: list[CategoryLane],
    selected_index: int,
    transformer: BackgroundTransformer,
    now_us: int,
    *,
    filter_text: str = "",
    filtering: bool = False,
) -> tuple[list[CardRect], list[LaneHeaderRect]]:
    """Render the complete Overview + Background Transformer frame via Cairo."""
    transformer.draw_backdrop(ctx, width, height, now_us)
    state = transformer.state_at(now_us)
    reveal = state["reveal"]
    dominant, accent = transformer.current_colors()

    card_rects, lane_headers = compute_lane_layout(lanes, width, height, reveal=reveal)
    if reveal <= 0.01:
        return card_rects, lane_headers

    visible_cards = flatten_lanes(lanes)
    selected_lane, _selected_col = locate_in_lanes(lanes, selected_index) if visible_cards else (-1, 0)

    # Top header bar
    header_h = max(56.0, min(68.0, height * 0.064))
    ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.62 * reveal)
    ctx.rectangle(0, 0, width, header_h)
    ctx.fill()

    rule_grad = cairo.LinearGradient(0, header_h, width, header_h)
    rule_grad.add_color_stop_rgba(0.0, dominant[0], dominant[1], dominant[2], 0.0)
    rule_grad.add_color_stop_rgba(0.5, accent[0], accent[1], accent[2], 0.55 * reveal)
    rule_grad.add_color_stop_rgba(1.0, dominant[0], dominant[1], dominant[2], 0.0)
    ctx.set_source(rule_grad)
    ctx.rectangle(0, header_h - 1.0, width, 1.0)
    ctx.fill()

    pad_x = max(32.0, width * 0.034)
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(14.0)
    ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.96 * reveal)
    ctx.move_to(pad_x, header_h * 0.58)
    ctx.show_text("KAWIILWM  OVERVIEW")
    title_w = ctx.text_extents("KAWIILWM  OVERVIEW").width

    profile_label = "CREATIVE · 12" if snapshot.profile == "creative" else "COMPARTMENTS"
    _draw_pill(
        ctx,
        pad_x + title_w + 14.0,
        header_h * 0.5 - 10.5,
        profile_label,
        font_size=10.5,
        bg=(SLATE[0], SLATE[1], SLATE[2], 0.85 * reveal),
        fg=(GOLD[0], GOLD[1], GOLD[2], 0.95 * reveal),
        border=(COPPER[0], COPPER[1], COPPER[2], 0.55 * reveal),
        pad_x=9.0,
        pad_y=3.5,
        bold=True,
    )

    if filtering or filter_text:
        prompt = f"/ {filter_text}_" if filtering else f"/ {filter_text}"
        box_w = min(380.0, width * 0.34)
        box_x = (width - box_w) / 2.0
        box_y = header_h * 0.5 - 14.0
        _rounded_rect(ctx, box_x, box_y, box_w, 28.0, 14.0)
        ctx.set_source_rgba(SLATE[0], SLATE[1], SLATE[2], 0.92 * reveal)
        ctx.fill_preserve()
        ctx.set_source_rgba(JADE[0], JADE[1], JADE[2], 0.90 * reveal)
        ctx.set_line_width(1.3)
        ctx.stroke()
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(12.5)
        ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.98 * reveal)
        ctx.move_to(box_x + 14.0, box_y + 18.5)
        ctx.show_text(_truncate_text(ctx, prompt, box_w - 28.0))
    elif visible_cards and 0 <= selected_index < len(visible_cards):
        focused = visible_cards[selected_index]
        count = len(focused.clients)
        detail = f"{focused.group}  /  {focused.display_number} · {focused.name}"
        if count:
            detail += f"  ({count} {'window' if count == 1 else 'windows'})"
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(13.5)
        ext = ctx.text_extents(detail)
        ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.92 * reveal)
        ctx.move_to((width - ext.width) / 2.0, header_h * 0.58)
        ctx.show_text(detail)

    active_card = next((c for c in snapshot.cards if c.active), None)
    if active_card is not None:
        active_label = f"CURRENT: {active_card.display_number} {active_card.name}"
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(10.5)
        pill_w = ctx.text_extents(active_label).width + 18.0
        _draw_pill(
            ctx,
            width - pad_x - pill_w,
            header_h * 0.5 - 10.5,
            active_label,
            font_size=10.5,
            bg=(JADE[0], JADE[1], JADE[2], 0.20 * reveal),
            fg=(JADE[0], JADE[1], JADE[2], 0.98 * reveal),
            border=(JADE[0], JADE[1], JADE[2], 0.65 * reveal),
            pad_x=9.0,
            pad_y=3.5,
            bold=True,
        )

    # Vertical category rail + connectors + cards
    if card_rects:
        _draw_lane_rail(
            ctx,
            lanes,
            lane_headers,
            card_rects,
            selected_lane=selected_lane,
            transformer=transformer,
            alpha=reveal,
        )
        for rect in card_rects:
            _draw_card(
                ctx,
                rect,
                selected=(rect.index == selected_index),
                transformer=transformer,
                alpha=reveal,
            )
    else:
        msg = f'No workspaces match "{filter_text}" — press Esc to clear filter'
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(15.0)
        ext = ctx.text_extents(msg)
        ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.80 * reveal)
        ctx.move_to((width - ext.width) / 2.0, height * 0.5)
        ctx.show_text(msg)

    # Bottom navigation hint bar
    footer_h = max(44.0, min(54.0, height * 0.050))
    footer_y = height - footer_h
    ctx.set_source_rgba(OBSIDIAN[0], OBSIDIAN[1], OBSIDIAN[2], 0.60 * reveal)
    ctx.rectangle(0, footer_y, width, footer_h)
    ctx.fill()

    hints = [
        ("Up/Down or j/k", "Category"),
        ("Left/Right or h/l", "Sub-spaces"),
        ("Enter", "Switch"),
        ("m", "Move window"),
        ("1–0 / F11–12", "Jump"),
        ("/", "Filter"),
        ("Esc", "Close"),
    ]
    hint_line = "    ·    ".join(f"{keys}  {action}" for keys, action in hints)
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(11.5)
    ext = ctx.text_extents(hint_line)
    ctx.set_source_rgba(LIMESTONE[0], LIMESTONE[1], LIMESTONE[2], 0.72 * reveal)
    ctx.move_to(max(pad_x, (width - ext.width) / 2.0), footer_y + footer_h * 0.58)
    ctx.show_text(_truncate_text(ctx, hint_line, width - 2 * pad_x))

    return card_rects, lane_headers


def render_snapshot_to_png(
    output_path: Path,
    snapshot: OverviewSnapshot,
    *,
    width: int = 1920,
    height: int = 1080,
    selected_index: int | None = None,
    filter_text: str = "",
) -> Path:
    """Headless Cairo PNG render for visual review and automated testing."""
    filtered = [card for card in snapshot.cards if card.matches_filter(filter_text)]
    lanes = build_lanes(filtered, snapshot.profile)
    visible = flatten_lanes(lanes)
    if selected_index is None:
        selected_index = next((i for i, c in enumerate(visible) if c.active), 0)
    selected_index = max(0, min(len(visible) - 1, selected_index)) if visible else 0

    transformer = BackgroundTransformer(animate=False)
    transformer.set_reveal(1.0, 0)
    if visible:
        transformer.focus_card(visible[selected_index], lanes=lanes, index=selected_index, now_us=0, instant=True)

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)
    render_overview_frame(
        ctx,
        width,
        height,
        snapshot,
        lanes,
        selected_index,
        transformer,
        0,
        filter_text=filter_text,
        filtering=bool(filter_text),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    surface.write_to_png(str(output_path))
    return output_path
