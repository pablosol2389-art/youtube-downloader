#!/usr/bin/env bash
# YouTube Downloader - one-line installer for macOS.
#
#   curl -fsSL https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/install-mac.sh | bash
#
# Downloads the newest Apple Silicon release or the legacy Intel release, checks its SHA-256,
# and installs the app with FFmpeg and Deno already included. Because it downloads with curl,
# macOS does not flag the app as "from the internet", so there is no Gatekeeper warning.
set -euo pipefail

REPO="pablosol2389-art/youtube-downloader"
APP_NAME="YouTube Downloader.app"

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || fail "This installer is for macOS only."

case "$(uname -m)" in
  arm64)
    ARCH="arm64"
    BASE="https://github.com/$REPO/releases/latest/download"
    ;;
  x86_64)
    ARCH="intel"
    BASE="https://github.com/$REPO/releases/download/v1.0.0"
    say "Intel Macs are limited to the legacy v1.0.0 release."
    ;;
  *)      fail "Unsupported processor: $(uname -m)" ;;
esac

# Where to install: /Applications if we can write there, otherwise ~/Applications.
DEST="/Applications"
if [ ! -w "$DEST" ]; then
  DEST="$HOME/Applications"
  mkdir -p "$DEST"
fi

ZIP="YouTubeDownloader-macOS-$ARCH.zip"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

say "Downloading YouTube Downloader ($ARCH)..."
curl -fL --progress-bar -o "$TMP/$ZIP" "$BASE/$ZIP" || fail "Download failed. Does the project have a published release yet?"
curl -fsSL -o "$TMP/$ZIP.sha256" "$BASE/$ZIP.sha256" || fail "Couldn't download the checksum file."

say "Verifying download..."
EXPECTED="$(awk '{print $1}' "$TMP/$ZIP.sha256" | head -n 1)"
ACTUAL="$(shasum -a 256 "$TMP/$ZIP" | awk '{print $1}')"
[ -n "$EXPECTED" ] && [ "$EXPECTED" = "$ACTUAL" ] || fail "Checksum mismatch - the download is corrupt or was tampered with. Nothing was installed."

say "Installing to $DEST..."
mkdir "$TMP/extracted"
ditto -x -k "$TMP/$ZIP" "$TMP/extracted"
[ -d "$TMP/extracted/$APP_NAME" ] || fail "The download didn't contain $APP_NAME."
osascript -e 'tell application "YouTube Downloader" to quit' >/dev/null 2>&1 || true
rm -rf "${DEST:?}/$APP_NAME"
ditto "$TMP/extracted/$APP_NAME" "$DEST/$APP_NAME"
xattr -dr com.apple.quarantine "$DEST/$APP_NAME" 2>/dev/null || true

echo
say "Installed: $DEST/$APP_NAME"
open "$DEST/$APP_NAME"
