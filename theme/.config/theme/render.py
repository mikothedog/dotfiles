"""Render and publish theme state under the Bash CLI's inherited lock."""

import ctypes
from contextlib import ExitStack, contextmanager
from decimal import Decimal, ROUND_HALF_UP
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib


NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
RESERVED = {"build", "check", "current", "delete", "help", "list", "reload", "toggle", "mode"}
KEY = r"[a-zA-Z_][a-zA-Z_0-9]*(?:\.(?:[a-zA-Z_][a-zA-Z_0-9]*|[0-9]+))+"
TOKEN = re.compile(
    r"{{\s*(" + KEY + r")\s*(?:\|\s*([a-z_]+)(?:\(([0-9.]+)\))?)?\s*}}"
)
OPTIONAL_LINE = re.compile(r"^([ \t]*){{\?\s+(" + KEY + r")\s*}}([^\n]*)(\n|$)", re.M)
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
STAGE = ".theme-build"
INVENTORY = ".managed-palettes"
STAGE_OWNER = b"theme-render-v1 workspace\n"
UID = os.getuid()
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class ThemeError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ThemeError(message)


def safe_name(name):
    require(isinstance(name, str) and NAME.fullmatch(name) and name not in RESERVED,
            f"Invalid palette name: {name!r}")
    return name


def marker(name):
    return f"theme-render-v1 {name}\n".encode()


def source_files(root, suffix, recursive=False):
    require(root.is_dir() and not root.is_symlink(), f"Invalid source directory: {root}")
    for entry in sorted(root.iterdir()):
        require(not entry.is_symlink(), f"Symlinked source: {entry}")
        if entry.is_dir() and recursive:
            yield from source_files(entry, suffix, recursive)
        elif entry.name.endswith(suffix):
            require(entry.is_file(), f"Invalid source: {entry}")
            yield entry


def palette(path):
    data = tomllib.loads(path.read_text())
    meta = data.pop("meta", None)
    require(isinstance(meta, dict) and meta.keys() <= {"name", "mode", "toggle"},
            f"Invalid metadata: {path}")
    name = safe_name(meta.get("name"))
    require(name == path.stem, f"Palette name must match filename: {path}")
    require(meta.get("mode") in ("dark", "light"), f"Invalid mode: {path}")
    if "toggle" in meta:
        require(safe_name(meta["toggle"]) != name, f"Self-paired palette: {name}")

    values = {}
    for table, fields in data.items():
        require(isinstance(fields, dict), f"Expected a color table: {table}")
        for key, value in fields.items():
            if table == "ansi" and key in ("normal", "bright"):
                require(isinstance(value, list) and len(value) == 8,
                        f"Expected eight colors in ansi.{key}")
                values.update({f"ansi.{key}.{i}": color for i, color in enumerate(value)})
            else:
                require(table != "ansi", f"Unexpected ANSI field: {key}")
                values[f"{table}.{key}"] = value

    resolved = {}

    def resolve(key, chain=()):
        if key in resolved:
            return resolved[key]
        require(key in values, f"Missing palette key: {key}")
        require(key not in chain, f"Color alias cycle: {' -> '.join((*chain, key))}")
        value = values[key]
        require(re.fullmatch(KEY, key) and isinstance(value, str), f"Invalid color: {key}")
        if value.startswith("@"):
            value = resolve(value[1:], (*chain, key))
        require(COLOR.fullmatch(value), f"Invalid color at {key}: {value!r}")
        resolved[key] = value.upper()
        return resolved[key]

    required = (
        "ui.background ui.surface ui.surface_raised ui.border ui.fg ui.fg_secondary "
        "ui.muted ui.accent ui.accent_bright ui.selection ui.selection_fg ui.cursor "
        "status.success status.warning status.error status.info"
    ).split()
    for key in (*required, *(f"ansi.{group}.{i}" for group in ("normal", "bright")
                             for i in range(8)), *values):
        resolve(key)
    return meta, resolved


