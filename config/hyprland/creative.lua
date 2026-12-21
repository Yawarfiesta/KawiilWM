-- The opt-in creative workspace profile for Hyprland 0.57.
return function(root, wall_cmd, bind, shell_quote)
    local primary = os.getenv("KAWIILWM_PRIMARY_OUTPUT") or "HDMI-A-2"
    local portrait = os.getenv("KAWIILWM_PORTRAIT_OUTPUT") or "HDMI-A-1"
    local rotation = tonumber(os.getenv("KAWIILWM_PORTRAIT_TRANSFORM")) or 1
    local workspaces = {
        { name = "Inspiration", wallpaper = "/config/wallpaper/compartments/chaacux-kawiil-maya-blue-4k.png" },
        { name = "Knowledge",       wallpaper = "/config/wallpaper/creative/knowledge.webp" },
        { name = "Creation",        wallpaper = "/config/wallpaper/creative/creation.webp" },
        { name = "Execution",       wallpaper = "/config/wallpaper/creative/execution.webp" },
        { name = "Fruition",        wallpaper = "/config/wallpaper/creative/fruition.webp" },
        { name = "Experimentation", wallpaper = "/config/wallpaper/creative/experimentation.webp" },
        { name = "Reflection", wallpaper = "/prototypes/hyprland-v0.0.2/wallpapers/chaacux-ixchel-amethyst-4k.png" },
        { name = "Renewal",         wallpaper = "/config/wallpaper/creative/renewal.webp" },
        { name = "Read" },
        { name = "Dialogue" },
        { name = "Memory" },
        { name = "Witness" },
    }
    local keys = { "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "F11", "F12" }
    local obsidian = "/config/wallpaper/creative/obsidian.png"

    hl.monitor({ output = primary, mode = "preferred", position = "0x0", scale = 1 })
    hl.monitor({ output = portrait, mode = "preferred", position = "auto-right", scale = 1, transform = rotation })
    hl.config({ binds = { hide_special_on_workspace_change = true } })

    for id, workspace in ipairs(workspaces) do
        hl.workspace_rule({
            workspace = tostring(id),
            default_name = workspace.name,
            monitor = id <= 8 and primary or portrait,
            default = id == 1 or id == 9,
            persistent = true,
        })
        bind(keys[id], hl.dsp.focus({ workspace = id }))
        bind("CTRL + " .. keys[id], hl.dsp.window.move({ workspace = id }))
    end

    local commitment = 3
    bind("SHIFT + B", function()
        local ws = hl.get_active_workspace()
        if ws and ws.id >= 1 and ws.id <= 5 then
            commitment = ws.id
            hl.notification.create({ text = "Return to " .. workspaces[commitment].name, timeout = 1800 })
        else
            hl.notification.create({ text = "Set your return point from Inspiration through Fruition", timeout = 2600 })
        end
    end)
    bind("B", function()
        hl.dispatch(hl.dsp.focus({ workspace = commitment }))
    end)
    bind("C", function()
        local monitor = hl.get_active_monitor()
        if monitor then
            hl.exec_cmd("sh " .. shell_quote(root .. "/config/fuzzel/capture-idea.sh")
                .. " " .. shell_quote(monitor.name))
        end
    end)

    -- Read each output's current workspace after a burst of compositor events.
    -- During startup, wait briefly for the wallpaper daemon to create its surfaces.
    local shown = {}
    local queued = false
    local function refresh_wallpapers(delay)
        if queued then return end
        queued = true
        hl.timer(function()
            queued = false
            for _, monitor in ipairs(hl.get_monitors()) do
                if not monitor.is_mirror then
                    local ws = monitor.active_workspace
                    local role = ws and workspaces[ws.id]
                    local background = root .. ((role and role.wallpaper) or obsidian)
                    if shown[monitor.name] ~= background then
                        hl.exec_cmd(wall_cmd .. " img --outputs " .. shell_quote(monitor.name)
                            .. " --transition-type fade --transition-duration 0.25 --resize fit --fill-color 111619"
                            .. " " .. shell_quote(background))
                        shown[monitor.name] = background
                    end
                end
            end
        end, { timeout = delay, type = "oneshot" })
    end

    hl.on("hyprland.start", function()
        hl.timer(function()
            shown = {}
            refresh_wallpapers(100)
        end, { timeout = 1000, type = "oneshot" })
    end)
    for _, event in ipairs({ "workspace.active", "workspace.move_to_monitor", "monitor.added" }) do
        hl.on(event, function() refresh_wallpapers(100) end)
    end
    hl.on("monitor.removed", function(monitor)
        shown[monitor.name] = nil
        refresh_wallpapers(100)
    end)
end
