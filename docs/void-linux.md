# ChaacUX on Void Linux

This experimental setup runs ChaacUX’s Niri and Waybar configuration from a
checkout on an existing Void Linux system. Start on an x86_64 glibc guest if you
want to try live power actions. Keep your current desktop and login method
available. Follow the [Void installation guide][install] for the base system.

## Prepare the desktop

Install these packages from an administrator shell on the Void system. Review
the XBPS transaction before accepting it.

```sh
xbps-install -S niri Waybar ghostty fuzzel swaylock dbus elogind polkit \
  python3 python3-gobject gtk+3 gtk-layer-shell librsvg
```

Use the normal runit setup for the system D-Bus service (`dbus`) and polkit
(`polkitd`). Void can start elogind through D-Bus. If `acpid` is enabled, follow
Void’s guidance on assigning ACPI events to one handler before enabling
elogind. Sign out and back in after setting up elogind so PAM registers the
session and creates `XDG_RUNTIME_DIR`. [Runit services][runit],
[session setup][session], [power management][power].

## Start ChaacUX from a text console

Sign in as a normal user on a local TTY and enter the ChaacUX checkout.
`loginctl session-status` should show your local session. Run this block in a
POSIX shell. It stages a temporary Niri config and starts one Waybar with the
files from the checkout. The Power menu starts in preview mode, so confirming
an item only shows preview feedback.

```sh
(
  set -eu
  export CHAACUX_ROOT="$PWD"
  export CHAACUX_POWER_PREVIEW=1
  stage=$(mktemp -d)
  trap 'rm -f -- "$stage/config" "$stage/config.kdl"; rmdir -- "$stage"' EXIT
  ln -s "$CHAACUX_ROOT/prototypes/niri-reference/config" "$stage/config"
  sed '/^spawn-at-startup "waybar"$/d' prototypes/niri-reference/config.kdl > "$stage/config.kdl"
  python3 -m json.tool prototypes/niri-reference/waybar.json >/dev/null
  niri validate -c "$stage/config.kdl"
  dbus-run-session -- niri -c "$stage/config.kdl" -- \
    waybar -c "$CHAACUX_ROOT/prototypes/niri-reference/waybar.json" \
    -s "$CHAACUX_ROOT/config/waybar/style.css"
)
```

Super+D opens Fuzzel, Super+T opens Ghostty, and Super+Shift+E quits Niri.
Quitting returns you to the console and removes the temporary config. You can
then return to your usual desktop. For a nested preview from an existing
graphical session, use
`components/diagnostics/preview.sh --live-layout`.

## Verify the Power menu in a disposable guest

Void’s elogind build of `loginctl` provides `reboot` and `poweroff`. A working
system bus, a local elogind session, and polkit policy determine whether the
guest permits these actions. The menu uses the normal inhibitor checks.
[Void power management][power], [elogind loginctl manual][loginctl].

1. In preview mode, open Power and select Restart. Check that **Cancel** has
   focus and that confirming shows preview feedback.
2. To test live actions, save your guest work and rerun the TTY block in the
   guest. Replace `export CHAACUX_POWER_PREVIEW=1` with
   `unset CHAACUX_POWER_PREVIEW`. Confirm Restart, sign in again, and then
   confirm Shut down.
3. To check inhibition, start
   `elogind-inhibit --what=shutdown --mode=block sleep 120` in a guest terminal.
   With the inhibitor active, try Restart from the menu as the normal user
   and verify that the guest stays up. End the inhibitor with Ctrl+C.

Automated tests cover command selection and preview blocking. Live Void power
actions, hardware graphics, audio, Bluetooth, portals, the greeter, and the
wallpaper renderer remain unverified by this setup.

[install]: https://docs.voidlinux.org/installation/live-images/guide.html
[runit]: https://docs.voidlinux.org/config/services/index.html
[session]: https://docs.voidlinux.org/config/session-management.html
[power]: https://docs.voidlinux.org/config/power-management.html#elogind
[loginctl]: https://github.com/elogind/elogind/blob/v252.39/man/loginctl.xml
