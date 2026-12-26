if vim.g.loaded_theme_runtime then
  return
end

-- lazy.nvim resets packpath, but keeps this site directory on runtimepath.
local site = vim.fn.stdpath("data") .. "/site"
if not vim.tbl_contains(vim.opt.packpath:get(), site) then
  vim.opt.packpath:prepend(site)
end
vim.cmd.packadd("theme")
