-- KawiilWM's current desktop session (Hyprland 0.57 Lua config).
--
-- The scrolling layout uses named compartments, each with its own wallpaper.
-- See config/hyprland/README.md.
--
-- Check syntax with:  Hyprland --verify-config -c config/hyprland/hyprland.lua

local home = os.getenv("HOME")
local root = os.getenv("KAWIILWM_ROOT") or (home .. "/Projects/KawiilWM")
hl.env("KAWIILWM_ROOT", root)
hl.env("KAWIILWM_SESSION", "hyprland")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
-- Qt apps take the KawiilWM palette from config/qt/ via qt6ct.
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")

-- Palette (themes/palette.toml): jade focus, copper elsewhere.
local jade   = "rgba(4fae91ff)"
local copper = "rgba(c48b59aa)"

local terminal = 'ghostty --theme="$KAWIILWM_ROOT/config/ghostty/Xibalba"'
local cheatsheet_class = "org.kawiilwm.Cheatsheet"
local cheatsheet_match = "^org\\.kawiilwm\\.Cheatsheet$"
local tree_class = "org.kawiilwm.ProjectTree"
local tree_workspace = "project-tree"
local launcher = 'fuzzel --config "$KAWIILWM_ROOT/config/fuzzel/fuzzel.ini"'
local creative = os.getenv("KAWIILWM_PROFILE") == "creative"

-- Compartments: workspace id -> name and wallpaper (config/wallpaper/compartments).
local walls = root .. "/config/wallpaper/compartments/"
local compartments = {
    [1] = { name = "Media",   wallpaper = walls .. "chaacux-chacmool-ember-4k.png" },
    [2] = { name = "DEV",     wallpaper = walls .. "chaacux-kawiil-maya-blue-4k.png" },
    [3] = { name = "System",  wallpaper = walls .. "chaacux-kinich-ahau-crimson-4k.png" },
    [4] = { name = "Private", wallpaper = walls .. "chaacux-ah-puch-jade-4k.png" },
}

-- DEV workspaces share its wallpaper. Dedicated terminal app IDs let Hyprland
-- route CLI tools without matching window titles or moving ordinary terminals.
local provider_workspaces = {
    [5] = {
        name = "ChatGPT",
        class = "^Chatgpt$",
        launch = "gtk-launch chatgpt",
    },
    [6] = {
        name = "Claude",
        class = "^org\\.kawiilwm\\.Claude$",
        launch = terminal .. " --class=org.kawiilwm.Claude -e claude",
    },
    [7] = {
        name = "Gemini",
        class = "^org\\.kawiilwm\\.Gemini$",
        launch = terminal .. " --class=org.kawiilwm.Gemini -e gemini",
    },
    [8] = {
        name = "Factory/Droid",
        class = "^(factory-desktop|org\\.kawiilwm\\.Droid)$",
        launch = terminal .. " --class=org.kawiilwm.Droid -e droid",
    },
}

local function shell_quote(path)
    return "'" .. path:gsub("'", "'\\''") .. "'"
end

local function file_exists(path)
    local handle = io.open(path, "r")
    if handle then
        handle:close()
        return true
    end
    return false
end

local function find_executable(candidates)
    for _, path in ipairs(candidates) do
        if file_exists(path) then return path end
    end
    return nil
end

-- Prefer awww (Fedora) and fall back to swww (Void Linux).
local wall_tool = find_executable({
    "/usr/bin/awww", "/usr/local/bin/awww",
    "/usr/bin/swww", "/usr/local/bin/swww",
})
local wall_cmd = wall_tool and (wall_tool:match("swww$") and "swww" or "awww") or "awww"
local wall_daemon = wall_cmd .. "-daemon"
local bar_config = creative and "hyprland-creative.json" or "hyprland.json"

