#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
state=${CHAACUX_VM_STATE:-$repo/vm/nixos/.local}
state=$(realpath -m -- "$state")
mkdir -p -- "$state"

iso=${1:-}
boot=()
if [[ -n $iso ]]; then
    [[ -s $iso ]] || { printf 'Installer ISO unavailable: %s\n' "$iso" >&2; exit 1; }
elif [[ ! -f $state/guest.qcow2 ]]; then
    printf 'Usage for first boot: %s /path/to/nixos-minimal.iso\n' "$0" >&2
    exit 1
fi

if [[ ! -f $state/guest.qcow2 ]]; then
    qemu-img create -f qcow2 "$state/guest.qcow2" 40G
fi

scratch=$(mktemp -d "$state/share.XXXXXXXX")
trap 'find "$scratch" -depth -delete' EXIT
share=$scratch/source
mkdir "$share"
if [[ -n $iso ]]; then
    iso=$(realpath -- "$iso")
    boot=(-cdrom "$iso" -boot once=d)
    if [[ ${CHAACUX_VM_SERIAL_INSTALL:-0} == 1 ]]; then
        isoinfo -R -x /isolinux/isolinux.cfg -i "$iso" > "$scratch/isolinux.cfg"
        readarray -t installer < <(awk '
            /^LABEL boot-serial$/ { found=1; next }
            found && /^LABEL / { exit }
            found && /^(LINUX|INITRD|APPEND) / { sub(/^[^ ]+ /,""); print }
        ' "$scratch/isolinux.cfg")
        isoinfo -R -x "${installer[0]//\/\//\/}" -i "$iso" > "$scratch/kernel"
        isoinfo -R -x "${installer[2]//\/\//\/}" -i "$iso" > "$scratch/initrd"
        boot+=(-kernel "$scratch/kernel" -initrd "$scratch/initrd" -append "${installer[1]}")
    fi
fi

cd "$repo"
cp --parents -r prototypes/niri-reference/config.kdl prototypes/niri-reference/config/niri/terminal.kdl prototypes/niri-reference/waybar.json vm/nixos/{desktop.nix,install.sh} \
    config/waybar/{style.css,palette.css,strip-shadow-left.svg,strip-shadow-right.svg} \
    components/{diagnostics,tzolkin} "$share"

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
