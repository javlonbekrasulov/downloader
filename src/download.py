"""Runs yt-dlp for one link and reports its progress."""

import json
import os
import shutil
import signal
import subprocess
import threading
import uuid
from dataclasses import dataclass

from gi.repository import GLib

QUALITIES = ["Best", "1080p", "720p", "480p"]

CACHE_DIR = os.path.join(GLib.get_user_cache_dir(), "downloader")

# yt-dlp prints these tab-separated lines, which we parse in Download._read_output().
PROGRESS_FORMAT = (
    "download:PROGRESS\t%(progress._percent_str)s\t%(progress._speed_str)s\t"
    "%(progress._eta_str)s\t%(info.playlist_index)s\t%(info.n_entries)s"
)
TITLE_FORMAT = "before_dl:TITLE\t%(title)j"
FILE_FORMAT = "after_move:FILE\t%(filepath)s"


@dataclass
class Options:
    quality: str = "Best"
    audio_only: bool = False
    playlist: bool = False


@dataclass
class Progress:
    fraction: float
    percent: str
    speed: str | None
    eta: str | None
    item: str | None
    total: str | None


class Download:
    """A single yt-dlp run.

    Output is read on a background thread; on_change(state, progress) is
    always called on the GTK main loop. States: started, title, progress,
    done, cancelled, failed.
    """

    def __init__(self, url, options, on_change):
        self.url = url
        self.options = options
        self.on_change = on_change
        self.folder = media_folder(options.audio_only)
        self.title = None
        self.files = []
        self.error = None
        self.cancelled = False
        self._process = None
        self._temp_dir = os.path.join(CACHE_DIR, uuid.uuid4().hex)

    @property
    def running(self):
        return self._process is not None and self._process.poll() is None

    def start(self):
        self.files = []
        self.error = None
        self.cancelled = False
        os.makedirs(self.folder, exist_ok=True)
        os.makedirs(self._temp_dir, exist_ok=True)

        try:
            self._process = subprocess.Popen(
                self._command(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
                start_new_session=True,  # lets cancel() stop ffmpeg as well
            )
        except OSError as error:
            self.error = str(error)
            self._emit("failed")
            return

        self._emit("started")
        threading.Thread(target=self._read_output, daemon=True).start()

    def cancel(self):
        if not self.running:
            return
        self.cancelled = True
        try:
            os.killpg(self._process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def _command(self):
        command = [
            "yt-dlp", "--newline", "--no-warnings", "--no-simulate",
            "--progress", "--progress-template", PROGRESS_FORMAT,
            "--print", TITLE_FORMAT,
            "--print", FILE_FORMAT,
            "--paths", f"home:{self.folder}",
            "--paths", f"temp:{self._temp_dir}",
            "--output", "%(title)s.%(ext)s",
        ]

        if self.options.playlist:
            command += ["--yes-playlist"]
        else:
            # A video link that is also part of a playlist should only fetch the video.
            command += ["--no-playlist", "--playlist-items", "1"]

        if self.options.audio_only:
            command += ["--extract-audio", "--audio-format", "mp3", "--audio-quality", "0"]
        else:
            if self.options.quality == "Best":
                resolution = "res"
            else:
                resolution = "res:" + self.options.quality.removesuffix("p")
            command += ["--format-sort", f"{resolution},ext:mp4:m4a",
                        "--merge-output-format", "mp4"]

        return command + ["--", self.url]

    def _read_output(self):
        for line in self._process.stdout:
            line = line.rstrip("\n")
            kind, _, value = line.partition("\t")

            if kind == "PROGRESS":
                progress = parse_progress(value)
                if progress:
                    self._emit("progress", progress)
            elif kind == "TITLE":
                self.title = parse_title(value)
                self._emit("title")
            elif kind == "FILE":
                self.files.append(value)
            elif line.startswith("ERROR:"):
                self.error = line.removeprefix("ERROR:").strip()

        exit_code = self._process.wait()
        shutil.rmtree(self._temp_dir, ignore_errors=True)

        if self.cancelled:
            self._emit("cancelled")
        elif exit_code == 0 and self.files:
            self._emit("done")
        else:
            self.error = self.error or f"yt-dlp exited with code {exit_code}"
            self._emit("failed")

    def _emit(self, state, progress=None):
        def call():
            self.on_change(state, progress)
            return GLib.SOURCE_REMOVE

        GLib.idle_add(call)


def media_folder(audio_only):
    if audio_only:
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_MUSIC) or "~/Music"
    else:
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or "~/Videos"
    return os.path.expanduser(folder)


def shorten_home(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home) else path


def parse_progress(text):
    fields = [field.strip() for field in text.split("\t")]
    percent, speed, eta, item, total = (fields + [""] * 5)[:5]
    try:
        fraction = float(percent.rstrip("%")) / 100
    except ValueError:
        return None
    return Progress(fraction, percent, known(speed), known(eta), known(item), known(total))


def parse_title(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def known(value):
    """yt-dlp fills in placeholders like "NA" when it doesn't know a value yet."""
    return None if value in ("", "NA", "Unknown", "Unknown B/s") else value
