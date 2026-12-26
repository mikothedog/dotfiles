all: theme.css scripts/active-window.so scripts/active-window.json

scripts/active-window.so: scripts/active-window.c
	$(CC) -std=c11 -Wall -Wextra -fPIC -shared -Wl,-z,defs -o $@ $< \
	    $(shell pkg-config --cflags --libs gtk+-3.0 gio-unix-2.0 json-glib-1.0)

scripts/active-window.json: Makefile
	printf '{"cffi/active-window":{"module_path":"%s/scripts/active-window.so"}}\n' "$(CURDIR)" > $@

.PHONY: theme.css
theme.css:
	ln -sfn "$${XDG_STATE_HOME:-$$HOME/.local/state}/theme/current/waybar/colors.css" $@
