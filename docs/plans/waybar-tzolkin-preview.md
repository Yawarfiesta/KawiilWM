# Waybar and Tzolk’in preview acceptance plan

**Proposed:** 21 November 2026 · **Status:** Awaiting review

Verify that the candidate bottom bar and its calendar work together and can be
removed without disrupting the desktop. This milestone does not make the bar
the default or authorize changes to live configuration.

## Why this milestone

- At planning time, two Waybar processes were visible. One explicitly loaded
  the checkout’s configuration and CSS; the other had no explicit config or
  style flags. This identifies the candidate but does not establish what either
  bar looks like. Before reviewing, confirm the candidate is still present;
  do not launch a duplicate. If absent, use the [preview instructions](../../config/waybar/README.md).
- Both the repository candidate and the on-disk user Niri configuration passed
  `niri validate -c`. The files differ; neither needs replacing for this review.
  The [post-reboot GPU checks](../nvidia-diagnosis.md) also supersede the
  earlier driver mismatch in the [system audit](../system-audit.md).
- Waybar changes were uncommitted and `components/tzolkin/` was untracked.
  All seven calendar and adapter tests had passed, but none verifies panel
  layout, legibility, or popup focus on the reference display.

## Acceptance checklist

- [ ] **Inspect the bottom bar.** Switch workspaces and focus a window with a
  long title. At normal viewing distance, the focused workspace should be
  clear, the title should not crowd the status group, and the date and copper
  glyph should be legible.
- [ ] **Exercise the calendar.** Hover for the tooltip. Click to open the detail
  window and compare its date and sign with the bar. Click again: the existing
  window should gain focus, not open a duplicate. Press `Escape`: the popup
  should close and both bars should remain usable.
- [ ] **Check what would ship.** From the checkout root, run
  `python3 -B -m unittest discover -s components/tzolkin -v`. Expect all seven
  existing tests to pass. Review the Waybar config and styles, Python files,
  glyph manifest, images, and credits together, including untracked files.
  Confirm every runtime dependency is accounted for and the
  [Imix provenance question](../../components/tzolkin/glyphs/README.md)
  remains documented. Do not stage unrelated changes.
- [ ] **Verify rollback with approval.** Identify the terminal that launched
  the candidate. With the user’s approval, press `Ctrl+C` there to stop only
  that preview. If the terminal cannot be identified, defer this check rather
  than stopping both bars. The original bar and Niri session should remain
  usable without editing dotfiles, restarting services, or logging out.

## Review decision

Record pass, fail, or not tested for each item. If a check fails, scope the
next task to the observed failure. If all pass, decide whether to version the
reviewed candidate. Changing what starts at login is a separate decision
requiring explicit approval, a backup, and a tested rollback path. Preserve
the GNOME fallback.
