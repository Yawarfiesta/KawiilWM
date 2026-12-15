# KawiilWM Contributor Guide

KawiilWM is a modular Maya-inspired Wayland desktop. Hyprland is the current
session. Historical Niri work lives in `prototypes/niri-reference/`. See [ROADMAP.md](ROADMAP.md)
before starting another compositor backend, shell service, or greeter.

- Edit the owning component under `config/`, `components/`, or `themes/`.
  Keep earlier experiments under `prototypes/`. Read the migration audit for
  cross-checkout paths before moving or removing files.
- Keep generated VM disks, staged greeters, unlicensed Three Realms artwork,
  credentials, and user preferences out of Git. Label invented glyphs and
  generated concept art accurately.
- Run `./scripts/check.sh`. For visible changes, check a candidate session and
  record what was observed. Test the greeter offscreen with
  `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python3 -B config/sddm/test_preview.py`.
- Back up and get explicit approval before replacing live dotfiles or changing
  display managers, login sessions, services, boot, or drivers. Keep a
  rollback path and preserve the working fallback sessions.
- Use focused Conventional Commits, for example
  `fix(ribbon): keep keyboard focus in the dock`. Include a test plan and
  screenshots for visible changes.
