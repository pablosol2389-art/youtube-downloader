"""Release lookup and safe, platform-specific updates for official builds."""

from __future__ import annotations

import json
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


REPO = "pablosol2389-art/youtube-downloader"
USER_AGENT = "YouTubeDownloader-Updater"


class UpdateError(Exception):
    """An update could not be checked, verified, or staged."""


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    asset_name: str | None
    asset_url: str | None
    checksum_url: str | None
    release_url: str
    install_type: str

    @property
    def manual(self) -> bool:
        return self.asset_url is None


@dataclass(frozen=True)
class UpdateCheck:
    latest_version: str
    update: UpdateInfo | None


def version_key(version: str) -> tuple[int, int, int, int]:
    match = re.fullmatch(r"[vV]?(\d+(?:\.\d+){0,3})(?:[-+][0-9A-Za-z.-]+)?", version.strip())
    if not match:
        raise UpdateError(f"Unrecognized version number: {version}")
    parts = [int(part) for part in match.group(1).split(".")]
    return tuple((parts + [0, 0, 0, 0])[:4])


def is_newer_version(latest: str, current: str) -> bool:
    return version_key(latest) > version_key(current)


def _machine_architecture(system: str, machine: str) -> str:
    normalized = machine.lower()
    if system == "windows":
        if normalized in ("amd64", "x86_64", "arm64", "aarch64"):
            return "x86_64"
    elif normalized in ("amd64", "x86_64"):
        return "intel" if system == "macos" else "x86_64"
    elif normalized in ("arm64", "aarch64"):
        return "aarch64" if system == "linux" else "arm64"
    elif normalized in ("x86_64h",):
        return "intel"
    raise UpdateError(f"Unsupported processor architecture: {machine}")


def _windows_is_installer_install() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
    except ImportError:
        return False

    uninstall_key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    app_id = "{749E1F43-1B26-4BAB-A821-1BAD55E7E7C4}_is1"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, rf"{uninstall_key}\{app_id}"):
                return True
        except OSError:
            continue
    return False


def _linux_package_format(executable: Path) -> str | None:
    resolved = str(executable)
    for command, package_type in (
        (["dpkg-query", "-S", resolved], "deb"),
        (["rpm", "-qf", resolved], "rpm"),
    ):
        if shutil.which(command[0]):
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode == 0:
                return package_type
    return None


def detect_install_type(
    system: str | None = None,
    machine: str | None = None,
    executable: str | Path | None = None,
    environ: dict[str, str] | None = None,
    frozen: bool | None = None,
) -> tuple[str, str]:
    """Return the matching release target and architecture for this installation."""
    system = system or sys.platform
    system = {"win32": "windows", "darwin": "macos", "linux": "linux"}.get(system, system)
    machine = machine or platform.machine()
    executable = Path(executable or sys.executable).absolute()
    environ = os.environ if environ is None else environ
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    try:
        arch = _machine_architecture(system, machine)
    except UpdateError:
        return "manual", "unknown"

    if not frozen:
        return "manual", arch
    if system == "windows":
        return ("windows_installer" if _windows_is_installer_install() else "windows_portable"), arch
    if system == "macos":
        if not any(part.endswith(".app") for part in executable.parts):
            return "manual", arch
        return "macos_zip", arch
    if system == "linux":
        if environ.get("APPIMAGE"):
            return "linux_appimage", arch
        package_type = _linux_package_format(executable)
        if package_type:
            return f"linux_{package_type}", arch
        return "manual", arch
    return "manual", arch


def _asset_name(install_type: str, arch: str) -> str | None:
    names = {
        "windows_installer": "YouTubeDownloader-Setup.exe",
        "windows_portable": "YouTubeDownloader-Windows-portable.exe",
        "macos_zip": f"YouTubeDownloader-macOS-{arch}.zip",
        "linux_appimage": f"YouTubeDownloader-Linux-{arch}.AppImage",
        "linux_deb": f"YouTubeDownloader-Linux-{arch}.deb",
        "linux_rpm": f"YouTubeDownloader-Linux-{arch}.rpm",
    }
    return names.get(install_type)


