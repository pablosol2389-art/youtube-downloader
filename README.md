<div align="center">

# YouTube Downloader

**Paste a link. Pick MP3 or MP4. Done.**
A simple desktop app for Windows and macOS, powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp), with easy installers.

[![Latest release](https://img.shields.io/github/v/release/pablosol2389-art/youtube-downloader?label=latest&color=2ea44f)](https://github.com/pablosol2389-art/youtube-downloader/releases/latest)
[![Latest release downloads](https://img.shields.io/github/downloads/pablosol2389-art/youtube-downloader/latest/total.svg?color=blue)](https://github.com/pablosol2389-art/youtube-downloader/releases/latest)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS-lightgrey)

</div>

---

## Download

| Your computer | Get it |
| --- | --- |
| **Windows 10 / 11** | [**Installer (.exe)**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Setup.exe) · [Portable .exe](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-Windows-portable.exe) |
| **Mac - Apple Silicon** (M1, M2, M3, M4…) | [**Download .dmg**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-macOS-arm64.dmg) |
| **Mac - Intel** | [**Download .dmg**](https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/YouTubeDownloader-macOS-intel.dmg) |

> **Which Mac do I have?** Open the Apple menu and choose **About This Mac**. If the *Chip* line says **Apple M…**, choose *Apple Silicon*. If it says **Intel**, choose *Intel*.

### Easy Mac install

Open **Terminal** and paste:

```bash
curl -fsSL https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/install-mac.sh | bash
```

The installer selects the version for your Mac, verifies the download checksum, and installs the app into *Applications*. The official Mac app includes FFmpeg, ffprobe, and Deno, so Homebrew and separate helper-tool installs are not required.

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

| Helper | Why | Windows | Mac |
| --- | --- | --- | --- |
| **ffmpeg** | Converts to MP3 and merges video + audio | `winget install Gyan.FFmpeg` | `brew install ffmpeg` |
| **Deno** | YouTube now requires a JavaScript runtime | `winget install DenoLand.Deno` | `brew install deno` |

The app bundles FFmpeg 8.1.2 with LAME 3.100 and Deno 2.9.9. Their license texts and source links are included in the Mac app under `Contents/Resources/ThirdPartyLicenses`.

## Updates

There is no in-app updater yet. To update, download the latest installer from the [Releases page](https://github.com/pablosol2389-art/youtube-downloader/releases/latest) and run it. macOS downloads from the Terminal installer are checked against a SHA-256 checksum.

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
