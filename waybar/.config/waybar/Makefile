all: theme.css scripts/avatar.so scripts/active-window.so scripts/active-window.json

scripts/%.so: scripts/%.c scripts/waybar-cffi.h
	$(CC) -std=c11 -Wall -Wextra -fPIC -shared -Wl,-z,defs -o $@ $< \
	    $(shell pkg-config --cflags --libs gtk+-3.0 gio-unix-2.0 json-glib-1.0)

scripts/active-window.json: Makefile
	printf '{"cffi/avatar":{"module_path":"%s/scripts/avatar.so"},"cffi/active-window":{"module_path":"%s/scripts/active-window.so"}}\n' "$(CURDIR)" "$(CURDIR)" > $@

.PHONY: theme.css
theme.css:
	ln -sfn "$${XDG_STATE_HOME:-$$HOME/.local/state}/theme/current/waybar/colors.css" $@

.PHONY: preview
preview: all
	@set -eu; config=$$(mktemp); trap 'rm -f "$$config"' EXIT; \
	sed -e '/^    "tray",/d' -e 's|~/.config/waybar/scripts/active-window.json|$(CURDIR)/scripts/active-window.json|' config.jsonc > "$$config"; \
	waybar -c "$$config" -s "$(CURDIR)/style.css"