def select_asset_name(install_type: str, arch: str) -> str | None:
    """Public pure helper used by updater tests."""
    return _asset_name(install_type, arch)


def _request(url: str, accept: str = "application/vnd.github+json") -> bytes:
    request = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Couldn't reach GitHub: {exc}") from exc


def check_for_update(current_version: str, repo: str = REPO) -> UpdateInfo | None:
    """Return the latest supported release when newer than the running version."""
    return check_for_release(current_version, repo).update


def check_for_release(current_version: str, repo: str = REPO) -> UpdateCheck:
    """Return the latest release version and its update details, if newer."""
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    release_page = f"https://github.com/{repo}/releases/latest"
    try:
        release = json.loads(_request(api_url).decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise UpdateError(f"GitHub returned an invalid release response: {exc}") from exc
    if not isinstance(release, dict):
        raise UpdateError("GitHub returned an invalid release response.")

    version = str(release.get("tag_name", "")).lstrip("vV")
    if not version:
        raise UpdateError("GitHub returned a release without a version tag.")
    if not is_newer_version(version, current_version):
        return UpdateCheck(version, None)

    release_url = str(release.get("html_url") or release_page)
    install_type, arch = detect_install_type()
    asset_name = _asset_name(install_type, arch)
    if asset_name is None:
        return UpdateCheck(version, UpdateInfo(version, None, None, None, release_url, install_type))

    release_assets = release.get("assets", [])
    if not isinstance(release_assets, list):
        raise UpdateError("GitHub returned an invalid release asset list.")
    assets = {
        asset.get("name"): asset
        for asset in release_assets
        if isinstance(asset, dict) and isinstance(asset.get("name"), str)
    }
    asset = assets.get(asset_name)
    checksum_name = "SHA256SUMS" if install_type == "linux_appimage" else f"{asset_name}.sha256"
    checksum = assets.get(checksum_name)
    if (
        not asset
        or not asset.get("browser_download_url")
        or not checksum
        or not checksum.get("browser_download_url")
    ):
        return UpdateCheck(version, UpdateInfo(version, None, None, None, release_url, install_type))
    return UpdateCheck(
        version,
        UpdateInfo(
            version,
            asset_name,
            str(asset["browser_download_url"]),
            str(checksum["browser_download_url"]),
            release_url,
            install_type,
        ),
    )


def download_verified(
    info: UpdateInfo,
    progress: Callable[[int, int | None], None] | None = None,
    status: Callable[[str], None] | None = None,
) -> Path:
    """Download an update and verify it against the release's SHA-256 asset."""
    if info.manual or not info.asset_name or not info.asset_url or not info.checksum_url:
        raise UpdateError("This installation must be updated from the GitHub release page.")

    destination = Path(tempfile.mkdtemp(prefix="youtube-downloader-update-"))
    artifact = destination / info.asset_name
    try:
        import hashlib

        digest = hashlib.sha256()
        request = urllib.request.Request(
            info.asset_url,
            headers={"Accept": "application/octet-stream", "User-Agent": USER_AGENT},
        )
        with urllib.request.urlopen(request, timeout=60) as response, artifact.open("wb") as output:
            try:
                total = int(getattr(response, "headers", {}).get("Content-Length", ""))
                if total <= 0:
                    total = None
            except (TypeError, ValueError):
                total = None
            downloaded = 0
            if progress:
                progress(downloaded, total)
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
        if status:
            status(f"Verifying version {info.version}…")
        checksums = _request(info.checksum_url, accept="application/octet-stream").decode("utf-8")
        expected = _expected_checksum(checksums, info.asset_name)
        actual = digest.hexdigest()
        if actual.lower() != expected.lower():
            raise UpdateError("The update checksum doesn't match; nothing was installed.")
        return artifact
    except (OSError, UnicodeDecodeError) as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise UpdateError(f"Couldn't download or verify the update: {exc}") from exc
    except UpdateError:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def discard_update(artifact: Path) -> None:
    """Remove a verified update the user chose not to install."""
    shutil.rmtree(artifact.parent, ignore_errors=True)


def _expected_checksum(contents: str, asset_name: str) -> str:
    for line in contents.splitlines():
        fields = line.strip().split()
        if len(fields) >= 2 and fields[-1].lstrip("*") == asset_name:
            if re.fullmatch(r"[0-9a-fA-F]{64}", fields[0]):
                return fields[0]
    raise UpdateError(f"No valid SHA-256 checksum found for {asset_name}.")


def _app_bundle_path(executable: Path) -> Path:
    for parent in executable.parents:
        if parent.name.endswith(".app"):
            return parent
    raise UpdateError("Couldn't locate the installed macOS app bundle.")


def _launch_helper(command: list[str], **kwargs) -> subprocess.Popen:
    try:
        return subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **kwargs,
        )
    except OSError as exc:
        raise UpdateError(f"Couldn't start the update progress window: {exc}") from exc


