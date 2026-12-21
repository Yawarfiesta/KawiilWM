# Waybar dropdown preview

From the checkout root, in a graphical session:

```sh
sh components/diagnostics/preview.sh
```

Requires Niri, Waybar, `dbus-run-session`, and system Python 3 with the
GTK 3, Cairo, and GtkLayerShell bindings. The launcher uses a minimal Niri
config and a separate session bus. It does not load the live Niri config
or change startup settings.

In the nested window, click **Diagnostics** in the status group to open
the panel. It hangs directly below the tab, which takes on the panel's
shade. Click it again or press **Escape** to close the panel. Close the
nested window or press **Alt+Shift+Q** inside it to exit the preview.

The **Bluetooth** tab lists paired devices from BlueZ,
with connection status and battery percentage when BlueZ reports it.
It updates while open. Opening a dropdown closes the previous one. The preview
does not scan, pair, disconnect, or change Bluetooth settings.

The **Noise** tab next to Diagnostics uses the default microphone while
it's open. It shows a live quarter-second level, an average over up to the
last 10 seconds, and the highest quarter-second level since opening it.
Closing the panel stops capture and clears the readings. It does not save
audio or send it anywhere. It needs `pactl` and `parec` (Fedora:
`pulseaudio-utils`) with either PipeWire's PulseAudio server or PulseAudio
itself. If the panel cannot find a microphone, select one as the default
input in your sound settings and reopen the panel.

The numbers are **dBFS**, relative to the microphone signal's digital
limit, not calibrated dB SPL or dBA. Use the same microphone position
and fixed input gain to compare changes over time. For absolute noise
levels, use a calibrated sound level meter.

The dark ⏻ **Power menu** medallion sits over copper at the far left in both preview modes.
**Lock**, **Log out**, **Restart**, and **Shut down** are all inert.
The last three open individual confirmations, with focus on **Cancel**.
**Cancel** or **Escape** returns to the menu without running anything.
A second **Escape** closes the menu. Confirming an action only shows a
preview message, including in `--live-layout` mode.

The sampler reads aggregate CPU and RAM utilization from Linux every five
seconds. It queries GPU utilization for NVIDIA device index 0 with a
two-second timeout. A missing or failed reading shows as **Unavailable**
and leaves a gap in that graph. CPU needs two readings to report a value.
Each graph uses a 0–100% scale and the same rolling 20-minute time axis.
History fills in from the right and continues while the panel is closed.
Nothing persists after exit.

```sh
python3 -B -m unittest discover -s components/diagnostics -v
```

The default preview uses sample idle, audio, network, and tray labels, but
Noise uses your real microphone if you open it. To preview the historical
Niri Waybar layout (without Noise), run
`sh components/diagnostics/preview.sh --live-layout`. Neither mode changes the
running live bar or verifies live startup or rollback.
