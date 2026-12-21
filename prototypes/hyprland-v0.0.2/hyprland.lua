-- ChaacUX on Hyprland: nested prototype.
-- Start with ./run-nested.sh; nothing here touches ~/.config/hypr.
-- Written against the Hyprland Lua config (0.55+) as documented on the
-- wiki's main branch in December 2026.

local palette    = require("palette")
local workspaces = require("workspaces")
local binds      = require("binds")
local headers    = require("headers")

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })

hl.config({
    general = {
        layout      = "scrolling",
        gaps_in     = 12,
        gaps_out    = 24,
        border_size = 2,
        col = {
            active_border   = palette.css.jade,
            inactive_border = palette.css.slate,
        },
    },
    decoration = {
        rounding = 6,
        shadow = { enabled = true, range = 12, render_power = 3, color = 0xcc000000 },
        blur   = { enabled = false },
    },
    scrolling = {
        column_width           = 0.5,
        focus_fit_method       = 0, -- 0 = center, as in the mockup's centered focus
        explicit_column_widths = "0.333, 0.5, 0.667, 1.0",
        fullscreen_on_one_column = false,
        wrap_focus             = false,
    },
    misc = {
        force_default_wallpaper = 0,
        disable_hyprland_logo   = true,
        background_color        = palette.obsidian,
    },
})

workspaces.setup()
binds.setup({
    terminal = os.getenv("CHAACUX_TERMINAL") or "ghostty",
    launcher = os.getenv("CHAACUX_LAUNCHER") or "fuzzel",
    -- run-nested.sh exports CHAACUX_HYPR_ROOT; the widget lives in council/
    council  = "python3 -B " .. (os.getenv("CHAACUX_HYPR_ROOT") or ".") .. "/council/widget.py",
    lock     = os.getenv("CHAACUX_LOCK") or "swaylock --daemonize",
})
headers.setup()

local root = os.getenv("CHAACUX_HYPR_ROOT") or "."

hl.on("hyprland.start", function()
    hl.dispatch(hl.dsp.focus({ workspace = 1 }))
    -- Wallpaper, top bar, medallion and ribbon footer (one GTK process).
    hl.exec_cmd("python3 -B " .. root .. "/shell/shell.py")
end)
