#!/bin/sh
set -eu

cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)"
KAWIILWM_ROOT=$PWD
export KAWIILWM_ROOT

python3 -B - <<'PY'
import ast
import json
from pathlib import Path
import re
import subprocess
import tomllib

files = subprocess.check_output(
    ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
).decode().split("\0")
for name in set(filter(None, files)):
    path = Path(name)
    if not path.exists():
        if path.is_symlink():
            raise SystemExit(f"Broken link: {path}")
        continue
    if path.suffix == ".py":
        ast.parse(path.read_text(), filename=name)
    elif path.suffix == ".toml":
        tomllib.loads(path.read_text())
    elif path.suffix == ".json" and path.parts[0] in {"config", "components"}:
        json.loads(path.read_text())
config = Path("config/hyprland/hyprland.lua").read_text()
for filename in re.findall(r'wallpaper = walls \.\. "([^"]+)"', config):
    if not (Path("config/wallpaper/compartments") / filename).is_file():
        raise SystemExit(f"Missing compartment wallpaper: {filename}")
creative = Path("config/hyprland/creative.lua").read_text()
for filename in re.findall(r'(?:wallpaper|obsidian) = "/([^"]+)"', creative):
    if not Path(filename).is_file():
        raise SystemExit(f"Missing creative workspace wallpaper: {filename}")
PY

for suite in components/tzolkin components/diagnostics components/realm-preview \
    components/ribbon config/wallpaper prototypes/hyprland-v0.0.2/shell prototypes/hyprland-v0.0.2/council
do
    python3 -B -m unittest discover -s "$suite"
done

if command -v Hyprland >/dev/null 2>&1; then
    for profile in compartments creative; do
        printf 'Checking Hyprland profile %s\n' "$profile"
        config=$(KAWIILWM_PROFILE="$profile" Hyprland --verify-config -c "$PWD/config/hyprland/hyprland.lua" 2>&1) || {
            printf '%s\n' "$config" >&2
            exit 1
        }
        printf '%s\n' "$config"
        printf '%s\n' "$config" | grep -Fxq 'config ok'
    done
else
    printf '%s\n' 'Skipped Hyprland config validation (Hyprland unavailable).'
fi

if command -v fuzzel >/dev/null 2>&1; then
    fuzzel --check-config --config "$PWD/config/fuzzel/fuzzel.ini"
fi
