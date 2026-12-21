# NVIDIA driver/library mismatch

20 November 2026 · Fedora 45 Workstation · GeForce RTX 2070 Rev. A

## Post-reboot verification

Verified on 20 November 2026 at 05:11 local time.

| Check | Result |
| --- | --- |
| Running kernel | `7.3.4-300.fc45.x86_64`, booted at 01:51:06 local time. |
| Loaded NVIDIA module | Open kernel module **620.70.06**, confirmed by `/sys/module/nvidia/version` and `/proc/driver/nvidia/version`. The RTX 2070 at PCI address `09:00.0` is bound to `nvidia`. |
| NVIDIA modules on disk | `modinfo` resolves `nvidia`, `nvidia_drm`, `nvidia_modeset`, and `nvidia_uvm` under `/lib/modules/7.3.4-300.fc45.x86_64/extra/nvidia/`. All report **620.70.06** and version magic for the running kernel. |
| NVML userspace | The linker cache resolves `libnvidia-ml.so.1` through `/lib64` to `/usr/lib64/libnvidia-ml.so.620.70.06`, owned by `xorg-x11-drv-nvidia-cuda-libs-620.70.06-1.fc45.x86_64`. |
| `nvidia-smi` | The host query exited **0** and reported `NVIDIA GeForce RTX 2070, 620.70.06`. The sandboxed query failed to communicate with the driver (exit 9), so the host result was used to verify functionality. |
| Niri session | `niri.service` was active. IPC reported compositor **26.04**, the AOC display on `HDMI-A-1` at 1920×1080 and 60 Hz, and two workspaces with workspace 1 active. |

**Driver consistency.** The loaded module, on-disk modules, and NVML agree at **620.70.06**. The original mismatch did not recur, so further boot-path and initramfs inspection was unnecessary.

**Compositor GPU acceleration.** Niri's boot journal identifies `/dev/dri/renderD128` as its primary render node and records renderer initialization and EGL binding. Sysfs maps that render node to the RTX 2070 at `09:00.0` and its `nvidia` driver. The host's live `nvidia-smi` independently lists the same Niri process (PID 6554) as a graphics client using 52 MiB on the RTX 2070. Together these observations verify GPU acceleration for the current compositor session.

The kernel journal also recorded a module signature verification warning, an I²C timeout on PCI function `09:00.3`, and an HDMI pixel-clock warning. The NVIDIA query and Niri IPC checks succeeded at the time of verification.

## Pre-reboot findings

| Check | Result |
| --- | --- |
| Running kernel | `7.2.15-300.fc45.x86_64`, booted 17 November at 12:12 local time. |
| Loaded driver | NVIDIA open kernel module **615.78.08**, confirmed by `/sys/module/nvidia/version` and `/proc/driver/nvidia/version`. The RTX 2070 is bound to `nvidia`. |
| NVML | The linker cache points to `/lib64/libnvidia-ml.so.1`, which resolves to `/usr/lib64/libnvidia-ml.so.620.70.06`. RPM attributes the file to `xorg-x11-drv-nvidia-cuda-libs-620.70.06-1.fc45.x86_64`. |
| Runtime failure | The system audit's live `nvidia-smi` query failed with a driver/library version mismatch. The current boot's kernel journal independently records that `nvidia-smi` used **620.70.06** while the loaded kernel module was **615.78.08**. Niri acceleration remains unverified. |
| Current kernel on disk | `/lib/modules/7.2.15-300.fc45.x86_64/extra/nvidia/nvidia.ko.xz` is **620.70.06**. The DRM, modeset, and UVM modules also report **620.70.06** and match the kernel's version magic. |
| Other installed kernels | `7.3.4-300.fc45.x86_64` has a kernel image, an initramfs, and matching **620.70.06** NVIDIA modules on disk. `7.2.11-300.fc45.x86_64` is installed, and `modinfo` found no NVIDIA module for it. |
| Akmods | `akmods` is **0.6.2-14.fc45.noarch**. Logs and cached RPMs confirm successful **620.70.06** builds on 17 November for both `7.2.15` and `7.3.4`. Both RPMs are installed. The running kernel's replacement kmod was installed at 17:19, after the current boot. |

### Installed NVIDIA RPMs

| Version | Packages |
| --- | --- |
| `620.70.06-1.fc45.x86_64` | `akmod-nvidia`, `kmod-nvidia-7.2.15-300.fc45.x86_64`, `kmod-nvidia-7.3.4-300.fc45.x86_64`, `nvidia-modprobe`, `nvidia-persistenced`, `xorg-x11-drv-nvidia`, `xorg-x11-drv-nvidia-cuda`, `xorg-x11-drv-nvidia-cuda-libs`, `xorg-x11-drv-nvidia-kmodsrc`, `xorg-x11-drv-nvidia-libs`, `xorg-x11-drv-nvidia-power` |
| `620.70.06-2.fc45.x86_64` | `nvidia-settings` |
| `20261019-1.fc45.noarch` | `nvidia-gpu-firmware` |

RPM verification of both kmods and the NVML package reported only user and group differences in the audit environment. A repeat with those metadata checks excluded produced no discrepancies. Secure Boot reports disabled.

## Pre-reboot assessment

The current boot predates installation of the matching kmod. The most likely cause is that the running kernel retained **615.78.08** while userspace and the modules on disk were updated to **620.70.06**. The successful akmods builds and matching package payloads support trying a reboot first.

Both initramfs files were unreadable to the audit user. The `7.2.15` image is dated 4 November. The `7.3.4` image was written on 17 November at 17:16, before its 620.70.06 build finished. These timestamps leave open whether either image contains NVIDIA modules and which versions it would load. NVIDIA documents a stale initramfs as a possible cause if the mismatch recurs after reboot. [NVIDIA driver release notes](https://docs.nvidia.com/datacenter/tesla/tesla-release-notes-535-154-05/index.html)

## Pre-reboot verification plan (historical)

1. At an approved maintenance window, confirm the boot menu has the `7.3.4-300.fc45.x86_64` entry, then reboot into it. Keep the previously booted `7.2.15` entry available as a fallback. Both kernels already have matching 620.70.06 modules on disk.
2. After boot, verify `uname -r` and `cat /sys/module/nvidia/version`, then run `nvidia-smi --query-gpu=name,driver_version --format=csv`. Expect the RTX 2070 and **620.70.06**. Verify the compositor renderer separately if acceleration needs confirmation.
3. If the old module loads again, inspect the booted kernel's initramfs and kernel journal. If the image contains a stale NVIDIA module, propose regenerating only that initramfs and rebooting. If the kernel rejects or cannot find the module, use that error to guide the next check. The current evidence gives no reason to rebuild the already-built kmods or repair packages.

The investigation changed only this report. No system rollback is required.
