# ChaacUX system audit

20 November 2026 · Fedora reference host

## 1. Verified findings

| Area | Finding |
| --- | --- |
| Fedora and session | Fedora Linux 45 Workstation, running kernel `7.2.15-300.fc45.x86_64`. Login metadata confirms an active Wayland session started through GDM. Niri IPC confirms the running compositor and CLI are both 26.04. |
| Desktop tools | Niri 26.04, Ghostty 1.4.0, and Waybar 0.16.0 are installed and running. Xwayland Satellite 0.8.3 is installed and running. Zsh is absent from both RPM and the audit shell's PATH. |
| GPU and driver | PCI identifies a GeForce RTX 2070 Rev. A (`10de:1f07`) bound to `nvidia`. NVIDIA DRM modesetting is enabled. The loaded NVIDIA open kernel module is 615.78.08. The on-disk module for the running kernel and the installed userspace driver are 620.70.06. A live-session `nvidia-smi` query failed with a driver/library version mismatch and reported NVML library version 620.70. |
| Niri configuration | The on-disk user `config.kdl` contains a Waybar startup directive. `niri validate -c` against that file failed with a KDL parser error near line 76. |
| Session services and fallback | The packaged Niri Wayland session launches `niri-session`. The user manager reports `niri.service` and `graphical-session.target` active. GDM 51.1.1 and GNOME Shell 51.1 are installed, with GNOME and GNOME Classic Wayland session entries present. |
| Desktop portals | XDG Desktop Portal 1.22.1 and the GNOME 51.0 and GTK 1.15.3 backends are installed. All three services are active, and the portal frontend and both backend names are owned on the session bus. Fedora's Niri portal preferences list GNOME first and GTK second, with explicit overrides for access, notifications, and secrets. |
| PipeWire | PipeWire and its PulseAudio compatibility service (both 1.6.11) and WirePlumber 0.5.19 are active. A PulseAudio client query reached PipeWire 1.6.11. |

### Configuration to preserve

- Preserve the user Niri directory under `~/.config/niri/`, including `config.kdl`, artwork assets, local notes and saved files, and the standalone `pandora.service` file. Its presence in that directory does not establish that it is installed or active.
- Preserve `~/.config/ghostty/config.ghostty`, `~/.bashrc`, `~/.bash_profile`, `~/.profile`, and the GNOME settings database at `~/.config/dconf/user`.
- Preserve the system Waybar files `/etc/xdg/waybar/config.jsonc` and `/etc/xdg/waybar/style.css`. No user Waybar directory was found under the inspected XDG config root.
- Preserve the system autostart and WirePlumber configuration directories under `/etc/xdg/autostart/` and `/etc/wireplumber/`. No user overrides were found in the inspected XDG config locations for portals, PipeWire, WirePlumber, autostart, environment settings, or systemd user units.

## 2. Unknowns

- The effective configuration of the running compositor and the exact configuration paths used by the running Waybar and Ghostty processes were not confirmed.
- The current compositor renderer, GPU acceleration, and GPU telemetry remain unverified.
- Portal file selection, screen sharing, audio playback and capture, and a fresh GNOME fallback login were outside the live checks. Service health and session registration were verified.

## 3. Actual blockers for running ChaacUX

- The current Wayland session is operational. The KDL parse failure blocks using the existing on-disk Niri file as a validated ChaacUX baseline. A fresh Niri login with that file was not tested.
- The NVIDIA mismatch blocks NVML telemetry and verification of NVIDIA acceleration. It has not prevented the observed Niri session from running.
- Zsh is optional for this baseline. Its absence does not block ChaacUX.

## 4. Recommended first implementation step

Create a repo-local copy of the Niri configuration, retaining personal values locally, and fix the KDL parse error in that copy. Use Niri 26.04's `niri validate -c` as the acceptance check before proposing activation. Keep the live file in place and obtain approval with a backup and rollback plan before replacing it.
