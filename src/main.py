#!/usr/bin/env python3
"""Downloader: a small desktop app for downloading videos and music with yt-dlp."""

import shutil
import signal
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib

from download import CACHE_DIR
from theme import Theme
from window import Window

APP_ID = "io.github.javlonbekrasulov.Downloader"


def add_signal_handler(signum, callback):
    try:
        gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix
        GLibUnix.signal_add(GLib.PRIORITY_HIGH, signum, callback)
    except (ImportError, ValueError):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, signum, callback)  # GLib < 2.80


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.theme = None

    def do_startup(self):
        Adw.Application.do_startup(self)

        # Only one instance runs at a time, so anything left here is from a crash.
        shutil.rmtree(CACHE_DIR, ignore_errors=True)

        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            add_signal_handler(signum, self._on_signal)

        self.theme = Theme()

    def do_activate(self):
        window = self.props.active_window or Window(self)
        window.present()

    def _on_signal(self):
        if self.props.active_window:
            self.props.active_window.cancel_all()
        GLib.timeout_add(300, self.quit)  # give yt-dlp a moment to clean up
        return GLib.SOURCE_REMOVE


if __name__ == "__main__":
    sys.exit(Application().run(sys.argv))
