#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
state=${CHAACUX_VM_STATE:-$repo/vm/void/.local}
state=$(realpath -m -- "$state")
mkdir -p -- "$state"

iso=${1:-}
boot=()
if [[ -n $iso ]]; then
    [[ -s $iso ]] || { printf 'Installer ISO unavailable: %s\n' "$iso" >&2; exit 1; }
    boot=(-cdrom "$(realpath -- "$iso")" -boot once=d)
elif [[ ! -f $state/guest.qcow2 ]]; then
    printf 'Usage for first boot: %s /path/to/void-live-x86_64-base.iso\n' "$0" >&2
    exit 1
fi

if [[ ! -f $state/guest.qcow2 ]]; then
    qemu-img create -f qcow2 "$state/guest.qcow2" 40G
fi

scratch=$(mktemp -d "$state/share.XXXXXXXX")
trap 'find "$scratch" -depth -delete' EXIT
share=$scratch/source
mkdir "$share"

cd "$repo"
cp --parents -r prototypes/niri-reference/config.kdl prototypes/niri-reference/config/niri/terminal.kdl prototypes/niri-reference/waybar.json vm/void/{install.sh,session.kdl,greetd.toml} \
    config/ghostty/Xibalba \
    config/waybar/{style.css,palette.css,strip-shadow-left.svg,strip-shadow-right.svg} \
    components/{diagnostics,tzolkin} "$share"
find "$share" -name __pycache__ -prune -exec rm -r {} +

accel=tcg
cpu=max
if [[ -r /dev/kvm && -w /dev/kvm ]]; then
    accel=kvm
    cpu=host
fi

graphics=(-vga none -device virtio-vga-gl)
display=gtk,gl=on
if [[ -n $iso || ${CHAACUX_VM_GRAPHICS:-} == standard ]]; then
    graphics=(-vga std)
    display=gtk
fi

qemu-system-x86_64 -machine "q35,accel=$accel" -cpu "$cpu" -m "${CHAACUX_VM_RAM:-4096}" -smp 4 \
    -drive "file=$state/guest.qcow2,format=qcow2,if=virtio" \
    -nic user,model=virtio-net-pci "${graphics[@]}" -device virtio-tablet-pci \
    -virtfs "local,path=$share,mount_tag=chaacux,security_model=none,readonly=on" \
    -serial mon:stdio -display "${CHAACUX_VM_DISPLAY:-$display}" "${boot[@]}"