def render(template, colors):
    def replace(match):
        key, helper, alpha_text = match.groups()
        require(key in colors, f"Missing palette key: {key}")
        color = colors[key]
        raw = color[1:]
        channels = ", ".join(str(int(raw[i:i + 2], 16)) for i in (0, 2, 4))
        plain = {
            None: color, "hex": color, "hex_no_hash": raw,
            "rgb": f"rgb({channels})", "hypr_rgb": f"rgb({raw})",
        }
        if helper in plain:
            require(alpha_text is None, f"Unexpected argument to {helper}")
            return plain[helper]
        require(helper in ("rgba", "hex_alpha", "hypr_rgba", "argb"),
                f"Unknown template helper: {helper}")
        require(alpha_text and re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", alpha_text),
                f"Expected decimal alpha for {helper}")
        alpha = Decimal(alpha_text)
        require(0 <= alpha <= 1, f"Alpha outside 0–1: {alpha_text}")
        byte = int((255 * alpha).to_integral_value(rounding=ROUND_HALF_UP))
        return {
            "rgba": f"rgba({channels}, {format(alpha.normalize(), 'f')})",
            "hex_alpha": f"{color}{byte:02X}",
            "hypr_rgba": f"rgba({raw}{byte:02X})",
            "argb": f"0x{byte:02X}{raw}",
        }[helper]

    template = OPTIONAL_LINE.sub(
        lambda match: match[1] + match[3] + match[4] if match[2] in colors else "", template
    )
    result = TOKEN.sub(replace, template)
    require("{{" not in result and "}}" not in result, "Unresolved template token")
    return result.encode()


def compose_starship(source, fragment):
    parsed = tomllib.loads(source)
    old_palette = parsed.get("palettes", {}).get("waybar")
    if old_palette is not None:
        header = r"(?m)^\[palettes\.waybar\][ \t]*(?:#[^\n]*)?\n"
        matches = list(re.finditer(header, source))
        require(len(matches) == 1, "Unsupported Starship waybar palette table")
        start = matches[0].start()
        next_table = re.search(r"(?m)^[ \t]*\[", source[matches[0].end():])
        end = matches[0].end() + next_table.start() if next_table else len(source)
        source = source[:start] + source[end:]
        del parsed["palettes"]["waybar"]
        if not parsed["palettes"]:
            del parsed["palettes"]
        require(tomllib.loads(source) == parsed, "Removing the Starship palette changed prompt settings")
    if "palette" not in parsed:
        source = 'palette = "waybar"\n' + source
        parsed["palette"] = "waybar"
    require(parsed["palette"] == "waybar", "Expected Starship palette selector 'waybar'")
    generated = tomllib.loads(fragment.decode())
    require(generated.keys() == {"palettes"} and generated["palettes"].keys() == {"waybar"},
            "Expected exactly one generated Starship waybar palette")
    parsed.setdefault("palettes", {})["waybar"] = generated["palettes"]["waybar"]
    combined = source.rstrip() + "\n\n" + fragment.decode()
    require(tomllib.loads(combined) == parsed, "Generated Starship config changed prompt settings")
    return combined.encode()


def validate_native(path, data):
    if path.suffix == ".toml":
        tomllib.loads(data.decode())
    elif path.suffix == ".json":
        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                require(key not in result, f"Duplicate JSON key: {key}")
                result[key] = value
            return result

        def invalid_constant(value):
            raise ThemeError(f"Invalid JSON constant: {value}")

        json.loads(data, object_pairs_hook=unique_pairs, parse_constant=invalid_constant)
    elif path.suffix == ".lua" and (luac := shutil.which("luac")):
        result = subprocess.run([luac, "-p", "-"], input=data, capture_output=True, timeout=5)
        require(result.returncode == 0, result.stderr.decode(errors="replace").strip())


def compose_fastfetch(source, colors):
    # The native config is also the dark fallback. Replace just its label colors.
    roles = {
        "#C4A7E7": "iris", "#E0DEF4": "text", "#9CCFD8": "foam", "#6E6A86": "muted",
        "#EB6F92": "love", "#F6C177": "gold", "#EA9A97": "rose", "#3E8FB0": "pine",
        "#908CAA": "subtle",
    }
    return re.sub(r"#[0-9a-fA-F]{6}\b", lambda match: colors.get(
        f"fastfetch.{roles.get(match[0].upper())}", match[0]), source).encode()


