#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
app="build/ScanSnap Native.app"
mkdir -p "$app/Contents/MacOS"
xcrun swiftc -O -swift-version 5 -parse-as-library -target arm64-apple-macosx14.0 \
  -module-cache-path "$PWD/build/modules" Native.swift USB.swift Editing.swift Imaging.swift NativeTests.swift -o "$app/Contents/MacOS/Scanner"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Scanner</string>
<key>CFBundleIdentifier</key><string>local.scansnap.native.preview</string>
<key>CFBundleName</key><string>ScanSnap Native</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>2.0.0</string>
<key>CFBundleVersion</key><string>2.0.0</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
</dict></plist>
PLIST
sh bundle-usb.sh
sh bundle-notices.sh
# The helper and libraries may have higher deployment targets than Swift.
minimum=14.0
brew_root=$(brew --prefix)
for binary in "$app"/Contents/MacOS/* "$app"/Contents/Frameworks/*; do
  lipo "$binary" -verify_arch arm64
  otool -arch arm64 -L "$binary" | sed -n '2,$s/^[[:space:]]*\(.*\) (compatibility .*/\1/p' |
  while IFS= read -r dependency; do
    case "$dependency" in
      /System/Library/*|/usr/lib/*) ;;
      @loader_path/*)
        test -f "$(dirname "$binary")/${dependency#@loader_path/}" || {
          echo "Missing bundled library for $(basename "$binary")" >&2
          exit 1
        } ;;
      *) echo "Unresolved dependency for $(basename "$binary")" >&2; exit 1 ;;
    esac
  done
  target=$(otool -arch arm64 -l "$binary" | awk '$1 == "minos" || $1 == "version" && previous == "LC_VERSION_MIN_MACOSX" {print $2; exit} $1 == "cmd" {previous = $2}')
  test -n "$target" || { echo 'Unknown deployment target.' >&2; exit 1; }
  minimum=$(printf '%s\n' "$minimum" "$target" | sort -V | tail -1)
  # Inspect all bytes, including load commands and debug tables.
  if LC_ALL=C grep -aqF -e "$HOME/" -e "$brew_root/" -e "/ix-build." "$binary"; then
    echo "Local build path in $(basename "$binary")." >&2
    exit 1
  else
    test "$?" -eq 1 || exit 1
  fi
done
plutil -replace LSMinimumSystemVersion -string "$minimum" "$app/Contents/Info.plist"
echo "Minimum macOS $minimum"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Scanner" --self-test
"$app/Contents/MacOS/Scanner" --demo --test-preview
