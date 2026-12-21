# KawiilWM roadmap

## Current priorities

Hyprland is the KawiilWM session. [Niri experiments](prototypes/niri-reference/README.md) are archived.

The [creative workspace candidate](config/hyprland/creative.md) introduces the
twelve-workspace ChaacUX layout on Fedora. Its trial covers orientation,
keyboard navigation, capture, return, and static workspace artwork.

1. Verify the KawiilWM cutover at a fresh Hyprland login. Check the appearance
   portal, app colors, Waybar panels, app routing, scratchpad, lock, and
   physical monitor layout.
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

## Status sheet (19 December 2026)

A per-area record of what is done and what remains after the Hyprland cutover
(`60d8969`) and the 19 December code review. Update the **Remains** column
when an item closes; move the evidence into the area's README, not here.

| Area | Done | Remains |
| --- | --- | --- |
| **Session (Hyprland + UWSM)** | Cutover applied 16 Dec 2026 with six user-config backups; nested candidate session verified; both profiles pass `hyprctl` config check in `./scripts/check.sh`. | Priority 1: a fresh physical login checklist (portal, app colors, Waybar, app routing, scratchpad, lock, logout, `HDMI-A-1` mirroring). Not yet run. → P1 |
| **Overview** (`components/overview`, `Super+O`) | Daemon + toggle bind, Background Transformer (reveal, crossfade, parallax pan), 12 tests. 19 Dec cleanup: dropped write-only model fields, merged the duplicate dynamic-card builder, removed the unused `immediate` parameter. | Candidate opened and filtered successfully. Activation from a filtered card needs follow-up. Optional: batch the five `hyprctl -j` calls; replace per-file `sys.path` edits with a shared import helper. → P4, P7 |
| **Cheat sheet** (`components/cheatsheet`) | Ghostty-hosted sheet with its own window rule and bind. | The key list includes the Project Tree shortcut. Verify the updated sheet in a candidate session. |
| **Project-tree picker** (`Super+G`) | Special workspace, window rule, and 8 passing tests. The nested candidate opened both the root and a nested shell. | Check the medallion overlap at compact logical sizes. → P6 |
| **Waybar: Diagnostics, Bluetooth, Power, Noise** | Noise dropdown and wallpaper palette sharing checked in; 23 diagnostics tests. | Candidate-session record for Noise (only unit tests recorded). → P5 |
| **Council (Popol Nah)** | Council of the Dead theme, Aj Pop judge, Gregorian + Maya folio dates, Long Count. 19 Dec: judge footer parser and worker reviewed, no defects; `load_tzolkin()` cached. | **W1 first:** `readonly` is enforced only by prompt text; `call_cli` runs in the real workspace unsandboxed. Decide whether the provider-backed judge stays exposed (priority 5 says evaluate separately). Then W2–W13 and G1–G8 in the [master sheet](docs/plans/council-master-sheet.md). → P2, P3 |
| **Tzolk'in** | Long Count and Haab' added; 12 tests. | Imix glyph provenance (`components/tzolkin/glyphs/README.md`). |
| **SDDM greeter** | Avatars av7–av11; offscreen preview passes at four sizes with the local video. Lunar horizon, rising smoke, and avatar medallion passed the offscreen preview. | Priority 3: candidate review with the concept art; label generated art and invented glyphs. → P6 |
| **Void / NixOS recipes** | Preview recipes under `vm/` and `docs/void-linux.md`. | Independent session and power verification (priority 4). |
| **Compositor, compartment advisor, DEV provider workspaces** | Written up in [`docs/ideas.md`](docs/ideas.md). | Proposals only; not scheduled. Verify DEV provider routing in a candidate session before anything else here. |

### Master prompt sheet

Short prompts for the open items above, in the order they should run. Paste
one at a time from `~/Projects/KawiilWM`. Every step ends with
`./scripts/check.sh`, a recorded observation in the owning README, and one
focused Conventional Commit. Council prompts live in
[`docs/plans/council-master-sheet.md`](docs/plans/council-master-sheet.md)
Part E and are not repeated here.

> **Shared preamble.** You are working in `~/Projects/KawiilWM`. Follow
> AGENTS.md. Do not edit live dotfiles, display managers, or services without
> a backup and explicit approval. Do not touch `prototypes/`. Finish by
> running `./scripts/check.sh` and reporting exactly what ran and what you
> observed, including anything you could not test.

**P1 · Fresh login verification (manual, no code).** Log out and sign in to
the KawiilWM UWSM session. Record pass/fail/not tested for: appearance portal
and app colors, one Waybar with its panel servers, app routing to
compartments, scratchpad, lock, logout, and `HDMI-A-1` mirroring. Put the
results under `config/hyprland/README.md` with the date. Do not fix anything
in the same step; list failures for follow-up.
*Accept when:* every line has a recorded result and the session survives one
lock/unlock and one logout/login.

**P2 · Council read-only sandbox (W1).** Run Part E, Step 1 of the council
master sheet. *Accept when:* a `readonly` CLI seat cannot create a file in the
workspace in a test, and preflight fails clearly when `bwrap` is missing.

**P3 · Judge exposure decision (docs only).** Reconcile ROADMAP priority 5
with `docs/plans/council.md`, which marks the provider-backed Aj Pop judge as
implemented and started by `council.py`. Either record the judge as accepted
for the desktop (with the W1 sandbox as its precondition) or gate it behind a
config flag that defaults off. Update both documents and this sheet.
*Accept when:* the two documents agree and the default behaviour is stated.

**P4 · Overview candidate check.** Start an isolated nested Hyprland session
from a scratch directory, press `Super+O`, move across categories and
sub-workspaces, filter, activate, and close. Take a screenshot with `grim`.
Record the observations and screenshot path in `components/overview/README.md`.
*Accept when:* the record covers open, navigate, filter, activate, close, and
reduced motion, and the live session was untouched.

**P5 · Noise candidate check.** Same nested procedure for the Waybar Noise
dropdown: open, change a value, close with Escape, confirm Waybar stays
usable. Record in `components/diagnostics/README.md`.
*Accept when:* observations and a screenshot are recorded.

**P6 · Follow up on candidate checks.** Verify Project Tree at compact logical
sizes and review the staged SDDM theme in greeter test mode. Keep the
observations in each component README.

**P7 · Shared import helper (optional cleanup).** Add one small helper under
`components/` that resolves the checkout root and loads sibling modules, and
use it in `components/overview/transformer.py` and
`components/ribbon/council_engine.py` (`load_tzolkin`) instead of `sys.path`
edits and ad-hoc `importlib` loaders. Also batch Overview's five `hyprctl -j`
calls into one `hyprctl --batch` call if refresh latency is noticeable.
*Accept when:* no component edits `sys.path` at import and all suites pass.

## Archived ChaacUX acceptance history

KawiilWM now owns the active Hyprland components and themes. The following
Niri checks describe the earlier ChaacUX desktop. The sibling Chaac Assist workspace tracks workstation diagnosis,
the observed setup, and recovery. Each development project owns its own
toolchain and checks. A checked-in configuration is not proof that it is active.

### Where we were (Niri, 29 November 2026)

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
