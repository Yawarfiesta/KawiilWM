#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID != 0 || ! $(systemd-detect-virt) =~ ^(qemu|kvm)$ || ! -b /dev/vda ]]; then
    printf 'Run as root inside the QEMU installer with the preview disk attached.\n' >&2
    exit 1
fi
share=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
case ${1:-} in
    '')
        if [[ $(lsblk -nr -o NAME /dev/vda) != vda || -n $(wipefs -n /dev/vda) ]]; then
            printf 'The preview installer needs an empty /dev/vda.\n' >&2
            exit 1
        fi
        printf 'label: dos\n,,L,*\n' | sfdisk /dev/vda
        udevadm settle
        mkfs.ext4 -L chaacux-preview /dev/vda1
        ;;
    --resume)
        if [[ $(blkid -p -s LABEL -o value /dev/vda1) != chaacux-preview ]]; then
            printf 'The preview partition was not found.\n' >&2
            exit 1
        fi
        ;;
    *) printf 'Usage: %s [--resume]\n' "$0" >&2; exit 2 ;;
esac
if mountpoint -q /mnt; then
    if [[ $(findmnt -n -o SOURCE --mountpoint /mnt) != /dev/vda1 ]]; then
        printf 'The guest mount point /mnt is in use.\n' >&2
        exit 1
    fi
else
    mount -t ext4 /dev/vda1 /mnt
fi
nixos-generate-config --root /mnt --force
mkdir -p /mnt/etc/nixos/chaacux
cp -r "$share/." /mnt/etc/nixos/chaacux/
cat > /mnt/etc/nixos/configuration.nix <<'NIX'
{
  imports = [ ./hardware-configuration.nix ./chaacux/vm/nixos/desktop.nix ];
  boot.loader.grub = {
    enable = true;
    device = "/dev/vda";
  };
  boot.kernelParams = [ "console=tty0" "console=ttyS0,115200n8" ];
  networking.hostName = "chaacux-preview";
  users.users.preview = {
    isNormalUser = true;
    initialPassword = "chaacux";
  };
  fonts.fontconfig.enable = true;
  system.stateVersion = "26.05";
}
NIX
nixos-install --no-root-passwd