-- Show a compartment's wallpaper with a short fade. An image that is not 16:9
-- can set `fill` (hex colour) to be fitted on that colour instead of cropped.
local function show_wallpaper(id)
    local c = compartments[id] or (provider_workspaces[id] and compartments[2])
    if not c then return end
    local resize = c.fill and (" --resize fit --fill-color " .. c.fill) or ""
    hl.exec_cmd(wall_cmd .. " img --transition-type fade --transition-duration 0.4" .. resize
        .. " " .. shell_quote(c.wallpaper))
end

---------------
-- MONITORS
---------------
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
-- Secondary (AOC 2460G4) mirrors the main AOC 32G1WG4. Delete this line to
-- return to an extended desktop.
if not creative then
    hl.monitor({ output = "HDMI-A-1", mode = "preferred", position = "auto", scale = 1, mirror = "HDMI-A-2" })
end

---------------
-- AUTOSTART
---------------
hl.on("hyprland.start", function()
    -- On non-systemd hosts (e.g. Void/runit), start user audio and Secret Service daemons.
    hl.exec_cmd("sh -c 'test -d /run/systemd/system || ! command -v pipewire >/dev/null || pgrep -x pipewire >/dev/null || exec pipewire'")
    hl.exec_cmd("sh -c 'test -d /run/systemd/system || ! command -v gnome-keyring-daemon >/dev/null || pgrep -x gnome-keyring-daemon >/dev/null || gnome-keyring-daemon --start --components=secrets'")
    hl.exec_cmd('/usr/bin/python3 -B "$KAWIILWM_ROOT/config/waybar/wallpaper_style.py" "$KAWIILWM_ROOT/config/waybar/'
        .. bar_config .. '"')
    hl.exec_cmd('/usr/bin/python3 -B "$KAWIILWM_ROOT/components/ribbon/shell.py"')
    hl.exec_cmd('/usr/bin/python3 -B "$KAWIILWM_ROOT/components/overview/overview.py" --daemon --profile '
        .. (creative and "creative" or "compartments"))
    hl.exec_cmd("/usr/bin/mako -c \"$KAWIILWM_ROOT/config/mako/config\"")
    local polkit_agent = find_executable({
        "/usr/libexec/kf6/polkit-kde-authentication-agent-1",
        "/usr/libexec/polkit-kde-authentication-agent-1",
        "/usr/libexec/polkit-gnome-authentication-agent-1",
    })
    if polkit_agent then
        hl.exec_cmd(polkit_agent)
    end
    hl.exec_cmd(wall_daemon)
    if not creative then
        hl.exec_cmd("sleep 1 && " .. wall_cmd .. " img " .. shell_quote(compartments[1].wallpaper))
    end
end)

-- Unassigned workspaces keep the previous wallpaper.
if not creative then
    hl.on("workspace.active", function(ws)
        if ws and not ws.special then show_wallpaper(ws.id) end
    end)
end

---------------
-- LOOK AND FEEL
---------------
hl.config({
    general = {
        -- Keep the compartment wallpaper visible between and beside windows.
        gaps_in = 28,
        -- With Waybar's 66 px reservation, windows start 3 px below the 120 px medallion.
        -- The lower Ribbon reserves its own height, leaving only the clearance here.
        gaps_out = { top = 64, right = 56, bottom = 15, left = 56 },
        border_size = 3,
        col = { active_border = jade, inactive_border = copper },
        layout = "scrolling",
        resize_on_border = false,
        allow_tearing = false,
    },
    decoration = {
        rounding = 6,
        -- See-through windows; fullscreen windows stay opaque.
        active_opacity = 0.90,
        inactive_opacity = 0.78,
        fullscreen_opacity = 1.0,
        shadow = { enabled = true, range = 8, render_power = 3, color = 0xee0c0e12 },
        blur = { enabled = false },
    },
    scrolling = {
        column_width = 0.5,
        explicit_column_widths = "0.33333, 0.5, 0.66667",
        fullscreen_on_one_column = false,
        follow_focus = true,
    },
    misc = {
        force_default_wallpaper = 0,
        disable_hyprland_logo = true,
    },
    input = {
        kb_layout = "us",
        numlock_by_default = true,
        follow_mouse = 1,
        touchpad = { natural_scroll = true, tap_to_click = true },
    },
})

