# Launcher entries

Desktop entries for applications installed outside the package manager, so
they appear in fuzzel:

- `antigravity.desktop`: the unpacked Antigravity build in `~/antigravity`.
- `feather.desktop`: the Feather Wallet AppImage in `~/feather`.

Both use absolute `/home/zzz` paths for `Exec` and `Icon`; adjust them on
another machine. Install by copying the files to
`~/.local/share/applications/` and running
`update-desktop-database ~/.local/share/applications`.

Rollback: delete the copied `.desktop` files and rerun
`update-desktop-database`.
