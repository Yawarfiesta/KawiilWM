# KawiilWM SDDM greeter

A Qt 6 SDDM candidate built around the KawiilWM obsidian palette, a looping
16:9 Maya-inspired voxel sculpture animation, a distant low hovering glooming
Moon partially eclipsed by a far silhouetted stepped Mayan pyramid flanked by
layered jungle trees, palms, and bushes, and a lightweight low-rising smoke
veil with neonized Maya-blue and ember-copper highlights along the floor edge.
The clock and opaque sign-in form (with the KawiilWM Mayan avatar medallion in
its header) occupy a left-aligned column in the dark obsidian negative space,
leaving the animated figure on the right half unobstructed. On narrow windows
the column centers over a protective scrim, and on short windows focus scrolls
the form into view while the motion toggle and Power button stay fixed in the
footer.

The staged video is generated modern Maya-inspired concept art kept outside Git
(like the earlier Three Realms panoramas).

| Token | Value | Use |
| --- | --- | --- |
| Canvas | `#050C0E` | Video backdrop fill and scrims |
| Obsidian | `#111619` | Opaque sign-in panel and controls |
| Slate | `#182329` | Input fields and session selector |
| Maya blue | `#5ABCE6` | Primary action button and panel accent |
| Copper | `#C48B59` | Hostname rule and confirmed power action |
| Limestone | `#E5DDC9` | Primary typography and focus ring |

## Standalone preview

From the checkout root, with Qt 6 Qt Quick Controls, Qt Multimedia, and PySide6
available (`python3-pyside6` and `qt6-qtmultimedia` on Fedora):

```sh
/usr/bin/python3 -B config/sddm/preview.py
/usr/bin/python3 -B config/sddm/preview.py --size 360x600
```

Use a dummy account and password. Any non-empty pair simulates a successful
sign-in. An empty password simulates failure. Neither sign-in nor Power
contacts the system. **Tab** and **Shift+Tab** move focus. **Pause motion** /
**Play motion** toggles the looping backdrop without disturbing the form fields
or selected session. The Power menu requires confirmation and starts with
**Cancel** focused.

## Stage and review the SDDM candidate

The default local animation is
`~/Downloads/Body_swaying_in_continuous_loop_98b829fd_1080p.mp4` (override with
`--video PATH` or `KAWIILWM_SDDM_VIDEO`). Staging copies the video bitstream
losslessly via `ffmpeg` with audio stripped and `+faststart` enabled into
`artwork/backdrop.mp4`, and extracts frame 0 into `artwork/poster.png` as an
instant-paint and reduced-motion fallback. The local video stays out of Git.

```sh
/usr/bin/python3 -B config/sddm/stage.py
theme="$PWD/config/sddm/.local-build/kawiilwm"
/usr/bin/python3 -B config/sddm/preview.py --theme "$theme"
```

The staging tool refuses to overwrite an existing directory. Use
`--output PATH` to build another copy. Animation is enabled by default; to
start paused on the static poster frame, create `theme.conf.user` beside
`theme.conf` in the staged directory:

```ini
[General]
Animated=false
```

The value is case-insensitive (`false`, `0`, `no`, `off` start paused; missing
or unknown values default to animated). The footer toggle is session-local and
does not write to this file.

If the Qt 6 SDDM greeter binary is available, review the same directory in test
mode, preferably in a nested Wayland session:

```sh
sddm-greeter-qt6 --test-mode --theme "$theme"
```

The SDDM candidate uses the real greeter's hostname, last account, session
model, and login and power APIs. Test mode does not exercise real
authentication or power operations. **Keep your current display manager
active:** these steps do not install SDDM, edit display-manager settings, or
switch the display-manager service. Close the preview to return to the current
desktop.

## Automated preview checks

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
  /usr/bin/python3 -B config/sddm/test_preview.py \
  --screenshots "$PWD/config/sddm/.local-build/screenshots"
```

The checks drive real Qt windows at 1024×576, 640×360, 360×600, and 280×245.
They verify audio stripping, poster extraction, live `MediaPlayer` decoding,
unobstructed right-side backdrop framing, keyboard navigation and focus rings,
motion toggling and form persistence, compact scrolling, simulated sign-in,
power confirmation and cancellation, and `theme.conf.user` `Animated`
overrides. Pass `--synthetic` when running on a host without the local video.
The screenshot directory is ignored by Git.

On 21 December 2026, the offscreen preview passed at all four sizes using
the local concept video. The motion toggle paused the horizon and smoke
with the video, and the staged avatar appeared in the sign-in form.