hl.curve("easeOutQuint", { type = "bezier", points = { {0.23, 1}, {0.32, 1} } })
hl.animation({ leaf = "global",     enabled = true, speed = 8, bezier = "default" })
hl.animation({ leaf = "windows",    enabled = true, speed = 4, bezier = "easeOutQuint" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 4, bezier = "easeOutQuint", style = "slidevert" })

if not creative then
    for id, c in pairs(compartments) do
        hl.workspace_rule({ workspace = tostring(id), default_name = c.name, persistent = true })
    end
    for id, workspace in pairs(provider_workspaces) do
        hl.workspace_rule({ workspace = tostring(id), default_name = workspace.name, persistent = true })
    end
end

---------------
-- KEY BINDINGS
---------------
local mod = "SUPER"
local function bind(keys, dsp, opts) hl.bind(mod .. " + " .. keys, dsp, opts) end

bind("T", hl.dsp.exec_cmd(terminal))
local tree_launch
hl.on("window.open", function(window)
    if window and window.class == tree_class then tree_launch = nil end
end)
bind("G", function()
    if hl.get_windows({ class = tree_class, mapped = true })[1] then
        hl.dispatch(hl.dsp.workspace.toggle_special(tree_workspace))
    elseif not tree_launch then
        local launch = {}
        tree_launch = launch
        hl.timer(function()
            if tree_launch == launch then tree_launch = nil end
        end, { timeout = 3000, type = "oneshot" })
        hl.exec_cmd(terminal .. ' --gtk-single-instance=false --background-opacity=1 --font-size=10'
            .. ' --class=' .. tree_class .. ' --title="Open a project shell"'
            .. ' -e /usr/bin/python3 -B "$KAWIILWM_ROOT/components/project-tree/project_tree.py" --scratchpad')
    end
end)
bind("D", hl.dsp.exec_cmd(launcher))
bind("O", hl.dsp.exec_cmd('/usr/bin/python3 -B "$KAWIILWM_ROOT/components/overview/overview.py" --toggle --profile '
    .. (creative and "creative" or "compartments")))
bind("F1", function()
    local window = hl.get_windows({ class = cheatsheet_class, mapped = true })[1]
    if window then
        hl.dispatch(hl.dsp.focus({ window = window }))
    else
        hl.exec_cmd(terminal .. ' --gtk-single-instance=false --background-opacity=1'
            .. ' --font-size=10 --palette="0=#111619"'
            .. ' --class=' .. cheatsheet_class .. ' --title="KawiilWM cheat sheet"'
            .. ' -e /usr/bin/python3 -B "$KAWIILWM_ROOT/components/cheatsheet/cheatsheet.py"')
    end
end)
bind("Q", hl.dsp.window.close())
bind("ALT + L", hl.dsp.exec_cmd("swaylock"))
bind("SHIFT + E", hl.dsp.exit())

-- Focus: columns left/right, windows up/down.
for key, dir in pairs({ Left = "left", Right = "right", Up = "up", Down = "down",
                        H = "left", L = "right", K = "up", J = "down" }) do
    bind(key, hl.dsp.focus({ direction = dir }))
end

-- Move columns (scrolling layout messages).
bind("CTRL + Left",  hl.dsp.layout("swapcol l"))
bind("CTRL + Right", hl.dsp.layout("swapcol r"))
bind("CTRL + H",     hl.dsp.layout("swapcol l"))
bind("CTRL + L",     hl.dsp.layout("swapcol r"))

-- Column width: cycle presets, nudge, fit.
bind("R",         hl.dsp.layout("colresize +conf"))
bind("SHIFT + R", hl.dsp.layout("colresize -conf"))
bind("Minus",     hl.dsp.layout("colresize -0.1"))
bind("Equal",     hl.dsp.layout("colresize +0.1"))
bind("CTRL + F",  hl.dsp.layout("fit active"))
bind("SHIFT + F", hl.dsp.window.fullscreen())
bind("V",         hl.dsp.window.float({ action = "toggle" }))

