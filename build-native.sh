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
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
</dict></plist>
PLIST
sh bundle-usb.sh
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Scanner" --self-test
"$app/Contents/MacOS/Scanner" --demo --test-preview
