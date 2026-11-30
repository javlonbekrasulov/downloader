"""The main window, with one row per download."""

import os
import shutil
import subprocess

from gi.repository import Adw, Gdk, GLib, Gtk, Pango

from download import QUALITIES, Download, Options, media_folder, shorten_home


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Downloader",
                         default_width=720, default_height=560)
        self.rows = []

        # Link bar
        self.link_entry = Gtk.Entry(
            hexpand=True,
            placeholder_text="Paste a video link (or several, separated by spaces)",
        )
        self.link_entry.connect("activate", self._on_download)

        paste_button = Gtk.Button(icon_name="edit-paste-symbolic",
                                  tooltip_text="Paste from clipboard")
        paste_button.connect("clicked", self._on_paste)

        download_button = Gtk.Button(label="Download", css_classes=["suggested-action"])
        download_button.connect("clicked", self._on_download)

        # Options
        self.quality = Gtk.DropDown.new_from_strings(QUALITIES)
        self.audio_only = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.audio_only.connect("notify::active", self._on_audio_only_toggled)
        self.playlist = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.folder_label = Gtk.Label(hexpand=True, xalign=1, css_classes=["folder"])

        # Download list, or a placeholder while it's empty
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE,
                                valign=Gtk.Align.START, css_classes=["boxed-list"])
        self.stack = Gtk.Stack(vexpand=True)
        self.stack.add_named(
            Adw.StatusPage(icon_name="folder-download-symbolic", title="No downloads yet",
                           description="Paste a link above and press Download"),
            "empty",
        )
        self.stack.add_named(
            Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.list),
            "list",
        )

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        content.append(row(self.link_entry, paste_button, download_button))
        content.append(row(
            Gtk.Label(label="Quality"), self.quality,
            row(self.audio_only, Gtk.Label(label="Audio only (MP3)")),
            row(self.playlist, Gtk.Label(label="Whole playlist")),
            self.folder_label,
            spacing=18,
        ))
        content.append(self.stack)

        clear_button = Gtk.Button(icon_name="edit-clear-all-symbolic",
                                  tooltip_text="Clear finished")
        clear_button.connect("clicked", self._on_clear_finished)

        header = Adw.HeaderBar(
            title_widget=Gtk.Label(label="DOWNLOADER", css_classes=["app-title"])
        )
        header.pack_end(clear_button)

        toolbar = Adw.ToolbarView(content=content)
        toolbar.add_top_bar(header)
        self.set_content(toolbar)

        self.connect("close-request", self._on_close_request)
        self._update_folder_label()

    def cancel_all(self):
        for download_row in self.rows:
            download_row.download.cancel()

    def _on_download(self, _widget):
        text = self.link_entry.get_text()
        links = [word for word in text.split() if word.startswith(("http://", "https://"))]
        if not links:
            self._flash_entry_error()
            return

        options = Options(
            quality=QUALITIES[self.quality.get_selected()],
            audio_only=self.audio_only.get_active(),
            playlist=self.playlist.get_active(),
        )
        for link in links:
            download_row = DownloadRow(link, options, on_remove=self._remove_row)
            self.rows.insert(0, download_row)
            self.list.prepend(download_row)

        self.link_entry.set_text("")
        self.stack.set_visible_child_name("list")

    def _on_paste(self, _button):
        clipboard = Gdk.Display.get_default().get_clipboard()
        clipboard.read_text_async(None, self._on_clipboard_text)

    def _on_clipboard_text(self, clipboard, result):
        try:
            text = clipboard.read_text_finish(result)
        except GLib.Error:
            return
        if text:
            self.link_entry.set_text(text.strip())
            self.link_entry.set_position(-1)

    def _on_audio_only_toggled(self, switch, _param):
        self.quality.set_sensitive(not switch.get_active())
        self._update_folder_label()

    def _on_clear_finished(self, _button):
        for download_row in [r for r in self.rows if not r.download.running]:
            self._remove_row(download_row)

    def _on_close_request(self, _window):
        self.cancel_all()
        return False

    def _remove_row(self, download_row):
        download_row.download.cancel()
        self.rows.remove(download_row)
        self.list.remove(download_row)
        if not self.rows:
            self.stack.set_visible_child_name("empty")

    def _update_folder_label(self):
        folder = media_folder(self.audio_only.get_active())
        self.folder_label.set_label("→ " + shorten_home(folder))

    def _flash_entry_error(self):
        self.link_entry.add_css_class("error")

        def clear():
            self.link_entry.remove_css_class("error")
            return GLib.SOURCE_REMOVE

        GLib.timeout_add(1200, clear)


