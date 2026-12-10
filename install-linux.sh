#!/usr/bin/env bash
# YouTube Downloader - Linux AppImage installer
set -euo pipefail

REPO="pablosol2389-art/youtube-downloader"
APP_NAME="YouTubeDownloader"
BASE="https://github.com/$REPO/releases/latest/download"

say() { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Linux" ] || fail "This installer is for Linux only."

case "$(uname -m)" in
  x86_64) ARCH="x86_64" ;;
  aarch64|arm64) ARCH="aarch64" ;;
  *) fail "Unsupported processor: $(uname -m)" ;;
esac

ASSET="YouTubeDownloader-Linux-$ARCH.AppImage"
DEST="$HOME/.local/bin"
mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

say "Downloading $ASSET..."
curl -fL --progress-bar -o "$TMP/$ASSET" "$BASE/$ASSET" || fail "The AppImage asset was not found in the latest release."
curl -fsSL -o "$TMP/SHA256SUMS" "$BASE/SHA256SUMS" || fail "Couldn't download the checksum file."

say "Verifying download..."
EXPECTED="$(awk -v n="$ASSET" '$2 == n {print $1}' "$TMP/SHA256SUMS" | head -n 1)"
ACTUAL="$(sha256sum "$TMP/$ASSET" | awk '{print $1}')"
[ -n "$EXPECTED" ] && [ "$EXPECTED" = "$ACTUAL" ] || fail "Checksum mismatch - nothing was installed."

install -m 0755 "$TMP/$ASSET" "$DEST/$APP_NAME"

mkdir -p "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/scalable/apps"
curl -fsSL -o "$HOME/.local/share/applications/youtube-downloader.desktop" \
  "https://raw.githubusercontent.com/$REPO/main/assets/youtube-downloader.desktop"
sed -i "s|^Exec=.*|Exec=$DEST/$APP_NAME|" "$HOME/.local/share/applications/youtube-downloader.desktop"
curl -fsSL -o "$HOME/.local/share/icons/hicolor/scalable/apps/youtube-downloader.svg" \
  "https://raw.githubusercontent.com/$REPO/main/assets/youtube-downloader.svg"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi

for tool in ffmpeg deno; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    case "$tool" in
      ffmpeg)
        echo "Missing ffmpeg. Install with:"
        echo "  Debian/Ubuntu: sudo apt install ffmpeg"
        echo "  Fedora/RHEL: sudo dnf install ffmpeg"
        echo "  Arch: sudo pacman -S ffmpeg"
        echo "  openSUSE: sudo zypper install ffmpeg"
        ;;
      deno)
        echo "Missing Deno. Install with:"
        echo "  curl -fsSL https://deno.land/install.sh | sh"
        ;;
    esac
  fi
done

say "Installed: $DEST/$APP_NAME"
say "Run it from your application menu or with: $DEST/$APP_NAME"
