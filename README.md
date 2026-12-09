<!-- ONE-TIME SETUP: replace every "OWNER/REPO" in this file with your GitHub "username/repository". -->

<div align="center">

# 🎬 YouTube Downloader

**Paste a link. Pick MP3 or MP4. Done.**
A simple desktop app for Windows and Mac, powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp), with a built-in installer and automatic updates.

[![Latest release](https://img.shields.io/github/v/release/OWNER/REPO?label=latest&color=2ea44f)](../../releases/latest)
[![Downloads](https://img.shields.io/github/downloads/OWNER/REPO/total?color=blue)](../../releases)
[![Build](https://img.shields.io/github/actions/workflow/status/OWNER/REPO/release.yml?label=build)](../../actions)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS-lightgrey)

</div>

---

## ⬇️ Download

| Your computer | Get it |
| --- | --- |
| 🪟 **Windows 10 / 11** | [**Installer (.exe)**](../../releases/latest/download/YouTubeDownloader-Setup.exe) · [Portable .exe](../../releases/latest/download/YouTubeDownloader-Windows-portable.exe) |
| 🍎 **Mac – Apple Silicon** (M1, M2, M3, M4…) | [**Download .dmg**](../../releases/latest/download/YouTubeDownloader-macOS-arm64.dmg) |
| 🍎 **Mac – Intel** | [**Download .dmg**](../../releases/latest/download/YouTubeDownloader-macOS-intel.dmg) |

> **Which Mac do I have?** Click the  menu → **About This Mac**. If the *Chip* line says **Apple M…**, choose *Apple Silicon*. If it says **Intel**, choose *Intel*.

### 🍎 Easiest Mac install (one line, no warnings)

Open **Terminal** and paste:

```bash
curl -fsSL https://github.com/OWNER/REPO/releases/latest/download/install-mac.sh | bash
```

It picks the right version for your Mac, checks the download's checksum, installs the app into *Applications*, and offers to install the helper tools. Because it downloads with `curl`, macOS doesn't show the "unidentified developer" warning.

<details>
<summary><b>First launch: "Windows protected your PC" / "can't be opened" warnings</b></summary>

The app is open source but isn't signed with a paid code-signing certificate, so the first launch may show a warning:

- **Windows (SmartScreen):** click **More info → Run anyway**.
- **Mac (if you used the .dmg):** drag the app to *Applications*, try to open it, then go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway**. (Using the one-line Terminal install above avoids this entirely.)

</details>

---

## ✨ Features

- 🎵 **MP3** (128–320 kbps) or 🎞️ **MP4** (360p up to 1080p, H.264 so it plays everywhere)
- 📋 One-click **Paste** button, progress bar with speed and ETA
- 📁 **Playlists** saved into their own folder, numbered in order
- ⚡ **Fast mode** — uses [aria2](https://aria2.github.io/) (16 parallel connections) when it's installed
- 🔧 **Install missing components** button sets up ffmpeg, Deno and aria2 for you
- 🔄 **Built-in updater** — checks this repository's Releases and updates itself
- 🔒 Updates are verified with a **SHA-256 checksum** before they're installed

## 🚀 How to use

1. Install the app (see above) and open it.
2. Copy a YouTube link, click **Paste**.
3. Choose **MP4** or **MP3**, then the quality.
4. Click **Download**. When it finishes, click **Open folder**.

The first time, if you see **Install missing components**, click it. The app needs three small helpers:

| Helper | Why | Windows | Mac |
| --- | --- | --- | --- |
| **ffmpeg** | Converts to MP3 and merges video + audio | `winget install Gyan.FFmpeg` | `brew install ffmpeg` |
| **Deno** | YouTube now requires a JavaScript runtime | `winget install DenoLand.Deno` | `brew install deno` |
| **aria2** *(optional)* | Much faster downloads | `winget install aria2.aria2` | `brew install aria2` |

> On Mac, the button and the one-line installer use [Homebrew](https://brew.sh). If you don't have it, install it first.

## 🔄 Updates

Installed copies check for a new release a moment after launch (and when you click **Check for updates**). If one is found, you're asked before anything happens.

| | What happens |
| --- | --- |
| 🪟 **Windows (installed)** | Downloads the new `Setup.exe`, verifies it, installs silently, and reopens the app. |
| 🍎 **Mac (in a writable Applications folder)** | Downloads the new app, verifies it, swaps it in place, and reopens it. |
| 📦 **Portable / from source** | Opens the Releases page so you can grab the new version. |

Updates are only installed if the release includes a matching `.sha256` file and the download matches it.

## 🛠️ Troubleshooting

<details>
<summary><b>Downloads fail or only low quality shows up</b></summary>

YouTube changes often. Make sure **Deno** is installed (use *Install missing components*), and update the downloader engine if you run from source: `pip install -U "yt-dlp[default]"`. Installed copies get a fresh engine with every new release.
</details>

<details>
<summary><b>"ffmpeg not found" even though I installed it</b></summary>

Close and reopen the app. It also searches the usual install folders (WinGet, Homebrew, Scoop, Chocolatey), so a PATH problem alone shouldn't stop it. Run `YouTubeDownloader --check` from a terminal to see what it finds.
</details>

<details>
<summary><b>Speed is lower than my internet plan</b></summary>

Install **aria2** (optional helper above) to turn on Fast mode. Remember 40 Mbps ≈ 5 MB/s, and Wi-Fi is often the real limit — try a cable to compare.
</details>

---

## 👩‍💻 For maintainers

### Publish a release

```bash
git tag v1.0.0
git push origin v1.0.0
```

That's it. GitHub Actions builds everything and publishes a Release with these files:

| File | For |
| --- | --- |
| `YouTubeDownloader-Setup.exe` + `.sha256` | Windows installer (also used by the in-app updater) |
| `YouTubeDownloader-Windows-portable.exe` | Windows, no install |
| `YouTubeDownloader-macOS-arm64.dmg` / `.zip` + `.zip.sha256` | Mac, Apple Silicon |
| `YouTubeDownloader-macOS-intel.dmg` / `.zip` + `.zip.sha256` | Mac, Intel |
| `install-mac.sh` | The one-line Mac installer |

```mermaid
flowchart LR
    A["git tag v1.2.0<br/>git push"] --> B[GitHub Actions]
    B --> C["Windows<br/>exe + Setup.exe"]
    B --> D["Mac Apple Silicon<br/>app + dmg + zip"]
    B --> E["Mac Intel<br/>app + dmg + zip"]
    C --> F[GitHub Release]
    D --> F
    E --> F
    F --> G["Installed apps see the new<br/>release and update themselves"]
```

The version number comes from the tag (`v1.2.0` → `1.2.0`), and the repository name is stamped into the app automatically — nothing to edit per release.

> ⚠️ The repository must be **public** for the in-app updater (it reads the Releases API without logging in). Builds on GitHub's Intel Mac runner (`macos-15-intel`) will stop being available around August 2027; after that, drop the `intel` entry from `.github/workflows/release.yml`.

### Run from source

```bash
pip install -r requirements.txt
python ytdl.py
```

### Build locally

| | Command |
| --- | --- |
| Windows | double-click `build_windows.bat` (installs what's missing, then builds `dist\YouTubeDownloader.exe`) |
| Mac | `pip install pyinstaller "yt-dlp[default]"` then `pyinstaller --windowed --onedir --name YouTubeDownloader --collect-all yt_dlp --collect-all yt_dlp_ejs ytdl.py` |

Local builds aren't linked to a repository, so *Check for updates* is disabled in them. Official release builds are.

### Project layout

```
ytdl.py                       the whole app (GUI, downloader, updater, component installer)
installer/installer.iss       Windows installer (Inno Setup)
install-mac.sh                one-line Mac installer (published with each release)
scripts/stamp_version.py      writes the version + repo into the app at build time
build_windows.bat             optional local Windows build
.github/workflows/release.yml builds and publishes everything when you push a tag
```

### Want zero security warnings?

Signing removes the SmartScreen / Gatekeeper prompts, but requires paid certificates: a code-signing certificate for Windows, and an Apple Developer account (notarization) for Mac. The workflow is set up so signing steps can be added later.

---

## ⚖️ Legal

Only download videos you own, that are freely licensed, or that you otherwise have permission to save. Downloading may violate YouTube's Terms of Service; you are responsible for how you use this tool. This project isn't affiliated with YouTube or Google.

Released under the [MIT License](LICENSE).