class DownloadRow(Gtk.ListBoxRow):
    def __init__(self, url, options, on_remove):
        super().__init__(activatable=False, selectable=False)
        self.download = Download(url, options, on_change=self._on_change)

        icon_name = "audio-x-generic-symbolic" if options.audio_only else "video-x-generic-symbolic"
        self.title = Gtk.Label(label=url, xalign=0, hexpand=True,
                               ellipsize=Pango.EllipsizeMode.END, css_classes=["heading"])

        self.play_button = icon_button("media-playback-start-symbolic", "Play", self._on_play)
        self.folder_button = icon_button("folder-open-symbolic", "Open folder",
                                         self._on_open_folder)
        self.retry_button = icon_button("view-refresh-symbolic", "Retry", self._on_retry)
        self.cancel_button = icon_button("process-stop-symbolic", "Cancel", self._on_cancel)
        self.cancel_button.add_css_class("cancel")
        self.remove_button = icon_button("window-close-symbolic", "Remove from list",
                                         lambda _button: on_remove(self))

        self.progress_bar = Gtk.ProgressBar()
        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END,
                                css_classes=["status", "caption"])

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin_top=10, margin_bottom=10, margin_start=12, margin_end=12)
        box.append(row(
            Gtk.Image.new_from_icon_name(icon_name), self.title,
            self.play_button, self.folder_button, self.retry_button,
            self.cancel_button, self.remove_button,
            spacing=8,
        ))
        box.append(self.progress_bar)
        box.append(self.status)
        self.set_child(box)

        self.download.start()

    def _on_change(self, state, progress):
        download = self.download
        if download.title:
            self.title.set_label(download.title)

        if state == "started":
            self._show_buttons(cancel=True)
            self._set_result(None)
            self.progress_bar.set_fraction(0)
            self.status.set_label("Starting…")

        elif state == "progress":
            self.progress_bar.set_fraction(progress.fraction)
            self.status.set_label(describe_progress(progress, download.options.audio_only))

        elif state == "done":
            self._show_buttons(play=True, folder=True)
            self._set_result("success")
            self.progress_bar.set_fraction(1)
            count = len(download.files)
            files = "1 file" if count == 1 else f"{count} files"
            self.status.set_label(f"Saved {files} to {shorten_home(download.folder)}")
            launch(["notify-send", "--app-name=Downloader", "--icon=folder-download",
                    "Download complete",
                    download.title or os.path.basename(download.files[-1])])

        elif state == "cancelled":
            self._show_buttons(retry=True)
            self._set_result("error")
            self.status.set_label("Cancelled")

        elif state == "failed":
            self._show_buttons(retry=True)
            self._set_result("error")
            self.status.set_label(f"Failed: {download.error}")
            self.status.set_tooltip_text(download.error)

    def _on_play(self, _button):
        files = [path for path in self.download.files if os.path.exists(path)]
        if not files:
            return
        if shutil.which("mpv"):
            launch(["mpv", "--", *files])
        else:
            launch(["xdg-open", files[0]])

    def _on_open_folder(self, _button):
        if self.download.files:
            folder = os.path.dirname(self.download.files[-1])
        else:
            folder = self.download.folder
        launch(["xdg-open", folder])

    def _on_cancel(self, _button):
        self.status.set_label("Cancelling…")
        self.download.cancel()

    def _on_retry(self, _button):
        self.status.set_tooltip_text(None)
        self.download.start()

    def _show_buttons(self, play=False, folder=False, retry=False, cancel=False):
        self.play_button.set_visible(play)
        self.folder_button.set_visible(folder)
        self.retry_button.set_visible(retry)
        self.cancel_button.set_visible(cancel)
        self.remove_button.set_visible(not cancel)

    def _set_result(self, result):
        """Color the bar and status green ("success"), red ("error"), or neither (None)."""
        for widget in (self.progress_bar, self.status):
            widget.remove_css_class("success")
            widget.remove_css_class("error")
            if result:
                widget.add_css_class(result)


def describe_progress(progress, audio_only):
    parts = []
    if progress.item and progress.total:
        parts.append(f"Item {progress.item} of {progress.total}")

    if progress.fraction >= 1:
        parts.append("Converting…" if audio_only else "Finishing…")
    else:
        parts.append(progress.percent)
        if progress.speed:
            parts.append(progress.speed)
        if progress.eta:
            parts.append(f"ETA {progress.eta}")

    return "  ·  ".join(parts)


def row(*children, spacing=6):
    box = Gtk.Box(spacing=spacing)
    for child in children:
        box.append(child)
    return box


def icon_button(icon_name, tooltip, on_click):
    button = Gtk.Button(icon_name=icon_name, tooltip_text=tooltip,
                        valign=Gtk.Align.CENTER, css_classes=["flat"])
    button.connect("clicked", on_click)
    return button


def launch(command):
    """Start a helper program like mpv. If it isn't installed, do nothing."""
    try:
        subprocess.Popen(command, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
