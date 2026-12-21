-- Keys from the ChaacUX ribbon mockup. Alt is the modifier so the nested
-- session does not fight the host compositor's Super binds.
local M = {}

function M.setup(opts)
    local mod = "ALT"

    -- Ribbon: pan between columns, centered focus
    hl.bind(mod .. " + H", hl.dsp.layout("focus l"))
    hl.bind(mod .. " + L", hl.dsp.layout("focus r"))
    hl.bind(mod .. " + SHIFT + H", hl.dsp.layout("swapcol l"))
    hl.bind(mod .. " + SHIFT + L", hl.dsp.layout("swapcol r"))

    -- Planes: up and down through the three workspaces
    hl.bind(mod .. " + J", hl.dsp.focus({ workspace = "e+1" }))
    hl.bind(mod .. " + K", hl.dsp.focus({ workspace = "e-1" }))
    for i = 1, 3 do
        hl.bind(mod .. " + " .. i,             hl.dsp.focus({ workspace = i }))
        hl.bind(mod .. " + SHIFT + " .. i,     hl.dsp.window.move({ workspace = i }))
    end

    -- Width: cycle the preset column widths
    hl.bind(mod .. " + R", hl.dsp.layout("colresize +conf"))
    hl.bind(mod .. " + F", hl.dsp.layout("fit active"))

    -- Apps
    hl.bind(mod .. " + D", hl.dsp.exec_cmd(opts.launcher))
    hl.bind(mod .. " + T", hl.dsp.exec_cmd(opts.terminal))
    hl.bind(mod .. " + Q", hl.dsp.window.close())

    -- Council widget: first press opens it, later presses hide or show it
    hl.bind(mod .. " + A", hl.dsp.exec_cmd(opts.council))

    -- Lock (command from the platform layer)
    hl.bind(mod .. " + SHIFT + X", hl.dsp.exec_cmd(opts.lock))

    -- Leave the prototype
    hl.bind(mod .. " + SHIFT + Q", hl.dsp.exit())
end

return M
