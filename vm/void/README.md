# ChaacUX Void Linux preview VM

A disposable Void (glibc, runit, elogind) guest for checking ChaacUX without
systemd before Void goes on hardware. It mirrors the [NixOS preview](../nixos/README.md):
QEMU, a 40 GiB sparse disk in `vm/void/.local` (Git ignores it), and a
read-only share of the preview sources. KVM is used when `/dev/kvm` is
accessible; otherwise QEMU emulates the CPU and everything is much slower.

What the guest exercises, and the Fedora piece it replaces:

| Concern | Fedora | This guest |
| --- | --- | --- |
| Init / services | systemd | runit: `dbus polkitd bluetoothd greetd dhcpcd` linked into `/etc/runit/runsvdir/default`; elogind is D-Bus-activated |
| Login | GDM → `niri-session` | greetd + tuigreet → `dbus-run-session niri --session` (`niri-session` refuses to run without systemd or dinit) |
| Audio | PipeWire user units | `spawn-at-startup "pipewire"` (`session.kdl`); PipeWire starts WirePlumber and pipewire-pulse |
| Power menu | `systemctl reboot/poweroff` | `loginctl reboot/poweroff` via elogind. **Live** here, so it can be tested |
| ChaacUX files | `~/Projects/chaacux` | `/usr/local/share/chaacux`, configs in `/etc/niri` and `/etc/xdg/waybar` |

GNOME is not installed; this guest is about the Niri path. NVIDIA, Parra and
Three Realms need real hardware and are out of scope.

## First boot

Download `void-live-x86_64-<date>-base.iso` (glibc, not `-musl`) from
<https://repo-default.voidlinux.org/live/current/> and check it against
`sha256sum.txt` there. From the repository root:

```sh
vm/void/run.sh /path/to/void-live-x86_64-<date>-base.iso
```

Log in as `root` (password `voidlinux`), then:

```sh
mkdir -p /run/chaacux-share
mount -t 9p -o trans=virtio,version=9p2000.L,ro chaacux /run/chaacux-share
bash /run/chaacux-share/vm/void/install.sh
poweroff
```

The installer partitions the empty `/dev/vda`, installs current packages from
the network, and ends by validating the Niri and Waybar configs and checking
that `pam_elogind` is wired into PAM. If it stops after formatting, rerun it
with `--resume`. Set `CHAACUX_VOID_REPO` to use a different mirror.

## Checks in the installed guest

Start it with `vm/void/run.sh`. In tuigreet log in as `preview` / `chaacux`.

1. Niri starts and Waybar appears once.
2. `echo $XDG_RUNTIME_DIR` and `loginctl session-status` show an elogind session.
3. `wpctl status` lists PipeWire nodes; volume opens pavucontrol.
4. Super+T opens Ghostty 1.1 with the Xibalba theme; `ghostty +validate-config`
   reports no unknown keys.
5. Tzolk'in, Diagnostics and Bluetooth panels open and Escape dismisses them
   (the GPU graph shows gaps: no `nvidia-smi` in a VM).
6. Power menu → Restart → confirm reboots the guest; Shut down powers it off.
   Then, after a fresh login, run `elogind-inhibit --what=shutdown sleep 300 &`
   in Ghostty and confirm Restart is refused while it runs.

If OpenGL display start fails, use `CHAACUX_VM_GRAPHICS=standard vm/void/run.sh`.
`CHAACUX_VM_STATE=/path` keeps a separate disk; `CHAACUX_VM_RAM` sets memory in MiB.
