#!/usr/bin/env python3
"""
YouTube Downloader
Paste a link, pick MP3 or MP4, click Download. Powered by yt-dlp.

Requirements:
    pip install -U "yt-dlp[default]"
    ffmpeg + ffprobe on your PATH   (Windows: winget install Gyan.FFmpeg)
    Deno (JavaScript runtime YouTube now needs)   (Windows: winget install DenoLand.Deno)

Run:
    python ytdl.py
"""

import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import update_manager

APP_VERSION = "1.1.3"
GITHUB_REPO = "pablosol2389-art/youtube-downloader"

try:
    import yt_dlp
except ImportError:
    if "--check" in sys.argv:
        ff, fp, dn = shutil.which("ffmpeg"), shutil.which("ffprobe"), shutil.which("deno")
        print(f"  ffmpeg : {ff or 'NOT FOUND'}")
        print(f"  ffprobe: {fp or 'NOT FOUND'}")
        print(f"  deno   : {dn or 'NOT FOUND'}")
        sys.exit((0 if (ff and fp) else 1) | (0 if dn else 2))
    _root = tk.Tk()
    _root.withdraw()
    messagebox.showerror(
        "Missing dependency",
        "yt-dlp is not installed.\n\nRun this in a terminal, then start the program again:\n\n"
        "    pip install -U yt-dlp",
    )
    sys.exit(1)


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #

MP4_QUALITIES = {
    "Best (up to 1080p)": None,
    "1080p": 1080,
    "720p": 720,
    "480p": 480,
    "360p": 360,
}
MP3_BITRATES = {
    "320 kbps": "320",
    "256 kbps": "256",
    "192 kbps": "192",
    "128 kbps": "128",
}

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

class QuietLogger:
    """Keeps yt-dlp from printing to the console (errors still raise exceptions)."""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


def _app_dirs():
    """Folders where ffmpeg/deno may sit next to the program (script or .exe)."""
    dirs = []
    if getattr(sys, "frozen", False):
        dirs.append(Path(sys.executable).resolve().parent)
        if getattr(sys, "_MEIPASS", None):
            dirs.append(Path(sys._MEIPASS))
    else:
        dirs.append(Path(__file__).resolve().parent)
    return dirs


