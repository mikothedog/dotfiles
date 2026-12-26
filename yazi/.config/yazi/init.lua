Status:children_add(function()
	local f = io.popen("df -kh . | awk 'NR==2 {printf \" %s FREE \", $4}'")
	if not f then
		return ""
	end
	local out = f:read("*a")
	f:close()
	return ui.Span(out):style(th.status.perm_type)
end, 1500, Status.RIGHT)
