#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "Usage: $0 <arm64|intel> <output-directory>" >&2
  exit 2
fi

ARCH="$1"
OUTPUT="$2"
case "$ARCH" in
  arm64) TARGET_ARCH="arm64" ;;
  intel) TARGET_ARCH="x86_64" ;;
  *) echo "Unsupported macOS architecture: $ARCH" >&2; exit 2 ;;
esac

[ "$(uname -s)" = "Darwin" ] || { echo "This build script requires macOS." >&2; exit 1; }
[ "$(uname -m)" = "$TARGET_ARCH" ] || {
  echo "Expected a $TARGET_ARCH runner, got $(uname -m)." >&2
  exit 1
}

FFMPEG_VERSION="8.1.2"
FFMPEG_SHA256="464beb5e7bf0c311e68b45ae2f04e9cc2af88851abb4082231742a74d97b524c"
LAME_VERSION="3.100"
LAME_SHA256="ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e"
DENO_VERSION="2.9.9"
DENO_TARGET="aarch64-apple-darwin"
DENO_SHA256="09a92f9c78ae8f6215631156dd5585f038aa81f9e20d185d6f8a7dcfe925e17f"
if [ "$ARCH" = "intel" ]; then
  DENO_TARGET="x86_64-apple-darwin"
  DENO_SHA256="a9b39ef1fb1839eb3a5c37573f3967ce43be4ea0cc0592cacec7a924b2f9e6cb"
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PREFIX="$WORK/install"
mkdir -p "$PREFIX" "$OUTPUT/licenses"

download_verified() {
  url="$1"
  path="$2"
  expected="$3"
  curl -fL --retry 3 "$url" -o "$path"
  actual="$(shasum -a 256 "$path" | awk '{print $1}')"
  if [ "$actual" != "$expected" ]; then
    echo "SHA-256 mismatch for $url" >&2
    echo "  expected: $expected" >&2
    echo "  actual:   $actual" >&2
    exit 1
  fi
}

LAME_ARCHIVE="$WORK/lame-$LAME_VERSION.tar.gz"
download_verified \
  "https://downloads.sourceforge.net/project/lame/lame/$LAME_VERSION/lame-$LAME_VERSION.tar.gz" \
  "$LAME_ARCHIVE" "$LAME_SHA256"
tar -xzf "$LAME_ARCHIVE" -C "$WORK"
sed -i '' '/^lame_init_old$/d' "$WORK/lame-$LAME_VERSION/include/libmp3lame.sym"

(
  cd "$WORK/lame-$LAME_VERSION"
  sed '/^lame_init_old$/d' include/libmp3lame.sym > include/libmp3lame.sym.tmp
  mv include/libmp3lame.sym.tmp include/libmp3lame.sym
  CFLAGS="-O2 -mmacosx-version-min=12.0" \
    LDFLAGS="-mmacosx-version-min=12.0" \
    ./configure --prefix="$PREFIX" --disable-debug --disable-frontend \
      --enable-shared --disable-static
  make -j"$(sysctl -n hw.ncpu)"
  make install
)

FFMPEG_ARCHIVE="$WORK/ffmpeg-$FFMPEG_VERSION.tar.xz"
download_verified \
  "https://ffmpeg.org/releases/ffmpeg-$FFMPEG_VERSION.tar.xz" \
  "$FFMPEG_ARCHIVE" "$FFMPEG_SHA256"
tar -xf "$FFMPEG_ARCHIVE" -C "$WORK"

(
  cd "$WORK/ffmpeg-$FFMPEG_VERSION"
  ./configure \
    --prefix="$PREFIX" \
    --disable-debug \
    --disable-doc \
    --disable-autodetect \
    --disable-gpl \
    --disable-nonfree \
    --disable-version3 \
    --enable-static \
    --disable-shared \
    --enable-libmp3lame \
    --enable-ffmpeg \
    --enable-ffprobe \
    --pkg-config-flags=--static \
    --extra-cflags="-O2 -mmacosx-version-min=12.0 -I$PREFIX/include" \
    --extra-ldflags="-mmacosx-version-min=12.0 -L$PREFIX/lib"
  make -j"$(sysctl -n hw.ncpu)"
  make install
)

