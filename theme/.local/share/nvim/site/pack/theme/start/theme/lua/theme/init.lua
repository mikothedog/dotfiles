local M = {}

function M.apply()
  local state = vim.env.XDG_STATE_HOME
  if not state or state == "" then
    state = vim.env.HOME .. "/.local/state"
  end
  local path = state .. "/theme/current/nvim/colors.lua"
  local file = io.open(path, "rb")
  if not file then
    return
  end
  local source = file:read("*a")
  file:close()
  if not source then
    return
  end

  -- Read fresh bytes across swaps, bypassing lazy.nvim's loadfile cache.
  local chunk, load_error = load(source, "@" .. path, "t", {})
  local ok, colors = false, load_error
  if chunk then
    ok, colors = pcall(chunk)
  end
  if not ok or type(colors) ~= "table" then
    vim.notify("Cannot load theme highlights: " .. tostring(colors), vim.log.levels.WARN)
    return
  end
  for name, highlight in pairs(colors) do
    vim.api.nvim_set_hl(0, name, highlight)
  end
end

return M
