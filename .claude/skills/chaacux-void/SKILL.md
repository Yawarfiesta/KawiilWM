---
name: chaacux-void
description: Adapt and run the ChaacUX desktop (Niri, Waybar, Ghostty, Three Realms wallpapers, Tzolk'in and Diagnostics panels) on Void Linux — xbps packages, runit instead of systemd, elogind/seatd sessions, glibc vs musl, NVIDIA from the nonfree repo. Use this whenever ChaacUX work happens on a Void host, or the user mentions Void, xbps, runit, elogind, musl, or "no systemd" together with ChaacUX, Niri, Waybar, the power menu, PipeWire, Parra, or getting the desktop "working like on Fedora" — even if they only report a symptom (a dead Restart button, a missing bar, no GPU graph) without naming Void.
---

# ChaacUX on Void Linux

ChaacUX was built and verified on Fedora 45 with systemd. Void uses runit, has no
systemd user manager, may use musl, and packages things under different names. Most
of ChaacUX is portable Python, GTK 3, and Niri/Waybar config; the breakage concentrates
in a few known places. This skill finds them, fixes them with the project's own safety
rules, and records what was learned so the next session starts further ahead.

## Ground rules (from the repo's AGENTS.md — they still apply on Void)

The user chose Void; adapt ChaacUX to it rather than arguing for another distro.
Everything else in `AGENTS.md` holds, and it matters more on a fresh system where
"working" is fragile:

- Inspect before modifying; never assume Fedora paths or services exist.
- No `sudo`, `xbps-install`, service enabling (`ln -s /etc/sv/... /var/service/`),
  kernel, bootloader or driver changes unless the user explicitly approves that step.
  Prepare the exact commands, explain them, and let the user run them (they can use
  `! <command>` in Claude Code) or approve them.
- Back up any live dotfile before replacing it, validate first (`niri validate -c`,
  `python3 -m json.tool`), and give a rollback.
- Keep the Power menu fail-closed: preview mode stays inert, live actions stay a fixed
  table of absolute-path commands, never shell strings built from input.
- Implement only the milestone asked for; put side ideas in `docs/ideas.md`.

## Workflow

### 1. Preflight (read-only)

Run from the repo root:

```sh
sh .claude/skills/chaacux-void/scripts/void-preflight.sh
```

It reports distro, libc, init system, enabled runit services, session variables,
which ChaacUX binaries and GTK introspection modules exist, NVIDIA module state, Niri
config validity, and repo code that still hardcodes systemd. It changes nothing and
needs no root. Read its output before proposing anything — e.g. a musl host changes
the NVIDIA answer completely. `references/fedora-baseline.txt` is the same script's
output on the working Fedora setup; diffing against it shows exactly what Void lacks.

### 2. Check what is already known

Read `references/findings.md` (dated log of what earlier sessions verified on this
Void machine) before trusting `references/porting-map.md`. The map is the plan; the
findings are the evidence. Where they disagree, the findings win, and the map should
be corrected.

### 3. Adapt one component at a time

Use `references/porting-map.md` for the component at hand. It lists, per area, the
Fedora assumption, where it lives in the repo, the Void replacement, and whether that
replacement is verified. Highlights:

- **Power menu** (`components/diagnostics/power_actions.py`): `Restart`/`Shut down`
  call `/usr/bin/systemctl`, which doesn't exist on Void. Use elogind's `loginctl`
  (or detect the init system), keep commands as fixed tuples, and extend
  `test_power_actions.py` so both tables and preview mode are covered.
- **Session start**: Fedora's `niri-session` drives systemd user units. On Void, Niri
  runs as `niri --session` under `dbus-run-session`, launched by the display manager
  or from a TTY. Anything that relied on `graphical-session.target` must move to
  `spawn-at-startup` in the Niri config.
- **PipeWire**: no user units start it on Void; it has to be started with the session.
- **NVIDIA**: proprietary driver means glibc. On musl there is no `nvidia-smi`, and
  the Diagnostics GPU graph will show gaps — that is expected behavior, not a bug to fix.

When the map has no entry for what you hit, investigate, fix, and add an entry.

### 4. Verify on the real host

Re-run the preflight and the repo's own checks:

```sh
python3 -B -m unittest discover -s components/tzolkin -v
python3 -B -m unittest discover -s components/diagnostics -v
python3 -B -m unittest discover -s config/wallpaper -v
niri validate -c ~/.config/niri/config.kdl
```

Then the live checks that matter for the change (bar appears once, panels open,
Escape dismisses, power menu preview stays inert). Use nested Niri previews
(`dbus-run-session niri -c ...`) before touching the live session, as the repo already does.
Separate what you ran from what the user confirmed visually.

### 5. Record the iteration

Append to `references/findings.md` — this is what makes the skill improve:

```markdown
## YYYY-MM-DD — <short title>
- Host: Void <glibc|musl>, kernel <x>, init runit, session <elogind|seatd>, GPU <driver>
- Verified: <fact> (how: command/output or user-confirmed)
- Changed: <files>, rollback: <how>
- Still unverified: <items>
```

If a finding contradicts or confirms the porting map, update the map's status column
too (`unverified` → `verified YYYY-MM-DD` or a corrected replacement). Keep entries
factual; don't record guesses as verified.

## Completion report

Follow the repo's format: files changed, checks performed (with results), remaining
issues, rollback instructions, and one suggested next step — plus a line saying what
was added to `findings.md`.
