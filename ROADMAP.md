# KawiilWM roadmap

## Current priorities

Hyprland is the KawiilWM session. [Niri experiments](prototypes/niri-reference/README.md) are archived.

The [creative workspace candidate](config/hyprland/creative.md) introduces the
twelve-workspace ChaacUX layout on Fedora. Its trial covers orientation,
keyboard navigation, capture, return, and static workspace artwork.

1. Trial the consolidated Hyprland session at login. Verify the four
   compartments, wallpaper transitions, Ribbon and medallion, Waybar panels,
   app routing, scratchpad, lock, and the monitor layout. Rehearse rollback
   before changing the live symlink.
2. Reuse the existing GTK and Waybar components for the desktop. Evaluate a
   Hyprland backend for Three Realms and Overview. Use the archived Niri backend and reduced-motion profile as references.
3. Review the SDDM candidate and conceptual login art together. Keep modern
   concept art identified and resolve glyph provenance before distribution.
4. Try Fedora first. Keep Void and NixOS preview recipes and verify their
   session and power integration independently.
5. Keep the local Council planner available. Evaluate the provider-backed
   prototype separately before exposing any network or CLI integration in the
   desktop. Retain manual compartment assignments; see the
   [compartment advisor proposal](docs/ideas.md#compartment-advisor-app-clusters).
   Verify [DEV provider routing](config/hyprland/README.md#dev-provider-workspaces)
   for ChatGPT, Claude, Gemini, and Factory/Droid in a candidate session.
6. The separate Wayland compositor remains a design proposal. See the
   [foundation options](docs/ideas.md#kawiilwm-compositor) before committing to
   a compositor, fork, or plugin.

## ChaacUX acceptance history

ChaacUX owns the desktop components, themes, and preview and integration
instructions. The sibling Chaac Assist workspace tracks workstation diagnosis,
the observed setup, and recovery. Each development project owns its own
toolchain and checks. A checked-in configuration is not proof that it is active.

## Where we are

| Area | Status |
| --- | --- |
| Terminal | The [Xibalba theme and isolated Ghostty preview](README.md#xibalba-v01-for-ghostty) and [Niri shortcut](prototypes/niri-reference/config/niri/terminal.kdl) are checked in. Chaac Assist records a config check and a preview smoke test, not a normal work trial. |
| Bar | [Waybar v0.1](config/waybar/README.md) integrates the Tzolk’in indicator and GTK inset, [Diagnostics and Bluetooth dropdowns](components/diagnostics/README.md), and the far-left copper **Power menu** (inert preview + live confirmed actions). The repeat desktop login, live Waybar rollback, and nested startup rehearsals passed. |
| Wallpaper | The [layered Three Realms landscape](config/wallpaper/three-realms.md#layered-landscape) is live on `HDMI-A-1`, with a [focus-following Overview backdrop](config/wallpaper/three-realms.md#focus-following-overview). The composite watcher and Parra provide the workspace fallback. The [preview tools](components/realm-preview/README.md) support isolated comparison. |
| Layout | The [Niri column separation preview](prototypes/niri-reference/config/niri/README.md) (`column-gutters.kdl`, `columns-preview.sh`) is checked in as an isolated nested comparison, separate from wallpaper switching. |

On 29 November 2026, the live Niri session was observed running one ChaacUX
Waybar at the top of the screen (with `power_panel.py`, `bluetooth_panel.py`,
and `panel.py` servers active), `earth_realm.py`, `parra daemon` (0.2.1,
`heaven.jpg` saved default), and `swaybg` (`terrestrial/composite.png` in
Overview). The active `~/.config/niri/config.kdl`, its rollback backup
(`config.kdl.pre-chaacux-waybar.y1n9ny4t`), and the repository’s
`prototypes/niri-reference/config.kdl` all passed `niri validate -c`.

## Historical naming decision

- **Window manager name (9 Dec 2026):** The ChaacUX window manager is named
  **KawiilWM**, after K’awiil (God K); see the [README](README.md#kawiilwm).
  Use `kawiilwm` in commands, packages, and paths. The intent is a new
  compositor (user decision, 9 Dec 2026), recorded in
  [`docs/ideas.md`](docs/ideas.md#kawiilwm-compositor) and not scheduled.
  At that point Niri was the reference and no milestone depended on the compositor.

## Waybar and Tzolk’in acceptance

Use the current **top** bar and confirm what's running before testing. The
older `docs/plans/waybar-tzolkin-preview.md` describes a bottom-bar preview
alongside the stock bar; don't start a second bar to recreate that setup.

- [x] **Pass (user-confirmed, live visual):** Switch workspaces and focus a window with a
  long title. Check that the focused workspace, Power menu, status controls,
  Bluetooth, Diagnostics, calendar name, and glyph stay legible.
- [x] **Pass (live):** Hover for the tooltip and open the calendar inset. Check
  that its date and sign match the bar. Click again to focus the same inset;
  dismiss it with **Escape** and confirm the bar remains usable.
- [x] **Pass (checkout, re-verified 29 Nov 2026):** Run
  `python3 -B -m unittest discover -s components/tzolkin -v` and
  `python3 -B -m unittest discover -s components/diagnostics -v` from the
  checkout root. Review the candidate configuration, runtime dependencies,
  glyph assets and credits together. Keep the unresolved Imix provenance
  question visible in the decision.
- [x] **Pass (user-confirmed repeat login):** The user confirmed the bar and
  Tzolk’in inset worked after signing back in to Niri.
- [x] **Pass (nested startup rehearsal, 1 Dec 2026):** Started two isolated
  Niri sessions using the active configuration’s Waybar startup entry, each
  with a private session bus and inert Power menu. Each launch produced one
  `chaacux` top surface, one Waybar process, and one of each panel server
  (Power, Bluetooth, Diagnostics), stable for 15 seconds. The nested bar
  and panel processes exited with each rehearsal. The same live processes
  and Niri surfaces were present before and after.
- [x] **Pass (live Waybar-only rollback, 1 Dec 2026):** Backed up the active
  Niri config and validated a temporary variant that changed only the Waybar
  startup entry. Loaded the variant in the current session and verified that
  exactly one stock Waybar process and surface stayed up for 15 seconds.
  Reloaded the original config and restored one ChaacUX bar with its three
  panel servers. The Niri and wallpaper processes stayed running, the startup
  file was unchanged, and GNOME was untouched. This was a process and
  compositor-surface check, not a manual stock-bar usability test.

**Live result:** Hover, click, visual legibility, and Escape passed for the
Tzolk’in inset (inset matched bar date; second launch focused the same inset).
Single top ChaacUX Waybar instance confirmed running on 29 November 2026 with
no stock Waybar running. The user confirmed workspace-switch and long-title
legibility.

**Checkout result (29 Nov 2026):**
- **Pass:** 9/9 `components/tzolkin` tests and 16/16 `components/diagnostics`
  tests (including Bluetooth, Diagnostics metrics, and Power menu safety).
- **Pass:** `config/waybar/config.json` and `components/diagnostics/waybar.json`
  parsed cleanly; live `~/.config/niri/config.kdl`, rollback backup, and
  `prototypes/niri-reference/config.kdl` passed `niri validate -c`.
- **Pass:** GTK 3, `GtkLayerShell-0.1`, and `Rsvg` dependencies imported
  cleanly, and all 20 Tzolk’in original SVG SHA-256 checksums matched
  `manifest.json`.
- **Open item:** Imix predecessor font provenance remains unresolved (see
  `components/tzolkin/glyphs/README.md`).

Record **pass**, **fail**, or **not tested** for each check. Fix observed
failures before accepting the candidate. Record what can ship separately from
any decision to change live startup settings.

## In parallel: finish the workstation rehearsal

In Chaac Assist, use Xibalba for a normal work session and judge diffs, failed
checks, selection, and keyboard focus. Record **keep**, **revise**, or **drop**.
Separately, restore one already-backed-up, non-sensitive file to a scratch
location and verify its contents. If no backup exists, record that gap rather
than substituting a Git checkout.

## After acceptance

1. **Diagnostics dropdown (and Bluetooth tab) — implemented & integrated:**
   Checked in under [`components/diagnostics/`](components/diagnostics/README.md)
   and wired into [`config/waybar/config.json`](config/waybar/config.json).
   - **Diagnostics** opens beneath the tab with folder-tab shading, 20-minute
     in-memory CPU/GPU/RAM graphs on a shared time axis, partial-history
     fill-in, and gaps for missing readings (replacing the earlier 1-hour
     concept in `docs/ideas.md`).
   - **Bluetooth** lists paired BlueZ devices (read-only) with connection and
     optional battery percentage; opening either tab closes the other.
   - 16/16 unit tests in `components/diagnostics` pass; nested preview
     available via `sh components/diagnostics/preview.sh [--live-layout]`.
2. **Power menu — implemented & integrated:**
   Checked in under [`components/diagnostics/power_panel.py`](components/diagnostics/power_panel.py)
   and [`power_actions.py`](components/diagnostics/power_actions.py), and wired
   into the far left of [`config/waybar/config.json`](config/waybar/config.json).
   - Solid copper button with accessible **Power menu** label; shows **Lock**,
     **Log out**, **Restart**, and **Shut down** without performing an action
     just by opening the menu.
   - Log out, Restart, and Shut down require individual confirmation with
     **Cancel** focused and **Escape** dismissal; nested preview stays inert
     even in `--live-layout` mode; idle inhibitor remains separate.
3. **Three Realms — live and verified in the current session:**
   - **Baseline Earth check (pass, live):** On `HDMI-A-1`, entering workspace 2
     applied `earth-panorama.png`; returning to workspace 1 restored
     `heaven.jpg`. The Parra process and saved state stayed unchanged.
   - **Artwork & provenance policy:** Local artwork under
     `~/Downloads/ChaacUX-Three-Realms/` (and `~/.config/niri/assets/`) stays
     outside Git; `README.txt` declares no redistribution license, so assets
     remain local-only and configurable via `three_realms.toml` / CLI / env.
   - **Parra & reduced motion (decided 29 Nov 2026):** [`three_realms.py`](config/wallpaper/three_realms.py)
     maps workspaces 1–3 (`celestial`, `terrestrial`, `xibalba`) via temporary
     `parra set --no-save --output` overrides and restores on workspace 4+ and
     exit. After side-by-side nested preview comparison (`fit` + live motion,
     `fit` + reduced motion, and `native` + live motion), **`fit` framing with
     [`parra-reduced-motion.toml`](config/wallpaper/parra-reduced-motion.toml)**
     (`vertical = "none"`, `horizontal = "none"`, `crop-ratio = 1.0`) was chosen
     as the preferred Three Realms presentation.
   - **Nested previews:** `python3 -B config/wallpaper/preview_realms.py`
     defaults to `fit` + reduced motion (`--live-motion` and `--framing native`
     remain available for comparison); `python3 -B components/realm-preview/adjacent.py`
     compares the 3 baked Earth frames.
   - **Nested verification (30 Nov 2026):** The default preview rendered three
     distinct realm wallpapers and the workspace 4 fallback. Returning to
     workspace 4 restored the same private saved image both times. Closing
     the preview cleaned up private Parra and left the live session unchanged.
     All 13 wallpaper tests passed, including cleanup after a readiness timeout.
   - **Live verification (30 Nov 2026):** With approval and backups, replaced
     the Earth startup entry and applied the reduced-motion profile. On
     `HDMI-A-1`, workspaces 1–3 loaded Celestial, Terrestrial, and Xibalba,
     workspace 4 restored the recorded `heaven.jpg`, and returning to
     workspace 1 reapplied Celestial. Saved Parra state, Waybar, and the Overview
     backdrop stayed unchanged. This run did not test fresh-login startup or
     rollback.
   - **Layered landscape (1 Dec 2026):** Validated the Niri backup and the
     startup configuration for `HDMI-A-1`. The animated surface appeared
     on workspaces 1–3 and hid on workspace 4, where Parra restored
     `heaven.jpg`. The original focus, Parra saved state, Waybar, and
     Overview surface were preserved.
   - **Fresh login (pass, user-confirmed, 1 Dec 2026):** The read-only
     preflight confirmed the current Niri login loaded the active config and
     had one composite watcher, one layered renderer, one Parra daemon, one
     Overview `swaybg`, and one top ChaacUX Waybar with its three panel servers.
     The user confirmed the fresh-login checklist passed. Three Realms
     rollback was not exercised.
   - **Focus-following Overview (1 Dec 2026):** Nested Niri showed Celestial,
     Terrestrial, Xibalba, and `heaven.jpg` as focus moved through workspaces
     1–4 while Overview stayed open. Manual pan still moved only the
     workspace landscape. Activated the new backdrop on `HDMI-A-1` without
     signing out; Waybar, the composite watcher, and Parra stayed running,
     and saved Parra state was unchanged. The pre-Overview config was backed
     up and validated; rollback was not exercised.
   - **Optional future pack — Wacah Chan:** Treat Wacah Chan as an optional
     realm theme pack, not a workstation installer. Preview named palettes and
     Waybar styles from explicit paths before considering workspace-driven
     switching. Keep Ghostty and the current Waybar configuration as the
     baseline; launcher (`fuzzel`) and notification (`mako`) themes apply only
     to tools the user already runs.
   - **Layout separation:** Keep Niri layout changes
     ([`config/niri/column-gutters.kdl`](prototypes/niri-reference/config/niri/column-gutters.kdl))
     separate from wallpaper switching. Validate candidate configs outside the
     live config tree and require explicit approval, a backup, and a rollback
     path before activation.
