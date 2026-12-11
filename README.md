<div align="center">

# YouTube Downloader

**Paste a link. Pick MP3 or MP4. Done.**
A simple desktop app for Windows, macOS, and Linux, powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp), with easy installers.

[![Latest release](https://img.shields.io/github/v/release/pablosol2389-art/youtube-downloader?label=latest&color=2ea44f)](https://github.com/pablosol2389-art/youtube-downloader/releases/latest)
[![Latest release downloads](https://img.shields.io/github/downloads/pablosol2389-art/youtube-downloader/latest/total.svg?color=blue)](https://github.com/pablosol2389-art/youtube-downloader/releases/latest)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

</div>

---

## Download

| Your computer | Get it |
| --- | --- |
| **Windows 10 / 11** | [**Installer (.exe)**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Setup.exe) · [Portable .exe](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Windows-portable.exe) |
| **Mac - Apple Silicon** (M1, M2, M3, M4…) | [**Download .dmg**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-macOS-arm64.dmg) |
| **Mac - Intel (legacy)** | [**Download v1.0.0 .dmg**](https://github.com/pablosol2389-art/youtube-downloader/releases/download/v1.0.0/YouTubeDownloader-macOS-intel.dmg) |
| **Linux - 64-bit Intel/AMD** | [**AppImage**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-x86_64.AppImage) · [.deb](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-x86_64.deb) · [.rpm](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-x86_64.rpm) · [.tar.xz](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-x86_64.tar.xz) |
| **Linux - ARM64** | [**AppImage**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-aarch64.AppImage) · [.deb](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-aarch64.deb) · [.rpm](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-aarch64.rpm) · [.tar.xz](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Linux-aarch64.tar.xz) |

> **Which Mac do I have?** Open the Apple menu and choose **About This Mac**. If the *Chip* line says **Apple M…**, choose *Apple Silicon*. Intel Macs can use the legacy v1.0.0 release; newer releases are Apple Silicon only.

### Easy Mac install

Open **Terminal** and paste:

```bash
curl -fsSL https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/install-mac.sh | bash
```

The installer selects the latest Apple Silicon build or the legacy v1.0.0 Intel build, verifies the download checksum, and installs the app into *Applications*. Newer releases support Apple Silicon only. The official Mac app includes FFmpeg, ffprobe, and Deno, so Homebrew and separate helper-tool installs are not required.

### Easy Linux AppImage install

Open a terminal and paste:

```bash
curl -fsSL https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/install-linux.sh | bash
```

The installer detects 64-bit Intel/AMD or ARM64 Linux, downloads the matching checksum-verified AppImage, and installs it under `~/.local/bin`.

<details>
<summary><b>First launch: "Windows protected your PC" / "can't be opened" warnings</b></summary>

The app is open source but is not signed with a paid code-signing certificate, so the first launch may show a warning:

- **Windows (SmartScreen):** click **More info**, then **Run anyway**.
- **Mac (if you used the .dmg):** drag the app to *Applications*, try to open it, then go to **System Settings > Privacy & Security**, scroll down, and click **Open Anyway**. The Terminal installer removes the quarantine flag after verifying the download.

</details>

---

## Features

- **MP3** (128–320 kbps) or **MP4** (360p up to 1080p, H.264)
- One-click **Paste** button and progress with speed and ETA
- Playlists saved into their own folder, numbered in order
- FFmpeg and Deno dependency checks with installation guidance

## How to use

1. Install the app (see above) and open it.
2. Copy a YouTube link, click **Paste**.
3. Choose **MP4** or **MP3**, then the quality.
4. Click **Download**. When it finishes, click **Open folder**.

The official Mac app includes FFmpeg and Deno. The Windows installer offers to install missing tools with WinGet. If you run from source or use a custom build, install the tools manually:

| Helper | Why | Windows | Mac | Linux |
| --- | --- | --- | --- | --- |
| **ffmpeg** | Converts to MP3 and merges video + audio | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` / `sudo dnf install ffmpeg` / `sudo pacman -S ffmpeg` |
| **Deno** | YouTube now requires a JavaScript runtime | `winget install DenoLand.Deno` | `brew install deno` | `curl -fsSL https://deno.land/install.sh \| sh` |

The app bundles FFmpeg 8.1.2 with LAME 3.100 and Deno 2.9.9. Their license texts and source links are included in the Mac app under `Contents/Resources/ThirdPartyLicenses`.

Linux source installs should use a virtual environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -U "yt-dlp[default]"
python ytdl.py
```

Linux AppImages may need executable permission and FUSE support:

```bash
chmod +x YouTubeDownloader-Linux-x86_64.AppImage
./YouTubeDownloader-Linux-x86_64.AppImage
```

If FUSE is unavailable, extract the AppImage with `--appimage-extract` and run `squashfs-root/AppRun`.

## Updates

The app shows its installed version and the latest GitHub release version when it starts. For supported official builds, it downloads the matching artifact in the background, verifies it against the release's SHA-256 checksum, and asks before installing and restarting. Download progress appears in the app, and a separate progress window stays visible while Windows installer/portable, macOS Apple Silicon, and Linux AppImage updates install and relaunch. Intel Mac users remain on the legacy v1.0.0 build; no newer Intel builds are published.

Linux `.deb` and `.rpm` installations open the matching package download; apply that update with your system's package manager. Running from source or another unsupported installation opens the Releases page so you can update manually.

## Troubleshooting

<details>
<summary><b>Downloads fail or only low quality shows up</b></summary>

YouTube changes often. Make sure **Deno** is installed, and update the downloader engine if you run from source: `pip install -U "yt-dlp[default]"`. Official release builds include the current downloader engine.
</details>

<details>
<summary><b>"ffmpeg not found" even though I installed it</b></summary>

Close and reopen the app. It also searches the usual install folders (WinGet, Homebrew, Scoop, Chocolatey), so a PATH problem alone shouldn't stop it. Run `YouTubeDownloader --check` from a terminal to see what it finds.
</details>

<details>
<summary><b>Speed is lower than my internet plan</b></summary>

Remember 40 Mbps is about 5 MB/s, and Wi-Fi may be the limiting factor. Try a wired connection to compare.
</details>

---

## Legal

Only download videos you own, that are freely licensed, or that you otherwise have permission to save. Downloading may violate YouTube's Terms of Service; you are responsible for how you use this tool. This project isn't affiliated with YouTube or Google.

Released under the [MIT License](LICENSE).