if creative then
    dofile(root .. "/config/hyprland/creative.lua")(root, wall_cmd, bind, shell_quote)
else
    -- Workspaces 1-9 and moving the focused window to them.
    for i = 1, 9 do
        bind(tostring(i),    hl.dsp.focus({ workspace = i }))
        bind("CTRL + " .. i, hl.dsp.window.move({ workspace = i }))
    end
    for id, workspace in pairs(provider_workspaces) do
        bind("SHIFT + " .. id, hl.dsp.exec_cmd(workspace.launch))
    end
end
bind("Page_Down", hl.dsp.focus({ workspace = "e+1" }))
bind("Page_Up",   hl.dsp.focus({ workspace = "e-1" }))
bind("U",         hl.dsp.focus({ workspace = "e+1" }))
bind("I",         hl.dsp.focus({ workspace = "e-1" }))
bind("mouse_down", hl.dsp.focus({ workspace = "e+1" }))
bind("mouse_up",   hl.dsp.focus({ workspace = "e-1" }))

-- Scratchpad (KeePassXC): Super+S shows or hides it, Super+Ctrl+S moves a window in.
bind("S",        hl.dsp.workspace.toggle_special("scratchpad"))
bind("CTRL + S", hl.dsp.window.move({ workspace = "special:scratchpad" }))

-- Mouse move/resize.
bind("mouse:272", hl.dsp.window.drag(),   { mouse = true })
bind("mouse:273", hl.dsp.window.resize(), { mouse = true })

-- Screenshot of the whole screen to the clipboard.
hl.bind("Print", hl.dsp.exec_cmd("grim - | wl-copy"))

-- Media and volume keys, allowed while locked.
local locked = { locked = true, repeating = true }
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.1+ -l 1.0"), locked)
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.1-"), locked)
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), locked)
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"), locked)
hl.bind("XF86AudioPlay",        hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev",        hl.dsp.exec_cmd("playerctl previous"), { locked = true })
hl.bind("XF86AudioNext",        hl.dsp.exec_cmd("playerctl next"), { locked = true })

---------------
-- WINDOW RULES
---------------
hl.window_rule({ name = "suppress-maximize", match = { class = ".*" }, suppress_event = "maximize" })
hl.window_rule({
    name = "project-tree",
    match = { class = "^org\\.kawiilwm\\.ProjectTree$" },
    workspace = "special:" .. tree_workspace,
    float = true,
    size = { "min(760, monitor_w*0.85)", "min(640, monitor_h*0.75)" },
    center = true,
    opaque = true,
})
hl.window_rule({
    name = "cheatsheet",
    match = { class = cheatsheet_match },
    float = true,
    size = { "min(900, monitor_w*0.90)", "min(600, monitor_h-min(132, monitor_h*0.28)-48)" },
    move = { "(monitor_w-window_w)*0.5", "max((monitor_h-window_h)*0.5, min(132, monitor_h*0.28))" },
    opaque = true,
})

-- Apps open in their compartment, and focus follows them there.
local function place(name, class, workspace)
    hl.window_rule({ name = name, match = { class = class }, workspace = workspace })
end
-- Video stays opaque even when windowed.
hl.window_rule({ name = "opaque-video", match = { class = "^(vlc|mpv)$" }, opacity = "1.0 override 1.0 override" })

place("scratchpad-vault", "^(org\\.keepassxc\\.KeePassXC)$",                           "special:scratchpad")

if not creative then
    place("media-browser",   "^(org\\.mozilla\\.firefox|vlc)$",                          "1")
    place("system-tools",    "^(org\\.gnome\\.(SystemMonitor|DiskUtility|baobab|Settings)|org\\.pulseaudio\\.pavucontrol|nvidia-settings)$", "3")
    place("private-apps",    "^(Tor Browser|org\\.kde\\.kleopatra|FeatherWallet)$",       "4")
    for id, workspace in pairs(provider_workspaces) do
        place("dev-provider-" .. id, workspace.class, tostring(id))
    end
end
