-- Three dedicated workspaces ("planes"), each a scrolling ribbon.
-- Workspace ids stay numeric so binds and rules can refer to them; the
-- names are what bars and the medallion show.
local M = {}

M.planes = {
    { id = 1, name = "01 Software", realm = "RAIN (FLOW)" },
    { id = 2, name = "02 LLMs",     realm = "MAIZE (GROWTH)" },
    { id = 3, name = "03 Research", realm = "STONE (RECORD)" },
}

function M.setup()
    for _, p in ipairs(M.planes) do
        hl.workspace_rule({
            workspace    = tostring(p.id),
            default_name = p.name,
            persistent   = true,
            layout       = "scrolling",
        })
    end

    -- Send apps to their plane. Adjust the class patterns to what you run;
    -- `hyprctl clients` shows each window's class.
    hl.window_rule({ name = "plane-software", match = { class = "^(com\\.mitchellh\\.ghostty|nvim|lazygit)$" }, workspace = "1 silent" })
    hl.window_rule({ name = "plane-llms",     match = { class = "^(chaacux-agent|open-webui)$" },                  workspace = "2 silent" })
    hl.window_rule({ name = "plane-research", match = { class = "^(firefox|org\\.mozilla\\.firefox|zathura)$" },     workspace = "3 silent" })
end

function M.by_id(id)
    for _, p in ipairs(M.planes) do
        if p.id == id then return p end
    end
end

return M
