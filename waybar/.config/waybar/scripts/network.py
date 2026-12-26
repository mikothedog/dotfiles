"""Report the default network connection and transmit throughput to Waybar."""

from html import escape
import json
import unicodedata
import os
from pathlib import Path
import re
import select
import shutil
import socket
import subprocess
import sys
import time


NET = Path("/sys/class/net")
IWD = "net.connman.iwd"
PROBES = ("1.1.1.1", "2606:4700:4700::1111")


def output(args):
    result = subprocess.run(args, capture_output=True, text=True, errors="replace",
                            timeout=1, check=True, env={**os.environ, "LC_ALL": "C"})
    return result.stdout


def read_json(*args):
    try:
        return json.loads(output(args))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def default_route():
    # These are kernel route lookups. They do not contact the destination.
    for probe in PROBES:
        matches = read_json("ip", "-j", "route", "get", "fibmatch", probe)
        if not matches or matches[0].get("dst") != "default":
            continue
        routes = read_json("ip", "-j", "route", "get", probe)
        if not routes:
            continue
        route = routes[0]
        iface = route.get("dev")
        if not iface or not route.get("prefsrc", route.get("src")):
            continue
        try:
            if (NET / iface / "carrier").read_text().strip() == "0":
                continue
        except OSError:
            pass
        return route
    return None


def bus_call(path, interface, method):
    result = read_json("busctl", "--system", "--auto-start=no", "--json=short",
                       "call", IWD, path, interface, method)
    return result["data"][0] if result and result.get("data") else {}


def property_value(properties, key):
    return properties.get(key, {}).get("data")


def iwd_link(iface):
    objects = bus_call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")
    for path, interfaces in objects.items():
        if property_value(interfaces.get(IWD + ".Device", {}), "Name") != iface:
            continue
        station = interfaces.get(IWD + ".Station", {})
        network_path = property_value(station, "ConnectedNetwork")
        network = objects.get(network_path, {}).get(IWD + ".Network", {})
        ssid = property_value(network, "Name")
        if not ssid:
            return None, None, None
        diagnostics = bus_call(path, IWD + ".StationDiagnostic", "GetDiagnostics")
        return (ssid, property_value(diagnostics, "ConnectedBss"),
                property_value(diagnostics, "RSSI"))
    return None, None, None


def wireless_link(iface):
    ssid, bssid, rssi = iwd_link(iface)
    # iw is optional and also works when a different Wi-Fi manager is in use.
    if (ssid is None or bssid is None or rssi is None) and shutil.which("iw"):
        try:
            info = output(("iw", "dev", iface, "link"))
        except (OSError, subprocess.SubprocessError):
            info = ""
        connected = re.search(r"^Connected to ([0-9a-f:]+)", info, re.MULTILINE)
        if connected:
            name = re.search(r"^\s*SSID: ([^\r\n]*)", info, re.MULTILINE)
            signal = re.search(r"^\s*signal: (-?\d+) dBm", info, re.MULTILINE)
            ssid = ssid or (name[1] if name else None)
            bssid = bssid or connected[1]
            if rssi is None and signal:
                rssi = int(signal[1])
    if rssi is None:
        try:
            for line in Path("/proc/net/wireless").read_text().splitlines()[2:]:
                device, _, values = line.partition(":")
                if device.strip() == iface:
                    rssi = float(values.split()[2].rstrip("."))
                    break
        except (OSError, ValueError, IndexError):
            pass
    # Map -100 dBm through -50 dBm onto the 0–100 display range.
    percent = round(max(0, min(100, 2 * (rssi + 100)))) if rssi is not None else None
    return ssid, bssid, percent


def rate_label(rate):
    if rate is None:
        return "—"
    for divisor, unit in ((10**9, "GB/S"), (10**6, "MB/S"), (10**3, "KB/S")):
        if rate >= divisor:
            return f"{rate / divisor:.1f} {unit}"
    return f"{rate:.0f} B/S"


class Throughput:
    def __init__(self):
        self.reset()

    def reset(self):
        self.link = self.count = self.at = self.rate = None

    def sample(self, iface):
        try:
            device = NET / iface
            key = (iface, int((device / "ifindex").read_text()))
            count = int((device / "statistics/tx_bytes").read_text())
        except (OSError, ValueError):
            self.reset()
            return None
        now = time.monotonic()
        if key != self.link or count < self.count:
            self.link, self.count, self.at, self.rate = key, count, now, None
        elif now - self.at >= 0.8:
            self.rate = (count - self.count) / (now - self.at)
            self.count, self.at = count, now
        return self.rate