def _known_tool_dirs():
    """Common install spots for ffmpeg/deno that are often missing from PATH."""
    dirs = []
    if sys.platform == "win32":
        env = os.environ.get
        local = Path(env("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        program_data = Path(env("ProgramData", r"C:\ProgramData"))
        program_files = Path(env("ProgramFiles", r"C:\Program Files"))
        dirs = [
            local / "Microsoft" / "WinGet" / "Links",
            Path.home() / ".deno" / "bin",
            Path.home() / "scoop" / "shims",
            program_data / "scoop" / "shims",
            program_data / "chocolatey" / "bin",
            Path(r"C:\ffmpeg\bin"),
            program_files / "ffmpeg" / "bin",
            program_files / "deno",
        ]
        packages = local / "Microsoft" / "WinGet" / "Packages"
        if packages.is_dir():
            for pattern in ("*", "*/bin", "*/*/bin"):
                dirs.extend(packages.glob(pattern))
    elif sys.platform.startswith("linux"):
        dirs = [
            Path.home() / ".deno" / "bin",
            Path.home() / ".local" / "bin",
            Path("/var/lib/flatpak/exports/bin"),
            Path.home() / ".local" / "share" / "flatpak" / "exports" / "bin",
            Path("/snap/bin"),
        ]
    return [str(d) for d in dirs if d.is_dir()]


# Let ffmpeg.exe / ffprobe.exe / deno.exe placed next to the program be found automatically.
for _d in reversed(_app_dirs()):
    os.environ["PATH"] = str(_d) + os.pathsep + os.environ.get("PATH", "")

# Also look in the usual install folders, but only AFTER the user's own PATH.
_have = {os.path.normcase(x) for x in os.environ.get("PATH", "").split(os.pathsep) if x}
for _d in _known_tool_dirs():
    if os.path.normcase(_d) not in _have:
        os.environ["PATH"] += os.pathsep + _d


def deno_available():
    return bool(shutil.which("deno"))


def deno_help_text():
    if sys.platform == "win32":
        how = "    winget install DenoLand.Deno"
    elif sys.platform == "darwin":
        how = "    curl -fsSL https://deno.land/install.sh | sh"
    else:
        how = (
            "    curl -fsSL https://deno.land/install.sh | sh\n\n"
            "    Debian/Ubuntu: sudo apt install deno (if available)\n"
            "    Fedora/RHEL: sudo dnf install deno (if available)\n"
            "    Arch: sudo pacman -S deno\n"
            "    openSUSE: sudo zypper install deno"
        )
    return (
        "Deno (a small JavaScript runtime) wasn't found. YouTube now requires one, "
        "and without it downloads may fail or be missing formats.\n\n"
        "Install it by running this in a terminal:\n\n"
        f"{how}\n\n"
        "Then close and reopen this program.\n\n"
        "Try the download anyway?"
    )


def ffmpeg_available():
    return bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe"))


def ffmpeg_help_text():
    if sys.platform == "win32":
        how = "    winget install Gyan.FFmpeg"
    elif sys.platform == "darwin":
        how = "    download a macOS build from https://ffmpeg.org/download.html"
    else:
        how = (
            "    Debian/Ubuntu: sudo apt install ffmpeg\n"
            "    Fedora/RHEL: sudo dnf install ffmpeg\n"
            "    Arch: sudo pacman -S ffmpeg\n"
            "    openSUSE: sudo zypper install ffmpeg"
        )
    return (
        "ffmpeg isn't installed (or isn't on your PATH). It's needed to convert "
        "to MP3 and to merge video + audio into an MP4.\n\n"
        "Install it by running this in a terminal:\n\n"
        f"{how}\n\n"
        "Then close and reopen this program (and the terminal you launch it from)."
    )


def fmt_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_eta(seconds):
    seconds = int(seconds)
    minutes, secs = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def open_folder(path):
    path = str(path)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606 (Windows only)
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=False)
    else:
        subprocess.run(["xdg-open", path], check=False)


# --------------------------------------------------------------------------- #
# Download logic (runs in a background thread; talks to the UI through a queue)
# --------------------------------------------------------------------------- #

def build_options(kind, quality_label, folder, playlist, q):
    def on_progress(d):
        status = d.get("status")
        if status == "downloading":
            info = d.get("info_dict") or {}
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            pct = (done / total * 100) if total else None

            has_video = info.get("vcodec") not in (None, "none")
            what = "video" if (kind == "mp4" and has_video) else "audio"

            prefix = ""
            if playlist:
                idx, n = info.get("playlist_index"), info.get("n_entries")
                if idx and n:
                    prefix = f"[{idx}/{n}] "

            parts = [f"{prefix}Downloading {what}"]
            if pct is not None:
                parts.append(f"{pct:.0f}%")
            if d.get("speed"):
                parts.append(f"{fmt_bytes(d['speed'])}/s")
            if d.get("eta") is not None:
                parts.append(f"ETA {fmt_eta(d['eta'])}")
            q.put(("progress", pct, "  ·  ".join(parts)))
        elif status == "finished":
            q.put(("busy", "Finishing up…"))

    def on_postprocess(d):
        if d.get("status") == "started":
            label = {
                "ExtractAudio": "Converting to MP3…",
                "Merger": "Merging video and audio…",
                "VideoRemuxer": "Finalizing MP4…",
            }.get(d.get("postprocessor"), "Processing…")
            q.put(("busy", label))

    opts = {
        "paths": {"home": str(folder)},
        # Single video -> "Title.ext". Playlist -> "Playlist name/01 - Title.ext".
        "outtmpl": (
            "%(playlist_title)s/%(playlist_index)s - %(title)s.%(ext)s"
            if playlist
            else "%(title)s.%(ext)s"
        ),
        "noplaylist": not playlist,
        "windowsfilenames": True,
        "retries": 10,
        "fragment_retries": 10,
        "concurrent_fragment_downloads": 4,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "no_color": True,
        "logger": QuietLogger(),
        "progress_hooks": [on_progress],
        "postprocessor_hooks": [on_postprocess],
    }

    if not playlist:
        # If the link itself is a playlist page, only grab the first video.
        opts["playlist_items"] = "1"
    else:
        opts["ignoreerrors"] = True

    if kind == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": MP3_BITRATES[quality_label],
            },
            {"key": "FFmpegMetadata", "add_metadata": True},
        ]
    else:
        height = MP4_QUALITIES[quality_label]
        opts["format"] = "bv*+ba/b"
        # Prefer H.264 + AAC so the MP4 plays everywhere (Windows Media Player, phones, TVs).
        if height is None:
            opts["format_sort"] = ["vcodec:h264", "res", "acodec:m4a"]
        else:
            opts["format_sort"] = [f"res:{height}", "vcodec:h264", "acodec:m4a"]
        opts["merge_output_format"] = "mp4"
        opts["postprocessors"] = [
            {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"},
            {"key": "FFmpegMetadata", "add_metadata": True},
        ]

    return opts


def run_download(url, kind, quality_label, playlist, folder, q):
    try:
        if playlist:
            # Only use playlist mode if the link really is a playlist; a plain video
            # link with the box ticked should still just save "Title.ext".
            probe_opts = {"quiet": True, "no_warnings": True, "logger": QuietLogger(),
                          "noplaylist": False, "no_color": True}
            with yt_dlp.YoutubeDL(probe_opts) as probe:
                probed = probe.extract_info(url, download=False, process=False)
            playlist = bool(probed) and probed.get("_type") in ("playlist", "multi_video")

        opts = build_options(kind, quality_label, folder, playlist, q)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)

        if not info:
            raise RuntimeError("Nothing was downloaded.")

        if info.get("_type") == "playlist":
            try:
                count = sum(1 for e in (info.get("entries") or []) if e)
            except Exception:
                count = 0
            msg = f"Done! {count} item(s) saved." if count else "Done!"
        else:
            msg = f"Done! Saved: {info.get('title', 'your file')}"
        q.put(("done", msg))
    except Exception as exc:  # noqa: BLE001 - show any failure to the user
        text = ANSI_RE.sub("", str(exc)).strip() or repr(exc)
        q.put(("error", text))