def render_all(config):
    palettes = {}
    for path in source_files(config / "palettes", ".toml"):
        try:
            meta, colors = palette(path)
            palettes[meta["name"]] = (meta, colors)
        except (ThemeError, ValueError) as error:
            raise ThemeError(f"{path.name}: {error}") from error
    require(palettes, "No palette sources found")
    for name, (meta, _) in palettes.items():
        if partner := meta.get("toggle"):
            require(partner in palettes and palettes[partner][0].get("toggle") == name,
                    f"Nonreciprocal toggle partner for {name}: {partner}")

    template_dir = config / "templates"
    composition = Path("starship/starship.toml")
    fastfetch_output = Path("fastfetch/config.json")
    composed = (composition, fastfetch_output)
    templates = {}
    for path in source_files(template_dir, ".tmpl", recursive=True):
        output = path.relative_to(template_dir).with_suffix("")
        require(all(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", part)
                    for part in output.parts), f"Unsafe output path: {output}")
        require(output.parts[0] not in {"mode", "toggle"} and output not in composed,
                f"Reserved output path: {output}")
        require(output not in templates and not any(
            old in output.parents or output in old.parents for old in (*templates, *composed)),
            f"Conflicting output path: {output}")
        templates[output] = path.read_text()
    require(templates, "No templates found")
    base = config.parent / "starship/starship.toml"
    starship = base.read_text() if base.exists() or base.is_symlink() else None
    base = config.parent / "fastfetch/config.jsonc"
    fastfetch = base.read_text() if base.exists() or base.is_symlink() else None
    fragment = Path("starship/palette.toml")
    builds = {}
    for name, (meta, colors) in sorted(palettes.items()):
        outputs = {
            Path(".theme-managed"): marker(name),
            Path("mode"): (meta["mode"] + "\n").encode(),
            Path("toggle"): (meta.get("toggle", "") + "\n").encode(),
        }
        for path, template in templates.items():
            try:
                data = render(template, colors)
                validate_native(path, data)
                outputs[path] = data
            except (ThemeError, ValueError) as error:
                raise ThemeError(f"{name}/{path}: {error}") from error
        if starship is not None and fragment in outputs:
            outputs[composition] = compose_starship(starship, outputs[fragment])
        if fastfetch is not None:
            outputs[fastfetch_output] = compose_fastfetch(fastfetch, colors)
            validate_native(fastfetch_output, outputs[fastfetch_output])
        builds[name] = outputs
    return builds


def identity(info):
    return [info.st_dev, info.st_ino] if info is not None else None


def mount_id(fd):
    with open(f"/proc/self/fdinfo/{fd}") as info:
        return next(line for line in info if line.startswith("mnt_id:")).split()[1]


class State:
    def __init__(self, fd):
        self.fd = fd
        self.mount = mount_id(fd)

    @staticmethod
    def stat(parent, name):
        try:
            return os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return None

    def check_entry(self, info, label, kind, mode):
        require(info is not None and kind(info.st_mode) and info.st_uid == UID
                and stat.S_IMODE(info.st_mode) == mode, f"Unsafe state entry: {label}")
        if kind is stat.S_ISREG:
            require(info.st_nlink == 1, f"Hard-linked state file: {label}")

    def check_open(self, fd, info, label):
        require(identity(os.fstat(fd)) == identity(info) and mount_id(fd) == self.mount,
                f"Changed state entry or mount crossing: {label}")

    @contextmanager
    def directory(self, parent, name):
        info = self.stat(parent, name)
        self.check_entry(info, name, stat.S_ISDIR, 0o700)
        fd = os.open(name, DIRECTORY, dir_fd=parent)
        try:
            self.check_open(fd, info, name)
            yield fd
        finally:
            os.close(fd)

    def read(self, parent, name):
        info = self.stat(parent, name)
        self.check_entry(info, name, stat.S_ISREG, 0o600)
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            self.check_open(fd, info, name)
            return stream.read()

    @staticmethod
    def write(parent, name, data):
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=parent)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())

    def inventory(self):
        if self.stat(self.fd, INVENTORY) is None:
            return set()
        raw = self.read(self.fd, INVENTORY).decode("ascii")
        names = raw.splitlines()
        require(names and names == sorted(set(names)) and raw == "\n".join(names) + "\n",
                "Malformed managed palette inventory")
        return {safe_name(name) for name in names}

    def owned(self, parent, entry, name):
        with self.directory(parent, entry) as fd:
            require(self.read(fd, ".theme-managed") == marker(name),
                    f"Wrong ownership marker: {name}")
            return identity(os.fstat(fd))

    def active(self, inventory):
        info = self.stat(self.fd, "current")
        if info is None:
            return None
        require(stat.S_ISLNK(info.st_mode) and info.st_uid == UID, "Unsafe current selection")
        active = safe_name(os.readlink("current", dir_fd=self.fd))
        require(active in inventory, f"Broken current selection: {active}")
        self.owned(self.fd, active, active)
        return active

    def tree(self, fd, prefix=Path()):
        outputs = {}
        for name in os.listdir(fd):
            path = prefix / name
            if stat.S_ISDIR(self.stat(fd, name).st_mode):
                with self.directory(fd, name) as subdir:
                    outputs.update(self.tree(subdir, path))
            else:
                outputs[path] = self.read(fd, name)
        return outputs

    def remove_tree(self, parent, name):
        # The caller establishes workspace ownership and verifies identity before cleanup.
        with self.directory(parent, name) as fd:
            for entry in os.listdir(fd):
                if stat.S_ISDIR(self.stat(fd, entry).st_mode):
                    self.remove_tree(fd, entry)
                else:
                    self.read(fd, entry)
                    os.unlink(entry, dir_fd=fd)
            os.fsync(fd)
        os.rmdir(name, dir_fd=parent)
        os.fsync(parent)

    def write_tree(self, fd, outputs):
        for path, data in outputs.items():
            parent = fd
            with ExitStack() as directories:
                for name in path.parts[:-1]:
                    if self.stat(parent, name) is None:
                        os.mkdir(name, 0o700, dir_fd=parent)
                        os.fsync(parent)
                    parent = directories.enter_context(self.directory(parent, name))
                self.write(parent, path.name, data)
                os.fsync(parent)
        require(self.tree(fd) == outputs, "Staged output differs from rendered bytes")