def label_text(value):
    return "".join(" " if ord(char) < 32 or ord(char) == 127 else char for char in value)


def short_label(value, limit):
    # Allow for wide glyphs in non-Latin network names.
    cells = 0
    for index, char in enumerate(value):
        cells += 2 if unicodedata.east_asian_width(char) in ("F", "W", "A") else 1
        if cells > limit:
            return escape(value[:index - 1] + "…")
    return escape(value)


def snapshot(throughput, route, wifi):
    manager = ("Right-click toggles Wi-Fi through NetworkManager."
               if shutil.which("nmcli") else "Wi-Fi toggle requires NetworkManager.")
    if route is None:
        throughput.reset()
        return {"text": "󰤮 OFFLINE", "tooltip": "No usable default route\n" + manager,
                "class": "disconnected"}

    iface = route["dev"]
    name = short_label(label_text(iface.upper()), 8)
    speed = rate_label(throughput.sample(iface))
    fields = [f"Interface: {iface}", f"IP: {route.get('prefsrc', route.get('src'))}"]
    if route.get("gateway"):
        fields.append(f"Gateway: {route['gateway']}")
    if wifi is not None:
        ssid, bssid, strength = wifi
        label = label_text(ssid) if ssid else "WI-FI"
        shown_ssid = short_label(label, 11)
        signal = f"{strength}%" if strength is not None else "—"
        text = f" {shown_ssid} · {name}\n{signal} · UP: {speed}"
        if ssid:
            fields.append(f"SSID: {label}")
        if strength is not None:
            fields.append(f"Signal: {strength}%")
        if bssid:
            fields.append(f"BSSID: {bssid}")
        state = "wifi"
    else:
        text = f"󰈀 {name} · CONNECTED\nUP: {speed} · LAN"
        state = "wired"
    fields.append(manager)
    return {"text": text, "tooltip": escape("\n".join(fields)), "class": state}


def route_events():
    # RTMGRP_LINK, IPv4/IPv6 addresses and routes.
    groups = 1 | 0x10 | 0x40 | 0x100 | 0x400
    events = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, socket.NETLINK_ROUTE)
    events.bind((0, groups))
    events.setblocking(False)
    return events


def watch():
    throughput = Throughput()
    previous = route = wifi = None
    refresh = signal_refresh = 0
    try:
        events = route_events()
    except OSError:
        events = None
    while True:
        now = time.monotonic()
        if now >= refresh:
            route = default_route()
            refresh = now + (60 if events else 4)
            signal_refresh = 0
        if now >= signal_refresh:
            wifi = None
            if route and any((NET / route["dev"] / entry).exists()
                             for entry in ("phy80211", "wireless")):
                wifi = wireless_link(route["dev"])
            signal_refresh = now + 4
        card = snapshot(throughput, route, wifi)
        if card != previous:
            print(json.dumps(card), flush=True)
            previous = card
        wait = max(0, min(refresh, signal_refresh, now + 1) - time.monotonic())
        if select.select([events] if events else [], [], [], wait)[0]:
            try:
                for _ in range(128):
                    events.recv(65536)
            except BlockingIOError:
                pass
            except OSError:
                events.close()
                events = None
            refresh = 0


def open_settings():
    if shutil.which("nm-connection-editor"):
        os.execvp("nm-connection-editor", ["nm-connection-editor"])
    for app in ("nmtui", "impala"):
        if shutil.which(app):
            os.execvp("ghostty", ["ghostty", "+new-window", "-e", app])


def toggle_wifi():
    if shutil.which("nmcli") is None:
        return
    try:
        state = output(("nmcli", "--wait", "3", "-t", "-f", "WIFI", "general")).strip()
        if state in ("enabled", "disabled"):
            new_state = "off" if state == "enabled" else "on"
            subprocess.run(("nmcli", "--wait", "5", "radio", "wifi", new_state),
                           timeout=6, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Waybar Wi-Fi toggle: {error}", file=sys.stderr)


if __name__ == "__main__":
    try:
        {"watch": watch, "settings": open_settings, "toggle-wifi": toggle_wifi}[sys.argv[1]]()
    except BrokenPipeError:
        sys.exit(0)