def _helper_target(install_type: str, executable: Path) -> Path:
    if install_type in ("windows_installer", "windows_portable"):
        return executable
    if install_type == "macos_zip":
        bundle = _app_bundle_path(executable)
        if not os.access(bundle.parent, os.W_OK) or not os.access(bundle, os.W_OK):
            raise UpdateError("The app folder isn't writable; update by downloading the latest DMG or ZIP.")
        return bundle
    if install_type == "linux_appimage":
        image = os.environ.get("APPIMAGE")
        if not image:
            raise UpdateError("Couldn't locate the running AppImage; open the release page to update manually.")
        target = Path(image).absolute()
        if not os.access(target.parent, os.W_OK):
            raise UpdateError("The AppImage folder isn't writable; download the latest AppImage manually.")
        return target
    raise UpdateError("Automatic updating isn't supported for this installation type.")


def _copy_helper_runtime(executable: Path, install_type: str, workspace: Path) -> Path:
    if install_type == "macos_zip":
        bundle = _app_bundle_path(executable)
        helper_bundle = workspace / bundle.name
        shutil.copytree(bundle, helper_bundle, symlinks=True)
        return helper_bundle / "Contents" / "MacOS" / executable.name

    helper_executable = workspace / executable.name
    shutil.copy2(executable, helper_executable)
    return helper_executable


def _wait_for_helper(process: subprocess.Popen, ready_file: Path, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if ready_file.is_file():
            return
        if process.poll() is not None:
            raise UpdateError("The update progress window couldn't be opened; the app was not updated.")
        time.sleep(0.1)
    process.terminate()
    raise UpdateError("The update progress window did not start; the app was not updated.")


def start_update(artifact: Path, info: UpdateInfo) -> None:
    """Start a visible helper to replace the running app and relaunch the update."""
    executable = Path(sys.executable).absolute()
    target = _helper_target(info.install_type, executable)
    workspace = Path(tempfile.mkdtemp(prefix="youtube-downloader-update-helper-"))
    ready_file = workspace / "ready"
    try:
        helper_executable = _copy_helper_runtime(executable, info.install_type, workspace)
        options = {
            "artifact": str(artifact),
            "install_type": info.install_type,
            "pid": os.getpid(),
            "ready_file": str(ready_file),
            "target": str(target),
            "version": info.version,
            "workspace": str(workspace),
        }
        creationflags = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
            if info.install_type.startswith("windows_")
            else 0
        )
        process = _launch_helper(
            [str(helper_executable), "--update-helper", json.dumps(options)],
            creationflags=creationflags,
            start_new_session=not info.install_type.startswith("windows_"),
        )
        _wait_for_helper(process, ready_file)
    except (OSError, shutil.Error, UpdateError) as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        if isinstance(exc, UpdateError):
            raise
        raise UpdateError(f"Couldn't prepare the update helper: {exc}") from exc


