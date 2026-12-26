if vim.g.loaded_theme_runtime then
  return
end
vim.g.loaded_theme_runtime = true

local theme = require("theme")
local group = vim.api.nvim_create_augroup("MikoTheme", { clear = true })
vim.api.nvim_create_autocmd({ "VimEnter", "ColorScheme" }, {
  group = group,
  callback = theme.apply,
})
vim.api.nvim_create_autocmd("User", {
  group = group,
  pattern = "ThemeReload",
  callback = theme.apply,
})
if vim.v.vim_did_enter == 1 then
  theme.apply()
end

-- Publish a dedicated IPC socket for this participating editor.
local uv = vim.uv
local uid = uv.getuid()
local runtime = vim.env.XDG_RUNTIME_DIR
if not runtime or runtime == "" then
  runtime = "/run/user/" .. uid
end
local directory = runtime .. "/miko-theme-nvim"
uv.fs_mkdir(directory, 448) -- 0700
local info = uv.fs_lstat(directory)
if info and info.type == "directory" and info.uid == uid and info.mode % 512 == 448 then
  local socket = ("%s/%d.sock"):format(directory, uv.os_getpid())
  -- Live reload is optional when socket creation is restricted or the path is too long.
  pcall(vim.fn.serverstart, socket)
end
