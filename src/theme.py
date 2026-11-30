"""Colors and font. Follows the Omarchy theme when there is one."""

import os
import subprocess
import tomllib
from string import Template

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

STYLESHEET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "style.css")
OMARCHY_THEME_DIR = os.path.expanduser("~/.local/state/omarchy/current")
FONTCONFIG_FILE = os.path.expanduser("~/.config/fontconfig/fonts.conf")

# Tokyo Night, used when there is no Omarchy theme.
DEFAULT_COLORS = {
    "mode": "dark",
    "accent": "#7aa2f7",
    "background": "#1a1b26",
    "lighter_background": "#24283b",
    "selection": "#33467c",
    "muted": "#444b6a",
    "foreground": "#a9b1d6",
    "dark_foreground": "#565f89",
    "red": "#f7768e",
    "green": "#9ece6a",
    "yellow": "#e0af68",
}


class Theme:
    """Loads style.css with the current colors and reloads it when the theme changes."""

    def __init__(self):
        with open(STYLESHEET) as file:
            self._template = Template(file.read())

        self._provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self._provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self._reload_id = 0
        self._monitors = [
            monitor
            for monitor in (self._watch(OMARCHY_THEME_DIR, directory=True),
                            self._watch(FONTCONFIG_FILE))
            if monitor
        ]
        self.apply()

    def apply(self):
        colors = load_colors()
        if colors["mode"] == "light":
            scheme = Adw.ColorScheme.FORCE_LIGHT
        else:
            scheme = Adw.ColorScheme.FORCE_DARK
        Adw.StyleManager.get_default().set_color_scheme(scheme)
        self._provider.load_from_string(
            self._template.safe_substitute(colors, font=monospace_font())
        )

    def _watch(self, path, directory=False):
        file = Gio.File.new_for_path(path)
        try:
            if directory:
                monitor = file.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            else:
                monitor = file.monitor_file(Gio.FileMonitorFlags.NONE, None)
        except GLib.Error:
            return None
        monitor.connect("changed", self._on_file_changed)
        return monitor

    def _on_file_changed(self, *_):
        # Switching themes touches many files, so wait until it settles.
        if self._reload_id:
            GLib.source_remove(self._reload_id)
        self._reload_id = GLib.timeout_add(400, self._reload)

    def _reload(self):
        self._reload_id = 0
        self.apply()
        return GLib.SOURCE_REMOVE


def load_colors():
    colors = dict(DEFAULT_COLORS)
    try:
        with open(os.path.join(OMARCHY_THEME_DIR, "theme", "colors.toml"), "rb") as file:
            theme = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError):
        return colors
    colors.update({name: value for name, value in theme.items() if isinstance(value, str)})
    return colors


def monospace_font():
    try:
        result = subprocess.run(["fc-match", "monospace", "-f", "%{family}"],
                                capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return "monospace"
    family = result.stdout.split(",")[0].strip().replace('"', "")
    return family or "monospace"
