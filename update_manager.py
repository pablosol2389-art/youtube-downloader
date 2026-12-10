"""Release lookup and safe, platform-specific updates for official builds."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import webbrowser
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
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    release_page = f"https://github.com/{repo}/releases/latest"
    try:
        import json

        release = json.loads(_request(api_url).decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise UpdateError(f"GitHub returned an invalid release response: {exc}") from exc
    if not isinstance(release, dict):
        raise UpdateError("GitHub returned an invalid release response.")

    version = str(release.get("tag_name", "")).lstrip("vV")
    if not version or not is_newer_version(version, current_version):
        return None

    release_url = str(release.get("html_url") or release_page)
    install_type, arch = detect_install_type()
    asset_name = _asset_name(install_type, arch)
    if asset_name is None:
        return UpdateInfo(version, None, None, None, release_url, install_type)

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
        return UpdateInfo(version, None, None, None, release_url, install_type)
    return UpdateInfo(
        version,
        asset_name,
        str(asset["browser_download_url"]),
        str(checksum["browser_download_url"]),
        release_url,
        install_type,
    )


def download_verified(info: UpdateInfo) -> Path:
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
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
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


def _launch_helper(command: list[str], **kwargs) -> None:
    try:
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **kwargs,
        )
    except OSError as exc:
        raise UpdateError(f"Couldn't start the update installer: {exc}") from exc


def start_update(artifact: Path, info: UpdateInfo) -> None:
    """Schedule an already verified update to replace the running app and restart it."""
    pid = os.getpid()
    executable = Path(sys.executable).absolute()

    if info.install_type in ("windows_installer", "windows_portable"):
        powershell = shutil.which("powershell.exe") or shutil.which("powershell")
        if not powershell:
            raise UpdateError("PowerShell wasn't found; open the release page to update manually.")
        helper = artifact.parent / "apply-update.ps1"
        if info.install_type == "windows_installer":
            script = r"""
param([int]$ProcessId, [string]$Installer, [string]$AppPath)
while (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 500 }
try {
  $process = Start-Process -FilePath $Installer -ArgumentList '/SILENT','/SUPPRESSMSGBOXES','/NORESTART' -PassThru -Wait
  if ($process.ExitCode -ne 0) { throw "Installer exited with code $($process.ExitCode)." }
  Start-Process -FilePath $AppPath
} catch {
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show($_.Exception.Message, 'YouTube Downloader update failed')
}
"""
        else:
            script = r"""
param([int]$ProcessId, [string]$NewFile, [string]$AppPath)
while (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 500 }
try {
  Copy-Item -LiteralPath $NewFile -Destination $AppPath -Force
  Start-Process -FilePath $AppPath
} catch {
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show($_.Exception.Message, 'YouTube Downloader update failed')
}
"""
        helper.write_text(script, encoding="utf-8")
        _launch_helper(
            [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(helper),
             str(pid), str(artifact), str(executable)],
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0),
        )
        return

    if info.install_type == "macos_zip":
        bundle = _app_bundle_path(executable)
        if not os.access(bundle.parent, os.W_OK) or not os.access(bundle, os.W_OK):
            raise UpdateError("The app folder isn't writable; update by downloading the latest DMG or ZIP.")
        helper = artifact.parent / "apply-update.sh"
        helper.write_text(
            """#!/bin/sh
set -eu
pid="$1"; archive="$2"; target="$3"
while kill -0 "$pid" 2>/dev/null; do sleep 1; done
parent=$(dirname "$target")
stage=$(mktemp -d "$parent/.youtube-downloader-update.XXXXXX")
backup="$target.old"
trap 'rm -rf "$stage"' EXIT
ditto -x -k "$archive" "$stage"
test -d "$stage/YouTube Downloader.app"
rm -rf "$backup"
mv "$target" "$backup"
if ditto "$stage/YouTube Downloader.app" "$target"; then
  rm -rf "$backup"
  open "$target"
else
  rm -rf "$target"
  mv "$backup" "$target"
  exit 1
fi
""",
            encoding="utf-8",
        )
        helper.chmod(0o700)
        _launch_helper(["/bin/sh", str(helper), str(pid), str(artifact), str(bundle)], start_new_session=True)
        return

    if info.install_type == "linux_appimage":
        target = Path(os.environ.get("APPIMAGE", "")).absolute()
        if not os.environ.get("APPIMAGE"):
            raise UpdateError("Couldn't locate the running AppImage; open the release page to update manually.")
        if not os.access(target.parent, os.W_OK):
            raise UpdateError("The AppImage folder isn't writable; download the latest AppImage manually.")
        helper = artifact.parent / "apply-update.sh"
        helper.write_text(
            """#!/bin/sh
set -eu
pid="$1"; downloaded="$2"; target="$3"
while kill -0 "$pid" 2>/dev/null; do sleep 1; done
temporary="$target.new"
cp "$downloaded" "$temporary"
chmod 755 "$temporary"
mv -f "$temporary" "$target"
"$target" >/dev/null 2>&1 &
""",
            encoding="utf-8",
        )
        helper.chmod(0o700)
        _launch_helper(["/bin/sh", str(helper), str(pid), str(artifact), str(target)], start_new_session=True)
        return

    raise UpdateError("Automatic updating isn't supported for this installation type.")


def open_manual_update(info: UpdateInfo) -> None:
    """Open the exact Linux package download, or the release page for source installs."""
    webbrowser.open(info.asset_url or info.release_url)
