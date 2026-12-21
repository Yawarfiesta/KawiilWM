# ChaacUX NixOS preview VM

The preview uses NixOS 26.05 x86_64, QEMU with a dedicated 40 GiB sparse
disk, and a read-only share containing the preview source files. The
launcher uses KVM when accessible and software emulation otherwise.
Allow extra time for GDM and GNOME to draw their first screen under software
emulation.

## First boot

Use the [official NixOS 26.05 minimal ISO](https://channels.nixos.org/nixos-26.05/latest-nixos-minimal-x86_64-linux.iso)
and check its published SHA-256.
From the repository root, run `vm/nixos/run.sh /path/to/minimal.iso`.
Inside the installer guest, open a root shell and run:

```sh
mkdir -p /run/chaacux-share
mount -t 9p -o trans=virtio,version=9p2000.L,ro chaacux /run/chaacux-share
bash /run/chaacux-share/vm/nixos/install.sh
poweroff
```

The installer partitions the guest's empty `/dev/vda` and installs the
desktop. Start the installed guest with `vm/nixos/run.sh`. In GDM select
**Niri** from the session menu and log in as `preview` with password
`chaacux`. This disposable account is for the local guest. Log out and select
**GNOME** to check the fallback session.

In Niri, check Waybar, open Ghostty with Super+T, and switch workspaces.
Waybar shows the Tzolk’in day name in text. The installed Waybar version
renders the inline glyph marker as text. The power menu uses preview mode.
The launcher enables QEMU's VirGL 3D
acceleration for Niri. If the host cannot start the OpenGL display, run
`CHAACUX_VM_GRAPHICS=standard vm/nixos/run.sh` and select GNOME in GDM.
Ghostty uses Mesa's software OpenGL because the tested VirGL adapter exposes
OpenGL 4.2 and Ghostty requires 4.3.
Test NVIDIA acceleration and physical monitor behavior on hardware later.

The default disk lives in `vm/nixos/.local`, which Git ignores. Set
`CHAACUX_VM_STATE=/path/to/another/directory` to start with a fresh disk
and keep the previous one available. Use the same state path for subsequent boots.
If installation stops after formatting, rerun the installer from the live
ISO with `--resume` to reuse the existing preview partition.
