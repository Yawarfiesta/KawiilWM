# KawiilWM notifications

Hyprland starts mako with the adjacent `config` and starts the KDE polkit
agent separately. The theme uses obsidian, limestone, and jade, with
brass for low urgency and copper for critical notifications. Critical
notifications stay until dismissed.

```sh
makoctl reload
makoctl dismiss --all
notify-send "Test" "Hello"
```