def rename_function():
    renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    require(renameat2 is not None, "libc renameat2 is unavailable")
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int

    def rename(source_fd, source, target_fd, target, exchange=False):
        flag = 2 if exchange else 1  # RENAME_EXCHANGE or RENAME_NOREPLACE
        if renameat2(source_fd, os.fsencode(source), target_fd, os.fsencode(target), flag) != 0:
            error = ctypes.get_errno()
            raise OSError(error, f"renameat2: {os.strerror(error)}", f"{source} -> {target}")
        os.fsync(source_fd)
        if source_fd != target_fd:
            os.fsync(target_fd)

    return rename


def transaction_id(value, optional=False):
    require((optional and value is None) or (isinstance(value, list) and len(value) == 2
            and all(type(part) is int and part > 0 for part in value)),
            "Invalid transaction identity")


def recover(state):
    """The inode of the installed inventory determines whether publication committed."""
    root = state.fd
    if state.stat(root, STAGE) is None:
        return False
    with state.directory(root, STAGE) as stage:
        entries = set(os.listdir(stage))
        if entries:
            owner = state.read(stage, ".owner")
            require(owner == STAGE_OWNER or (entries == {".owner"} and owner == b""),
                    "Unknown build workspace")
        if "transaction.json" in entries:
            tx = json.loads(state.read(stage, "transaction.json"))
            old_inventory = tx["old_inventory"]
            new_inventory = tx["new_inventory"]
            transaction_id(old_inventory, optional=True)
            transaction_id(new_inventory)
            rows = tx["replace"]
            retired = tx["retire"]
            require(isinstance(rows, dict) and isinstance(retired, dict)
                    and not rows.keys() & retired.keys(), "Malformed build transaction")
            for name, (old, new) in rows.items():
                safe_name(name)
                transaction_id(old, optional=True)
                transaction_id(new)
            for name, old in retired.items():
                safe_name(name)
                transaction_id(old)

            require(entries <= {".owner", "transaction.json", ".inventory", *rows, *retired},
                    "Unexpected entry in build workspace")
            installed = identity(state.stat(root, INVENTORY))
            require(installed in (old_inventory, new_inventory), "Ambiguous inventory identity")
            inventory = state.inventory()
            committed = installed == new_inventory
            rename = rename_function()

            # Validate all pairs before moving anything. A rollback can itself be interrupted.
            rollback = []
            for name, (old, new) in rows.items():
                live = identity(state.stat(root, name))
                staged = identity(state.stat(stage, name))
                if committed:
                    require(live == new and staged in (None, old),
                            f"Ambiguous committed palette: {name}")
                    require(name in inventory, f"Missing committed palette: {name}")
                    state.owned(root, name, name)
                elif live == new and staged == old:
                    state.owned(root, name, name)
                    if old is not None:
                        state.owned(stage, name, name)
                    rollback.append((name, old))
                else:
                    require(live == old and staged in (None, new),
                            f"Ambiguous interrupted palette: {name}")
                    if old is not None:
                        state.owned(root, name, name)
                if not committed:
                    require((old is not None) == (name in inventory),
                            f"Invalid rollback inventory: {name}")

            to_retire = []
            for name, old in retired.items():
                live = identity(state.stat(root, name))
                staged = identity(state.stat(stage, name))
                if committed:
                    require(name not in inventory and (live, staged) in
                            ((old, None), (None, old), (None, None)),
                            f"Ambiguous obsolete palette: {name}")
                    if live is not None:
                        state.owned(root, name, name)
                        to_retire.append(name)
                else:
                    require(name in inventory and live == old and staged is None,
                            f"Ambiguous obsolete palette: {name}")
                    state.owned(root, name, name)

            for name, old in reversed(rollback):
                if old is None:
                    rename(root, name, stage, name)
                else:
                    rename(stage, name, root, name, exchange=True)
            for name in to_retire:
                rename(root, name, stage, name)

        # Keep the journal until old directories are gone. Partially removed trees
        # are still identified by their recorded inode on the next recovery.
        for entry in sorted(set(os.listdir(stage)) - {".owner", "transaction.json"}):
            if stat.S_ISDIR(state.stat(stage, entry).st_mode):
                state.remove_tree(stage, entry)
            else:
                state.read(stage, entry)
                os.unlink(entry, dir_fd=stage)
        for entry in ("transaction.json", ".owner"):
            if state.stat(stage, entry) is not None:
                os.unlink(entry, dir_fd=stage)
                os.fsync(stage)
    os.rmdir(STAGE, dir_fd=root)
    os.fsync(root)
    return True


