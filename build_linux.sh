#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

APP_NAME="YouTubeDownloader"
DISPLAY_NAME="YouTube Downloader"
VERSION="${1:-0.0.0}"
REPO="${2:-pablosol2389-art/youtube-downloader}"

say() { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

mkdir -p build
PYTHON="${PYTHON:-build/venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
  python3 -m venv build/venv || fail "Python venv support is missing. Install python3-venv or python3-full."
fi
"$PYTHON" -m pip install --upgrade pip pyinstaller "yt-dlp[default]"
"$PYTHON" scripts/stamp_version.py "$VERSION" "$REPO"

say "Building Linux executable..."
"$PYTHON" -m PyInstaller --noconfirm --clean --onefile --name "$APP_NAME" \
  --collect-all yt_dlp --collect-all yt_dlp_ejs ytdl.py

mkdir -p release-assets
APPDIR="build/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" \
  "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
  "$APPDIR/usr/share/icons/hicolor/scalable/apps"

install -m 0755 "dist/$APP_NAME" "$APPDIR/usr/bin/$APP_NAME"
install -m 0644 assets/youtube-downloader.desktop "$APPDIR/usr/share/applications/youtube-downloader.desktop"
install -m 0644 assets/youtube-downloader.svg "$APPDIR/youtube-downloader.svg"
install -m 0644 assets/youtube-downloader.svg "$APPDIR/usr/share/icons/hicolor/scalable/apps/youtube-downloader.svg"
cp assets/youtube-downloader.svg "$APPDIR/.DirIcon"
ln -s usr/bin/"$APP_NAME" "$APPDIR/AppRun"
chmod 0755 "$APPDIR/AppRun"

cat > "$APPDIR/$APP_NAME.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=YouTube Downloader
Comment=Download YouTube videos and playlists
Exec=YouTubeDownloader
Icon=youtube-downloader
Categories=AudioVideo;Network;
Terminal=false
EOF

ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) APPIMAGE_ARCH="x86_64" ;;
  aarch64|arm64) APPIMAGE_ARCH="aarch64" ;;
  *) APPIMAGE_ARCH="$ARCH" ;;
esac

if [ -n "${APPIMAGETOOL:-}" ] && [ -x "$APPIMAGETOOL" ]; then
  say "Building AppImage..."
  APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" "$APPDIR" "release-assets/YouTubeDownloader-Linux-$APPIMAGE_ARCH.AppImage"
elif command -v appimagetool >/dev/null 2>&1; then
  say "Building AppImage..."
  APPIMAGE_EXTRACT_AND_RUN=1 appimagetool "$APPDIR" "release-assets/YouTubeDownloader-Linux-$APPIMAGE_ARCH.AppImage"
fi

say "Building portable archive..."
tar -C "$APPDIR" -cJf "release-assets/YouTubeDownloader-Linux-$APPIMAGE_ARCH.tar.xz" .

if command -v dpkg-deb >/dev/null 2>&1; then
  say "Building Debian package..."
  mkdir -p build/deb/opt/youtube-downloader build/deb/usr/bin build/deb/usr/share/applications build/deb/usr/share/icons/hicolor/scalable/apps
  install -m 0755 "dist/$APP_NAME" build/deb/opt/youtube-downloader/YouTubeDownloader
  install -m 0644 assets/youtube-downloader.desktop build/deb/usr/share/applications/youtube-downloader.desktop
  sed -i 's/^Exec=.*/Exec=youtube-downloader/' build/deb/usr/share/applications/youtube-downloader.desktop
  install -m 0644 assets/youtube-downloader.svg build/deb/usr/share/icons/hicolor/scalable/apps/youtube-downloader.svg
  ln -sf /opt/youtube-downloader/YouTubeDownloader build/deb/usr/bin/youtube-downloader
  mkdir -p build/deb/DEBIAN
  cat > build/deb/DEBIAN/control <<EOF
Package: youtube-downloader
Version: $VERSION
Section: video
Priority: optional
Architecture: $(dpkg --print-architecture)
Depends: ffmpeg, python3-tk (>= 3.8)
Maintainer: pablosol2389-art <noreply@github.com>
Description: Download YouTube videos and playlists
 A desktop application powered by yt-dlp.
EOF
  dpkg-deb --build build/deb "release-assets/YouTubeDownloader-Linux-$APPIMAGE_ARCH.deb"
fi

if command -v fpm >/dev/null 2>&1; then
  say "Building RPM package..."
  fpm -s dir -t rpm -n youtube-downloader -v "$VERSION" \
    --architecture "$ARCH" \
    --description "A desktop application for downloading YouTube videos and playlists" \
    --depends ffmpeg \
    build/deb/opt/youtube-downloader=/opt/youtube-downloader \
    build/deb/usr/bin/youtube-downloader=/usr/bin/youtube-downloader \
    build/deb/usr/share/applications/youtube-downloader.desktop=/usr/share/applications/youtube-downloader.desktop \
    build/deb/usr/share/icons/hicolor/scalable/apps/youtube-downloader.svg=/usr/share/icons/hicolor/scalable/apps/youtube-downloader.svg
  rpm_file="$(find . -maxdepth 1 -type f -name '*.rpm' -print -quit)"
  if [ -n "$rpm_file" ]; then
    mv "$rpm_file" "release-assets/YouTubeDownloader-Linux-$APPIMAGE_ARCH.rpm"
  fi
fi

say "Creating SHA-256 checksums..."
cd release-assets
sha256sum YouTubeDownloader-Linux-* > SHA256SUMS