LAME_DYLIB="$(find "$PREFIX/lib" -maxdepth 1 -name 'libmp3lame*.dylib' -print -quit)"
[ -n "$LAME_DYLIB" ] || { echo "The LAME dynamic library was not built." >&2; exit 1; }
LAME_NAME="$(basename "$LAME_DYLIB")"
LAME_LOAD_PATH="$(otool -L "$PREFIX/bin/ffmpeg" | awk '/libmp3lame/ {print $1; exit}')"
[ -n "$LAME_LOAD_PATH" ] || { echo "FFmpeg is not linked to LAME." >&2; exit 1; }

install_name_tool -id "@executable_path/$LAME_NAME" "$LAME_DYLIB"
install_name_tool -change "$LAME_LOAD_PATH" "@executable_path/$LAME_NAME" "$PREFIX/bin/ffmpeg"
cp "$PREFIX/bin/ffmpeg" "$OUTPUT/ffmpeg"
cp "$PREFIX/bin/ffprobe" "$OUTPUT/ffprobe"
cp "$LAME_DYLIB" "$OUTPUT/$LAME_NAME"
chmod +x "$OUTPUT/ffmpeg" "$OUTPUT/ffprobe"

DENO_URL="https://github.com/denoland/deno/releases/download/v$DENO_VERSION/deno-$DENO_TARGET.zip"
curl -fL --retry 3 "$DENO_URL" -o "$WORK/deno.zip"
curl -fsSL "$DENO_URL.sha256sum" -o "$WORK/deno.zip.sha256sum"
DENO_EXPECTED="$(awk '{print $1}' "$WORK/deno.zip.sha256sum" | head -n 1)"
DENO_ACTUAL="$(shasum -a 256 "$WORK/deno.zip" | awk '{print $1}')"
[ "$DENO_EXPECTED" = "$DENO_SHA256" ] && [ "$DENO_ACTUAL" = "$DENO_SHA256" ] || {
  echo "Deno archive checksum mismatch." >&2
  exit 1
}
ditto -x -k "$WORK/deno.zip" "$WORK/deno"
cp "$WORK/deno/deno" "$OUTPUT/deno"
chmod +x "$OUTPUT/deno"

cp "$WORK/ffmpeg-$FFMPEG_VERSION/COPYING.LGPLv2.1" "$OUTPUT/licenses/FFmpeg-LGPL-2.1.txt"
cp "$WORK/lame-$LAME_VERSION/COPYING" "$OUTPUT/licenses/LAME-LGPL-2.0.txt"
cp "$WORK/lame-$LAME_VERSION/LICENSE" "$OUTPUT/licenses/LAME-LICENSE.txt"
curl -fsSL "https://raw.githubusercontent.com/denoland/deno/v$DENO_VERSION/LICENSE.md" \
  -o "$OUTPUT/licenses/Deno-MIT.txt"
cat > "$OUTPUT/licenses/SOURCES.txt" <<EOF
FFmpeg $FFMPEG_VERSION source:
https://ffmpeg.org/releases/ffmpeg-$FFMPEG_VERSION.tar.xz
SHA-256: $FFMPEG_SHA256

LAME $LAME_VERSION source:
https://downloads.sourceforge.net/project/lame/lame/$LAME_VERSION/lame-$LAME_VERSION.tar.gz
SHA-256: $LAME_SHA256

Deno $DENO_VERSION:
https://github.com/denoland/deno/releases/tag/v$DENO_VERSION
EOF

"$OUTPUT/ffmpeg" -hide_banner -encoders 2>/dev/null | grep -q libmp3lame
"$OUTPUT/ffmpeg" -hide_banner -y -f lavfi -i "sine=frequency=1000:duration=1" \
  -c:a libmp3lame -q:a 4 "$WORK/smoke-test.mp3"
"$OUTPUT/ffprobe" -v error -show_entries format=format_name \
  -of default=nw=1 "$WORK/smoke-test.mp3" | grep -q mp3
"$OUTPUT/deno" --version >/dev/null