def build(state, config):
    root = state.fd
    recovering = recover(state)
    for entry in os.listdir(root):
        if re.fullmatch(r"\.switch-[0-9]+-[0-9]+-[0-9]+", entry):
            info = state.stat(root, entry)
            if stat.S_ISLNK(info.st_mode) and info.st_uid == UID:
                safe_name(os.readlink(entry, dir_fd=root))
                os.unlink(entry, dir_fd=root)
                os.fsync(root)
    previous = state.inventory()
    active = state.active(previous)
    rendered = render_all(config)
    require(active is None or active in rendered,
            f"Active palette {active} has no source. Switch to a surviving built palette first")

    old_ids = {name: state.owned(root, name, name) for name in sorted(previous)}
    for name in rendered.keys() - previous:
        require(state.stat(root, name) is None, f"Unmanaged palette path: {name}")
    changed = {}
    for name, outputs in rendered.items():
        if name in previous:
            with state.directory(root, name) as fd:
                if state.tree(fd) == outputs:
                    continue
        changed[name] = outputs
    obsolete = {name: old_ids[name] for name in sorted(previous - rendered.keys())}
    for name in obsolete:
        with state.directory(root, name) as fd:
            state.tree(fd)
    if not changed and not obsolete:
        return recovering and active is not None, f"Up to date: {', '.join(rendered)}"

    rename = rename_function()
    os.mkdir(STAGE, 0o700, dir_fd=root)
    os.fsync(root)
    try:
        with state.directory(root, STAGE) as stage:
            state.write(stage, ".owner", STAGE_OWNER)
            os.fsync(stage)
            os.mkdir(".probe-a", 0o700, dir_fd=stage)
            os.mkdir(".probe-b", 0o700, dir_fd=stage)
            rename(stage, ".probe-a", stage, ".probe-b", exchange=True)
            os.rmdir(".probe-a", dir_fd=stage)
            os.rmdir(".probe-b", dir_fd=stage)
            tx = {"replace": {}, "retire": obsolete,
                  "old_inventory": identity(state.stat(root, INVENTORY))}
            for name in sorted(changed, key=lambda name: (name == active, name)):
                os.mkdir(name, 0o700, dir_fd=stage)
                with state.directory(stage, name) as fd:
                    state.write_tree(fd, changed[name])
                    tx["replace"][name] = [old_ids.get(name), identity(os.fstat(fd))]
            data = ("\n".join(sorted(rendered)) + "\n").encode()
            state.write(stage, ".inventory", data)
            tx["new_inventory"] = identity(state.stat(stage, ".inventory"))
            state.write(stage, ".journal", json.dumps(tx).encode())
            rename(stage, ".journal", stage, "transaction.json")
            for name, (old, _) in tx["replace"].items():
                rename(stage, name, root, name, exchange=old is not None)
            # Commit only after both sides of every swap are durable.
            os.replace(".inventory", INVENTORY, src_dir_fd=stage, dst_dir_fd=root)
            os.fsync(root)
            os.fsync(stage)
    except (OSError, ThemeError, KeyboardInterrupt):
        recover(state)
        raise
    recover(state)
    return active is not None and (active in changed or recovering), f"Built: {', '.join(rendered)}"