# --------------------------------------------------------------------------- #
# GUI
# --------------------------------------------------------------------------- #

class App:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.pending_update = None

        self.url = tk.StringVar()
        self.kind = tk.StringVar(value="mp4")
        self.quality = tk.StringVar()
        self.folder = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.playlist = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Paste a YouTube link to get started.")
        self.version_text = tk.StringVar(value=f"Installed {APP_VERSION} · Latest: checking")

        root.title("YouTube Downloader")
        root.resizable(False, False)

        self._build_ui()
        self._on_kind_change()
        self.url_entry.focus_set()
        self.root.after(100, self._poll)
        threading.Thread(target=self._check_for_updates, daemon=True).start()

        if not ffmpeg_available():
            self.status.set("FFmpeg not found. Click Download for installation instructions.")
        elif not deno_available():
            self.status.set("Deno not found. Click Download for installation instructions.")

    def _check_for_updates(self):
        try:
            result = update_manager.check_for_release(APP_VERSION, GITHUB_REPO)
        except update_manager.UpdateError as exc:
            self.q.put(("update_check_error", str(exc)))
            return
        self.q.put(("latest_version", result.latest_version))
        if result.update:
            self.q.put(("update_available", result.update))

    def _offer_update(self, info):
        if info.manual:
            if info.install_type in ("linux_deb", "linux_rpm"):
                if info.asset_url:
                    message = (
                        f"Version {info.version} is available. This app was installed as a Linux package, "
                        "so it must be updated through your package manager. Open the matching package download?"
                    )
                else:
                    message = (
                        f"Version {info.version} is available. This app was installed as a Linux package; "
                        "open the release page to look for a matching package?"
                    )
            else:
                message = (
                    f"Version {info.version} is available, but a matching automatic update isn't available "
                    "for this installation. Open the GitHub release page?"
                )
            if messagebox.askyesno("Update available", message):
                update_manager.open_manual_update(info)
            return False

    def _offer_install(self, info, artifact):
        if messagebox.askyesno(
            "Update ready",
            f"YouTube Downloader {info.version} has been downloaded and verified. Install it and restart now?",
        ):
            self.go_btn.config(state="disabled")
            self._bar_indeterminate()
            self.status.set(f"Preparing the updater for version {info.version}…")
            threading.Thread(
                target=self._start_update,
                args=(artifact, info),
                daemon=True,
            ).start()
        else:
            update_manager.discard_update(artifact)
            self.status.set("Update declined. It will be offered again next time you open the app.")
        return False

    def _start_update(self, artifact, info):
        try:
            update_manager.start_update(artifact, info)
        except (update_manager.UpdateError, OSError) as exc:
            self.q.put(("update_start_error", artifact, str(exc)))
        else:
            self.q.put(("update_started",))

    def _download_update(self, info):
        try:
            artifact = update_manager.download_verified(
                info,
                progress=lambda downloaded, total: self.q.put(
                    ("update_progress", downloaded, total, info.version)
                ),
                status=lambda text: self.q.put(("update_status", text)),
            )
        except (update_manager.UpdateError, OSError) as exc:
            self.q.put(("update_error", str(exc)))
            return
        self.q.put(("update_ready", artifact, info))

    # ---- layout ----------------------------------------------------------- #

    def _build_ui(self):
        f = ttk.Frame(self.root, padding=16)
        f.grid(row=0, column=0)

        ttk.Label(f, text="YouTube link").grid(row=0, column=0, columnspan=3, sticky="w")

        self.url_entry = ttk.Entry(f, textvariable=self.url, width=56)
        self.url_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 10))
        self.url_entry.bind("<Return>", lambda _e: self.start_download())
        ttk.Button(f, text="Paste", command=self._paste).grid(row=1, column=2, padx=(8, 0), pady=(2, 10))

        ttk.Label(f, text="Format").grid(row=2, column=0, sticky="w")
        fmt = ttk.Frame(f)
        fmt.grid(row=2, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(fmt, text="MP4 (video)", value="mp4", variable=self.kind,
                        command=self._on_kind_change).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(fmt, text="MP3 (audio)", value="mp3", variable=self.kind,
                        command=self._on_kind_change).pack(side="left")

        self.quality_label = ttk.Label(f, text="Quality")
        self.quality_label.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.quality_box = ttk.Combobox(f, textvariable=self.quality, state="readonly", width=22)
        self.quality_box.grid(row=3, column=1, columnspan=2, sticky="w", pady=(8, 0))

        ttk.Label(f, text="Save to").grid(row=4, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(f, textvariable=self.folder, state="readonly", width=44).grid(
            row=4, column=1, sticky="ew", pady=(8, 0))
        ttk.Button(f, text="Browse…", command=self._browse).grid(row=4, column=2, padx=(8, 0), pady=(8, 0))

        ttk.Checkbutton(
            f, text="Download the whole playlist (if the link is a playlist)",
            variable=self.playlist,
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 0))

        self.go_btn = ttk.Button(f, text="Download", command=self.start_download)
        self.go_btn.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(14, 8))

        self.bar = ttk.Progressbar(f, mode="determinate", maximum=100)
        self.bar.grid(row=7, column=0, columnspan=3, sticky="ew")

        ttk.Label(f, textvariable=self.status, wraplength=480, justify="left").grid(
            row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.open_btn = ttk.Button(f, text="Open folder", command=self._open_folder)
        self.open_btn.grid(row=9, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.open_btn.grid_remove()

        ttk.Label(f, textvariable=self.version_text, foreground="#666").grid(
            row=10, column=0, columnspan=3, sticky="e", pady=(4, 0))

    # ---- small handlers --------------------------------------------------- #

    def _paste(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            return
        self.url.set(text.strip())
        self.url_entry.focus_set()

    def _browse(self):
        chosen = filedialog.askdirectory(initialdir=self.folder.get(), title="Choose download folder")
        if chosen:
            self.folder.set(str(Path(chosen)))

    def _open_folder(self):
        try:
            open_folder(self.folder.get())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Couldn't open folder", str(exc))

    def _on_kind_change(self):
        if self.kind.get() == "mp4":
            self.quality_label.config(text="Quality")
            self.quality_box.config(values=list(MP4_QUALITIES))
            self.quality.set("Best (up to 1080p)")
        else:
            self.quality_label.config(text="Bitrate")
            self.quality_box.config(values=list(MP3_BITRATES))
            self.quality.set("192 kbps")

    # ---- progress bar helpers -------------------------------------------- #

    def _bar_indeterminate(self):
        if str(self.bar.cget("mode")) != "indeterminate":
            self.bar.config(mode="indeterminate")
            self.bar.start(12)

    def _bar_determinate(self, value):
        if str(self.bar.cget("mode")) != "determinate":
            self.bar.stop()
            self.bar.config(mode="determinate")
        self.bar["value"] = value

    # ---- download flow ---------------------------------------------------- #

    def start_download(self):
        if self.busy:
            return

        url = self.url.get().strip()
        if not URL_RE.match(url):
            messagebox.showwarning("Invalid link", "Please paste a full link starting with http:// or https://")
            return

        if not ffmpeg_available():
            messagebox.showerror("ffmpeg required", ffmpeg_help_text())
            return

        if not deno_available():
            if not messagebox.askyesno("Deno recommended", deno_help_text()):
                return

        folder = Path(self.folder.get())
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Can't use that folder", f"{folder}\n\n{exc}")
            return

        self.busy = True
        self.go_btn.config(state="disabled")
        self.open_btn.grid_remove()
        self._bar_determinate(0)
        self.status.set("Starting…")

        threading.Thread(
            target=run_download,
            args=(url, self.kind.get(), self.quality.get(), self.playlist.get(), folder, self.q),
            daemon=True,
        ).start()

    def _finish(self, text, ok):
        self.bar.stop()
        self.bar.config(mode="determinate")
        self.bar["value"] = 100 if ok else 0
        self.busy = False
        self.go_btn.config(state="normal")

        if ok:
            self.status.set(text)
            self.open_btn.grid()
        else:
            short = text if len(text) <= 600 else text[:600] + "…"
            self.status.set("Download failed.")
            messagebox.showerror(
                "Download failed",
                f"{short}\n\nIf this keeps happening, update yt-dlp (YouTube changes often):\n"
                '    pip install -U "yt-dlp[default]"\n\n'
                "Also make sure Deno is installed (winget install DenoLand.Deno).",
            )

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                tag = msg[0]
                if tag == "progress":
                    _, pct, text = msg
                    if pct is None:
                        self._bar_indeterminate()
                    else:
                        self._bar_determinate(pct)
                    self.status.set(text)
                elif tag == "busy":
                    self._bar_indeterminate()
                    self.status.set(msg[1])
                elif tag == "done":
                    self._finish(msg[1], ok=True)
                elif tag == "error":
                    self._finish(msg[1], ok=False)
                elif tag == "update_check_error":
                    self.version_text.set(f"Installed {APP_VERSION} · Latest unavailable")
                    self.status.set(f"Couldn't check for updates: {msg[1]}")
                elif tag == "latest_version":
                    self.version_text.set(f"Installed {APP_VERSION} · Latest {msg[1]}")
                elif tag == "update_available":
                    info = msg[1]
                    if info.manual:
                        self._offer_update(info)
                    else:
                        if not self.busy:
                            self.status.set(f"Downloading and verifying version {info.version}…")
                            self._bar_indeterminate()
                        threading.Thread(target=self._download_update, args=(info,), daemon=True).start()
                elif tag == "update_progress":
                    _, downloaded, total, version = msg
                    if not self.busy:
                        if total:
                            self._bar_determinate(downloaded * 100 / total)
                            self.status.set(
                                f"Downloading version {version}… "
                                f"{self._format_bytes(downloaded)} / {self._format_bytes(total)}"
                            )
                        else:
                            self._bar_indeterminate()
                            self.status.set(
                                f"Downloading version {version}… {self._format_bytes(downloaded)} received"
                            )
                elif tag == "update_status":
                    if not self.busy:
                        self.status.set(msg[1])
                elif tag == "update_error":
                    self.status.set("Update failed.")
                    messagebox.showerror("Update failed", msg[1])
                elif tag == "update_start_error":
                    _, artifact, error = msg
                    self.go_btn.config(state="normal")
                    self._bar_determinate(0)
                    update_manager.discard_update(artifact)
                    self.status.set("Couldn't start the update.")
                    messagebox.showerror("Update failed", error)
                elif tag == "update_started":
                    self.root.destroy()
                    return
                elif tag == "update_ready":
                    self.pending_update = (msg[1], msg[2])
                    if self.busy:
                        self.status.set("Update ready. Finish the current download to install it.")
                    else:
                        self._bar_determinate(100)
        except queue.Empty:
            pass
        if self.pending_update and not self.busy:
            artifact, info = self.pending_update
            self.pending_update = None
            if self._offer_install(info, artifact):
                return
        self.root.after(100, self._poll)

    @staticmethod
    def _format_bytes(value):
        size = float(value)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024


def run_check():
    """`python ytdl.py --check` -> prints what was found. Exit code: +1 no ffmpeg, +2 no deno."""
    ff, fp, dn = shutil.which("ffmpeg"), shutil.which("ffprobe"), shutil.which("deno")
    print(f"  ffmpeg : {ff or 'NOT FOUND'}")
    print(f"  ffprobe: {fp or 'NOT FOUND'}")
    print(f"  deno   : {dn or 'NOT FOUND'}")
    return (0 if (ff and fp) else 1) | (0 if dn else 2)


def main():
    if "--check" in sys.argv:
        sys.exit(run_check())

    if "--update-helper" in sys.argv:
        index = sys.argv.index("--update-helper")
        if index + 1 >= len(sys.argv):
            raise SystemExit("Missing update helper settings.")
        sys.exit(update_manager.run_update_helper(sys.argv[index + 1]))

    if sys.platform == "win32":
        try:  # crisp text on high-DPI screens
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass

    root = tk.Tk()
    App(root)
    helper_dir = os.environ.pop("YOUTUBE_DOWNLOADER_HELPER_DIR", None)
    startup_marker = os.environ.pop("YOUTUBE_DOWNLOADER_STARTUP_MARKER", None)
    if helper_dir:
        root.after(
            10000,
            lambda path=Path(helper_dir): shutil.rmtree(path, ignore_errors=True),
        )
    if startup_marker:
        Path(startup_marker).write_text("started", encoding="utf-8")
    root.mainloop()


if __name__ == "__main__":
    main()
