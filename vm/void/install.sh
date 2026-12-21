#!/usr/bin/env bash
# Runs as root inside the Void live ISO; installs a disposable ChaacUX preview to /dev/vda.
set -euo pipefail

if [[ $EUID != 0 || $(cat /sys/class/dmi/id/sys_vendor 2>/dev/null) != QEMU || ! -b /dev/vda ]]; then
    printf 'Run as root inside the QEMU installer with the preview disk attached.\n' >&2
    exit 1
fi
share=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
repo=${CHAACUX_VOID_REPO:-https://repo-default.voidlinux.org/current}

case ${1:-} in
    '')
        if [[ $(lsblk -nr -o NAME /dev/vda) != vda || -n $(wipefs -n /dev/vda) ]]; then
            printf 'The preview installer needs an empty /dev/vda.\n' >&2
            exit 1
        fi
        printf 'label: dos\n,,L,*\n' | sfdisk /dev/vda
        udevadm settle 2>/dev/null || sleep 2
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

packages=(
    base-system grub dhcpcd
    dbus elogind polkit greetd tuigreet mesa-dri
    niri xwayland-satellite Waybar swaybg swaylock fuzzel mako
    pipewire wireplumber pavucontrol playerctl brightnessctl bluez
    xdg-desktop-portal xdg-desktop-portal-gtk xdg-desktop-portal-gnome
    python3 python3-gobject gtk+3 gtk-layer-shell librsvg gdk-pixbuf pango
    ghostty noto-fonts-ttf dejavu-fonts-ttf
)
# The live ISO's xbps can be too old for the current repository.
xbps-install -Syu -R "$repo" xbps
mkdir -p /mnt/var/db/xbps/keys
cp /var/db/xbps/keys/* /mnt/var/db/xbps/keys/
XBPS_ARCH=x86_64 xbps-install -Sy -r /mnt -R "$repo" "${packages[@]}"

for fs in proc sys dev; do
    mountpoint -q "/mnt/$fs" || mount --rbind "/$fs" "/mnt/$fs"
done
in_guest() { chroot /mnt "$@"; }

echo chaacux-preview > /mnt/etc/hostname
grep -qx 'en_US.UTF-8 UTF-8' /mnt/etc/default/libc-locales ||
    echo 'en_US.UTF-8 UTF-8' >> /mnt/etc/default/libc-locales
cat > /mnt/etc/fstab <<FSTAB
UUID=$(blkid -s UUID -o value /dev/vda1) / ext4 defaults 0 1
tmpfs /tmp tmpfs defaults,nosuid,nodev 0 0
FSTAB
grep -q 'console=ttyS0' /mnt/etc/default/grub ||
    sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/GRUB_CMDLINE_LINUX_DEFAULT="\1 console=tty0 console=ttyS0,115200n8"/' \
        /mnt/etc/default/grub
in_guest grub-install /dev/vda
in_guest xbps-reconfigure -fa

in_guest id preview >/dev/null 2>&1 ||
    in_guest useradd -m -G wheel,audio,video,input -s /bin/bash preview
# Void's /etc/pam.d/chpasswd ends in pam_permit, so PAM-mode chpasswd reports
# success without writing. -c makes chpasswd hash and write /etc/shadow itself.
echo preview:chaacux | in_guest chpasswd -c SHA512
if ! awk -F: '$1 == "preview" && $2 ~ /^\$6\$/ { ok = 1 } END { exit !ok }' /mnt/etc/shadow; then
    printf 'Setting the preview password failed.\n' >&2
    exit 1
fi
in_guest passwd -l root

# runit: a service is enabled by linking it into the default runlevel.
# elogind is left to D-Bus activation (the Void handbook default); enabling its
# runit service as well races with activation and leaves runsv in a restart loop.
for sv in dhcpcd dbus polkitd bluetoothd greetd; do
    ln -sfn "/etc/sv/$sv" "/mnt/etc/runit/runsvdir/default/$sv"
done
rm -f /mnt/etc/runit/runsvdir/default/elogind
install -m 644 "$share/vm/void/greetd.toml" /mnt/etc/greetd/config.toml

# PipeWire launches WirePlumber and pipewire-pulse (Void handbook layout).
mkdir -p /mnt/etc/pipewire/pipewire.conf.d
ln -sfn /usr/share/examples/wireplumber/10-wireplumber.conf /mnt/etc/pipewire/pipewire.conf.d/
ln -sfn /usr/share/examples/pipewire/20-pipewire-pulse.conf /mnt/etc/pipewire/pipewire.conf.d/

root=/usr/local/share/chaacux
rm -rf "/mnt$root"
mkdir -p "/mnt$root/components" "/mnt$root/config/ghostty"
cp -r "$share/components/diagnostics" "$share/components/tzolkin" "/mnt$root/components/"
cp "$share/config/ghostty/Xibalba" "/mnt$root/config/ghostty/"

# Niri reads /etc/niri/config.kdl when the user has no config of their own.
mkdir -p /mnt/etc/niri/config/niri
{ cat "$share/prototypes/niri-reference/config.kdl"; printf '\ninclude "config/niri/void-session.kdl"\n'; } \
    > /mnt/etc/niri/config.kdl
cp "$share/vm/void/session.kdl" /mnt/etc/niri/config/niri/void-session.kdl
# VirGL exposes OpenGL 4.2; Ghostty needs 4.3, so it renders in software here.
sed 's/spawn "ghostty"/spawn "env" "LIBGL_ALWAYS_SOFTWARE=1" "ghostty"/' \
    "$share/prototypes/niri-reference/config/niri/terminal.kdl" > /mnt/etc/niri/config/niri/terminal.kdl

# Power actions stay live: checking elogind's Restart/Shut down is the point of this VM.
mkdir -p /mnt/etc/xdg/waybar
sed "s|\${CHAACUX_ROOT:-\$HOME/Projects/chaacux}|$root|g" "$share/prototypes/niri-reference/waybar.json" \
    > /mnt/etc/xdg/waybar/config
cp "$share"/config/waybar/{style.css,palette.css,strip-shadow-left.svg,strip-shadow-right.svg} \
    /mnt/etc/xdg/waybar/

mkdir -p /mnt/home/preview/.config/ghostty
echo "theme = $root/config/ghostty/Xibalba" > /mnt/home/preview/.config/ghostty/config
in_guest chown -R preview:preview /home/preview/.config

printf '\nChecks:\n'
in_guest niri validate -c /etc/niri/config.kdl
in_guest python3 -m json.tool /etc/xdg/waybar/config >/dev/null && echo 'Waybar config: valid JSON'
if grep -rqs pam_elogind /mnt/etc/pam.d/; then
    echo 'PAM: pam_elogind is wired in'
else
    echo 'PAM: pam_elogind NOT found in /etc/pam.d; logins will lack XDG_RUNTIME_DIR' >&2
fi
umount -R /mnt
printf 'Done. Power off, then start the installed guest with vm/void/run.sh\n'
