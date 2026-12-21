# ChaacUX on Void — findings log

Newest entries at the bottom. Each entry records only what was actually observed or
user-confirmed, with how. The porting map's status column is updated from here.

## 2026-12-02 — Skill created (Fedora host, before the Void install)
- Host: Fedora 46 (prerelease; repo docs still say 45) reference workstation; Void not installed yet. **Nothing below is verified on Void.**
- Verified (by reading the repo at commit `84c486a`): the only code path that hard-requires
  systemd is the Power menu (`power_actions.py`, `/usr/bin/systemctl ... reboot|poweroff`).
  Waybar/Niri configs call `/usr/bin/python3` and `${CHAACUX_ROOT:-$HOME/Projects/chaacux}`;
  previews use `dbus-run-session`; GPU telemetry shells out to `nvidia-smi`; Bluetooth uses
  BlueZ over D-Bus; Parra is resolved from `PATH` or `~/.local/bin/parra`.
- Verified: `vm/nixos/` is uncommitted and its install log ends during `nixos-install`;
  no evidence that NixOS preview ever booted to Niri.
- Still unverified: every Void replacement in `porting-map.md`.
- Verified (preflight run on the Fedora host): every check passes there — niri, waybar,
  ghostty, xwayland-satellite, parra (`~/.local/bin`), all five GI typelibs, NVIDIA 620.73.04
  with modeset=Y and a working `nvidia-smi` query, both Niri configs valid. Saved as
  `fedora-baseline.txt`; diff a Void preflight against it to see exactly what is missing.

## 2026-12-03 — Pre-adoption: init-aware Power menu, package names
- Host: Fedora 46 (prerelease) reference workstation; Void still not installed. **Nothing verified on Void.**
- Changed: `components/diagnostics/power_actions.py` selects its Restart/Shut down table by init:
  systemd → `systemctl --check-inhibitors=yes`, elogind → `loginctl reboot|poweroff`, neither → entries omitted.
  `test_power_actions.py` covers all three tables, detection order, and preview mode for each.
  Rollback: `git revert` the commit.
- Verified (Fedora): `detect_init()` returns `systemd`; `COMMANDS` unchanged from before; diagnostics,
  tzolkin and wallpaper suites pass (`python3 -B -m unittest discover`).
- Verified (void-packages master templates, fetched 2026-12-03): niri 26.04, Waybar 0.16.0, swaybg 1.2.2,
  swaylock 1.8.6, fuzzel 1.15.0, mako 1.11.0, playerctl 2.4.1, brightnessctl 0.5.1, pavucontrol 6.2,
  python3 3.14.10, python3-gobject 3.56.2, gtk+3 3.24.52, gtk-layer-shell 0.10.1, librsvg 2.59.2,
  gdk-pixbuf 2.42.12, pango 1.56.3, dbus 1.16.4, elogind 252.39, seatd 0.9.3, mesa-dri (mesa subpkg),
  xdg-desktop-portal 1.22.1, -gtk 1.15.3, -gnome 48.0, pipewire 1.6.12, wireplumber 0.5.19, bluez 5.88,
  void-repo-nonfree 9, nvidia 595.112.07, ghostty 1.1.3, xwayland-satellite 0.8.3, greetd 0.10.3,
  tuigreet 0.11.2, sddm 0.21.0, gdm 48.0, gnome 48.0. Templates ≠ binary repo; recheck with xbps-query.
- Still unverified: everything at runtime on Void, incl. elogind's inhibitor handling for `loginctl reboot`,
  Ghostty 1.1.3 vs the Xibalba config, NVIDIA 595 with Niri.

## 2026-12-03 — Void preview VM scaffolded
- Host: Fedora 46 reference workstation, no `/dev/kvm` (VM will run under TCG). Void still not installed.
- Verified (read upstream source): niri v26.04 `resources/niri-session` supports only systemd and dinit; on runit
  it prints "No systemd or dinit detected, please use niri --session instead." → the packaged Niri session
  entry will not start; launch `dbus-run-session niri --session` instead.
