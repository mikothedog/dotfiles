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