def _wait_for_process(pid: int, report: Callable[[str], None]) -> None:
    report("Waiting for YouTube Downloader to close…")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.25)
    raise UpdateError("The previous app process did not close; the update was not installed.")


def _launch_updated_app(target: Path, workspace: Path) -> None:
    marker = workspace / "app-started"
    environment = os.environ.copy()
    environment["YOUTUBE_DOWNLOADER_HELPER_DIR"] = str(workspace)
    environment["YOUTUBE_DOWNLOADER_STARTUP_MARKER"] = str(marker)
    try:
        process = subprocess.Popen(
            [str(target)],
            cwd=str(target.parent),
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
        )
    except OSError as exc:
        raise UpdateError(f"The update was installed, but the app couldn't be restarted: {exc}") from exc

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if marker.is_file():
            return
        if process.poll() is not None:
            raise UpdateError(
                f"The updated app exited before opening its window (code {process.returncode})."
            )
        time.sleep(0.25)
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
    raise UpdateError("The updated app did not finish starting; its new version may need to be opened manually.")


def _install_windows(options: dict, report) -> None:
    artifact = Path(options["artifact"])
    target = Path(options["target"])
    workspace = Path(options["workspace"])
    backup = workspace / "previous-app.exe"

    try:
        shutil.copy2(target, backup)
        report(f"Installing version {options['version']}…")
        if options["install_type"] == "windows_installer":
            result = subprocess.run(
                [str(artifact), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=900,
                check=False,
            )
            if result.returncode != 0:
                raise UpdateError(f"The installer exited with code {result.returncode}.")
        else:
            temporary = target.with_name(target.name + ".update")
            shutil.copy2(artifact, temporary)
            os.replace(temporary, target)
        report("Starting the updated app…")
        _launch_updated_app(target, workspace)
    except (OSError, subprocess.SubprocessError, UpdateError) as exc:
        if backup.exists():
            shutil.copy2(backup, target)
        temporary = target.with_name(target.name + ".update")
        if temporary.exists():
            temporary.unlink()
        try:
            _launch_updated_app(target, workspace)
        except UpdateError as restart_error:
            raise UpdateError(f"{exc} The previous app could not be restarted: {restart_error}") from exc
        raise


def _install_macos(options: dict, report) -> None:
    artifact = Path(options["artifact"])
    target = Path(options["target"])
    workspace = Path(options["workspace"])
    stage = workspace / "staged"
    backup = target.with_name(target.name + ".old")
    replaced = False
    try:
        stage.mkdir()
        report(f"Installing version {options['version']}…")
        subprocess.run(
            ["ditto", "-x", "-k", str(artifact), str(stage)],
            check=True,
            capture_output=True,
            text=True,
        )
        source = stage / "YouTube Downloader.app"
        if not source.is_dir():
            raise UpdateError("The downloaded archive doesn't contain the expected macOS app.")
        if backup.exists():
            shutil.rmtree(backup)
        os.replace(target, backup)
        replaced = True
        subprocess.run(["ditto", str(source), str(target)], check=True, capture_output=True, text=True)
        report("Starting the updated app…")
        _launch_updated_app(target / "Contents" / "MacOS" / "YouTubeDownloader", workspace)
    except (OSError, subprocess.SubprocessError, UpdateError) as exc:
        if replaced:
            if target.exists():
                shutil.rmtree(target)
            os.replace(backup, target)
        try:
            _launch_updated_app(target / "Contents" / "MacOS" / "YouTubeDownloader", workspace)
        except UpdateError as restart_error:
            raise UpdateError(f"{exc} The previous app could not be restarted: {restart_error}") from exc
        raise
    shutil.rmtree(backup, ignore_errors=True)


def _install_linux_appimage(options: dict, report) -> None:
    artifact = Path(options["artifact"])
    target = Path(options["target"])
    temporary = target.with_name(target.name + ".update")
    backup = target.with_name(target.name + ".old")
    replaced = False
    try:
        report(f"Installing version {options['version']}…")
        shutil.copy2(artifact, temporary)
        temporary.chmod(temporary.stat().st_mode | 0o111)
        if backup.exists():
            backup.unlink()
        os.replace(target, backup)
        replaced = True
        os.replace(temporary, target)
        report("Starting the updated app…")
        _launch_updated_app(target, Path(options["workspace"]))
    except (OSError, UpdateError) as exc:
        if replaced:
            if target.exists():
                target.unlink()
            os.replace(backup, target)
        if temporary.exists():
            temporary.unlink()
        try:
            _launch_updated_app(target, Path(options["workspace"]))
        except UpdateError as restart_error:
            raise UpdateError(f"{exc} The previous app could not be restarted: {restart_error}") from exc
        raise
    backup.unlink(missing_ok=True)


def _perform_update(options: dict, report) -> None:
    _wait_for_process(int(options["pid"]), report)
    install_type = options["install_type"]
    if install_type in ("windows_installer", "windows_portable"):
        _install_windows(options, report)
    elif install_type == "macos_zip":
        _install_macos(options, report)
    elif install_type == "linux_appimage":
        _install_linux_appimage(options, report)
    else:
        raise UpdateError("Automatic updating isn't supported for this installation type.")


def run_update_helper(options_json: str) -> int:
    """Run the standalone progress window and update an already verified artifact."""
    try:
        options = json.loads(options_json)
    except (TypeError, ValueError) as exc:
        raise UpdateError(f"The update helper received invalid settings: {exc}") from exc
    required = ("artifact", "install_type", "pid", "ready_file", "target", "version", "workspace")
    if not isinstance(options, dict) or any(key not in options for key in required):
        raise UpdateError("The update helper received incomplete settings.")

    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Updating YouTube Downloader")
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", lambda: None)
    frame = ttk.Frame(root, padding=18)
    frame.grid(row=0, column=0, sticky="nsew")
    ttk.Label(frame, text=f"Updating to version {options['version']}").grid(
        row=0, column=0, sticky="w")
    status = tk.StringVar(value="Preparing the update…")
    ttk.Label(frame, textvariable=status, wraplength=360).grid(
        row=1, column=0, sticky="w", pady=(8, 8))
    progress = ttk.Progressbar(frame, mode="indeterminate", length=360)
    progress.grid(row=2, column=0, sticky="ew")
    progress.start(12)
    close_button = ttk.Button(frame, text="Close", command=root.destroy)
    close_button.grid(row=3, column=0, sticky="e", pady=(10, 0))
    close_button.grid_remove()
    root.update()

    events: queue.Queue = queue.Queue()

    def report(message: str) -> None:
        events.put(("status", message))

    def worker() -> None:
        try:
            _perform_update(options, report)
        except (OSError, shutil.Error, subprocess.SubprocessError, UpdateError) as exc:
            events.put(("error", str(exc)))
        else:
            shutil.rmtree(Path(options["artifact"]).parent, ignore_errors=True)
            events.put(("done",))

    threading.Thread(target=worker, daemon=True).start()
    Path(options["ready_file"]).write_text("ready", encoding="utf-8")
    finished = False

    def poll() -> None:
        nonlocal finished
        try:
            while True:
                event = events.get_nowait()
                if event[0] == "status":
                    status.set(event[1])
                elif event[0] == "error":
                    finished = True
                    progress.stop()
                    status.set(f"Update failed: {event[1]}")
                    close_button.grid()
                    root.protocol("WM_DELETE_WINDOW", root.destroy)
                elif event[0] == "done":
                    finished = True
                    status.set(f"Version {options['version']} is running.")
                    root.after(1000, root.destroy)
        except queue.Empty:
            pass
        if not finished or close_button.winfo_ismapped():
            root.after(100, poll)

    root.after(100, poll)
    root.mainloop()
    return 0


def open_manual_update(info: UpdateInfo) -> None:
    """Open the exact Linux package download, or the release page for source installs."""
    webbrowser.open(info.asset_url or info.release_url)