- Verified (void-packages templates): greetd ships runit service `greetd`, PAM via `system-local-login`,
  greeter user `_greeter`; polkit ships `polkitd`; elogind ships `elogind`; PipeWire's README.voidlinux
  says to avoid its system service and launch it per session.
- Verified (on Fedora): `vm/void/*.sh` pass `bash -n`; the guest Niri config (candidate + session.kdl +
  software-GL terminal.kdl) passes `niri validate`; the rewritten Waybar config is valid JSON with no
  `CHAACUX_ROOT` left; `run.sh` dry-run with a stub QEMU builds the expected share and argv.
- Latest live ISO: `void-live-x86_64-20250202-base.iso`, SHA-256 0f7439f5…a92161 (from sha256sum.txt).
- Changed: `vm/void/{run.sh,install.sh,session.kdl,greetd.toml,README.md,.gitignore}`. Rollback: delete `vm/void/`.
- Still unverified (see next entry for pam_elogind and 9p, both now confirmed):
  every runtime check in `vm/void/README.md`.

## 2026-12-03 — Live ISO fetched and verified; installer VM launched
- Verified: `void-live-x86_64-20250202-base.iso` (1,078,804,480 bytes) matches sha256sum.txt (`0f7439f5…a92161`);
  sha256sum.txt's minisign signature (prehashed "ED", plus global sig) verifies against
  `void-release-keys/files/void-release-20250202.pub`, key id 4D56E70F102AF9F9. Host has no minisign/signify
  or python `cryptography`; verified with a pure-Python RFC 8032 checker (passes RFC vector 1, rejects tampering).
- Stored in `vm/void/.local/iso/` (git-ignored). VM launched under TCG (no /dev/kvm).
- Still unverified: everything inside the guest.

## 2026-12-03 — Guest install completed
- Verified (user screenshot of installer output): 9p share mounted from the 20250202 live ISO; full package set
  installed from repo-default (incl. xwayland-satellite 0.8.3_1); `niri validate` → "config is valid" for
  /etc/niri/config.kdl inside Void; Waybar config valid JSON; `pam_elogind` present in Void's /etc/pam.d
  (so greetd → system-local-login should give an elogind session).
- Still unverified: first boot, greetd/tuigreet login, and the runtime checks in vm/void/README.md.

## 2026-12-03 — First boot of the installed guest
- Verified (serial console log): GRUB → kernel → runit stage 1 → stage 2 under TCG with virtio-vga-gl.
- Found: with both `dbus` and `elogind` runit services enabled, elogind was D-Bus-activated first (PID 606)
  and runsv restarted the `elogind` service ~1/s, each copy exiting "elogind is already running".
  The handbook default is D-Bus activation only. Changed `vm/void/install.sh` to stop enabling `elogind`;
  the already-installed guest still has the link (harmless noise; a working elogind is running).
- Still unverified: greetd/tuigreet login and the runtime checks.

## 2026-12-03 — Login failed: chpasswd is a no-op through PAM on Void
- Verified (user screenshot): greetd + tuigreet start on vt7 and show the login prompt; `preview` gets
  "Authentication failed". Kernel console lines (the elogind loop) print over the greeter.
- Verified (guest disk read offline: `qemu-img convert -U` to sparse raw, then `7z x` of ext4 files):
  preview's shadow field is `!` (never set). PAM stack greetd → system-local-login → system-login →
  system-auth(pam_unix) is sane, and `-session optional pam_elogind.so` is in system-login.
  Cause: Void's `/etc/pam.d/chpasswd` uses `password required pam_permit.so`, and shadow 4.8.1 chpasswd
  without -c/-e changes passwords through PAM, so it returns 0 having written nothing.
- Changed: `vm/void/install.sh` uses `chpasswd -c SHA512`, fails if preview's hash isn't `$6$`, removes a stale
  `elogind` runit link, and only appends the GRUB console args once (safe for `--resume`).
- Applies to real Void installs too: set passwords with `passwd` interactively, or `chpasswd -c SHA512`.
- Still unverified: login, and the runtime checks.