def replace_source(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def without_toggle(data, name):
    expected = tomllib.loads(data.decode())
    del expected["meta"]["toggle"]
    # Preserve the rest of the source, including comments and color formatting.
    for match in re.finditer(rb"""(?m)^[ \t]*(?:toggle|"toggle"|'toggle')[ \t]*=.*\n?""", data):
        candidate = data[:match.start()] + data[match.end():]
        try:
            if tomllib.loads(candidate.decode()) == expected:
                return candidate
        except ValueError:
            continue
    raise ThemeError(f"Cannot edit toggle setting in {name}. Remove the pairing first")


def delete(state, config, name):
    safe_name(name)
    recovering = recover(state)
    inventory = state.inventory()
    active = state.active(inventory)
    require(active != name,
            f"{name} is active. Select another palette first")
    paths = {path.stem: path for path in source_files(config / "palettes", ".toml")}
    require(name in paths or name in inventory, f"Unknown palette: {name}")
    require(name in inventory or state.stat(state.fd, name) is None,
            f"Unmanaged palette path: {name}")
    require(paths.keys() - {name}, "Cannot delete the last palette")

    # A surviving palette must no longer refer to the deleted toggle partner.
    edits = []
    for other, path in paths.items():
        data = path.read_bytes()
        mode = stat.S_IMODE(path.stat().st_mode)
        if other == name:
            edits.append((path, data, mode, None))
            continue
        metadata = tomllib.loads(data.decode()).get("meta", {})
        if metadata.get("toggle") == name:
            edits.append((path, data, mode, without_toggle(data, other)))

    original_inventory = identity(state.stat(state.fd, INVENTORY))
    applied = []
    try:
        for path, data, mode, replacement in edits:
            if replacement is None:
                path.unlink()
            else:
                replace_source(path, replacement, mode)
            applied.append((path, data, mode))
        reload, _ = build(state, config)
    except (OSError, ValueError, KeyError, TypeError, ThemeError,
            KeyboardInterrupt, subprocess.TimeoutExpired):
        # Build recovery uses the inventory inode as its commit marker.
        if identity(state.stat(state.fd, INVENTORY)) == original_inventory:
            for path, data, mode in reversed(applied):
                replace_source(path, data, mode)
        raise
    return reload or (recovering and active is not None), f"Deleted: {name}"


def check(state, config):
    require(state.stat(state.fd, STAGE) is None, "Interrupted build. Run theme build")
    inventory = state.inventory()
    active = state.active(inventory)
    rendered = render_all(config)
    require(inventory == rendered.keys(), "Stale inventory. Run theme build")
    for name, outputs in rendered.items():
        state.owned(state.fd, name, name)
        with state.directory(state.fd, name) as fd:
            actual = state.tree(fd)
        differences = sorted(path for path in actual.keys() | outputs.keys()
                             if actual.get(path) != outputs.get(path))
        if differences:
            raise ThemeError(f"{name}: stale output {differences[0]}. Run theme build")
        print(f"{name}: OK ({len(outputs) - 3} generated files)")
    print(f"Current: {active or 'none (initial selection pending)'}")


def main():
    require(len(sys.argv) >= 4, "Run through the theme CLI")
    command, config, root, *args = sys.argv[1:]
    require((command in ("build", "check") and not args) or
            (command == "delete" and len(args) == 1), "Run through the theme CLI")
    fd = os.open(root, DIRECTORY)
    try:
        state = State(fd)
        state.check_entry(os.fstat(fd), root, stat.S_ISDIR, 0o700)
        info = state.stat(fd, "switch.lock")
        state.check_entry(info, "switch.lock", stat.S_ISREG, 0o600)
        state.check_open(9, info, "switch.lock")
        with open("/proc/self/fdinfo/9") as lock:
            expected = "READ" if command == "check" else "WRITE"
            require(any(re.match(r"lock:\s+\d+: FLOCK\s+ADVISORY\s+" + expected + r"\s", line)
                        for line in lock), "Missing inherited theme lock")
        if command != "check":
            reload, message = (delete(state, Path(config), args[0]) if args
                               else build(state, Path(config)))
            print("reload" if reload else "quiet")
            print(message)
        else:
            check(state, Path(config))
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, ThemeError, subprocess.TimeoutExpired) as error:
        sys.exit(f"theme: {error}")
