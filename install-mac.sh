#!/usr/bin/env bash
# YouTube Downloader - one-line installer for macOS.
#
#   curl -fsSL https://github.com/pablosol2389-art/youtube-downloader/releases/latest/download/install-mac.sh | bash
#
# Downloads the newest release for your Mac (Apple Silicon or Intel), checks its SHA-256,
# installs it into Applications, and installs the helper tools (ffmpeg and deno)
# with Homebrew. Because it downloads with curl, macOS does not flag the app as "from the internet",
# so there is no Gatekeeper warning.
set -euo pipefail

REPO="pablosol2389-art/youtube-downloader"
APP_NAME="YouTube Downloader.app"

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || fail "This installer is for macOS only."

case "$(uname -m)" in
  arm64)  ARCH="arm64" ;;
  x86_64) ARCH="intel" ;;
  *)      fail "Unsupported processor: $(uname -m)" ;;
esac

# Where to install: /Applications if we can write there, otherwise ~/Applications.
DEST="/Applications"
if [ ! -w "$DEST" ]; then
  DEST="$HOME/Applications"
  mkdir -p "$DEST"
fi

BASE="https://github.com/$REPO/releases/latest/download"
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

# Helper tools (Homebrew is the usual way to get them on a Mac).
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
MISSING=""
for tool in ffmpeg deno; do
  command -v "$tool" >/dev/null 2>&1 || MISSING="$MISSING $tool"
done
MISSING="${MISSING# }"

if [ -n "$MISSING" ]; then
  if command -v brew >/dev/null 2>&1; then
    say "Installing helper tools with Homebrew: $MISSING"
    # shellcheck disable=SC2086  # word splitting is intended
    HOMEBREW_NO_AUTO_UPDATE=1 brew install $MISSING || echo "Some helper tools couldn't be installed. You can retry with: brew install ffmpeg deno"
  else
    echo
    say "Almost done - one more step:"
    echo "  The app needs ffmpeg and deno."
    echo "  Install Homebrew from https://brew.sh, then run:  brew install ffmpeg deno"
  fi
fi

echo
say "Installed: $DEST/$APP_NAME"
open "$DEST/$APP_NAME"
