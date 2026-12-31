#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
if [ ! -f ix2500-native-prefix ]; then
  echo 'Build the native backend first with sh build-ix2500.sh --native.' >&2
  exit 1
fi
prefix=$(cat ix2500-native-prefix)
contents="build/ScanSnap Native.app/Contents"
libs="$contents/Frameworks"
conf="$contents/Resources/sane.d"
mkdir -p "$libs" "$conf" "$contents/MacOS"
printf 'fujitsu\n' > "$conf/dll.conf"
printf 'usb 0x05ca 0x031a\n' > "$conf/fujitsu.conf"
cp "$prefix/bin/scanimage" "$contents/MacOS/scanimage"
cp -L "$prefix/lib/libsane.1.dylib" "$prefix/lib/sane/libsane-fujitsu.1.so" "$libs/"
for pair in libusb/libusb-1.0.0.dylib libpng/libpng16.16.dylib jpeg-turbo/libjpeg.8.dylib; do
  cp -L "$(brew --prefix "$(dirname "$pair")")/lib/$(basename "$pair")" "$libs/"
done
for binary in "$contents/MacOS/scanimage" "$libs/libsane.1.dylib" "$libs/libsane-fujitsu.1.so" \
              "$libs/libusb-1.0.0.dylib" "$libs/libpng16.16.dylib" "$libs/libjpeg.8.dylib"; do
  chmod u+w "$binary"
  name=$(basename "$binary")
  case "$name" in
    *.dylib) install_name_tool -id "@loader_path/$name" "$binary" ;;
  esac
  otool -L "$binary" | sed -n '2,$s/^[[:space:]]*\(.*\) (compatibility .*/\1/p' |
  while IFS= read -r dep; do
    case "$dep" in /System/*|/usr/lib/*|@loader_path/*) continue ;; esac
    target=$(basename "$dep")
    test -f "$libs/$target" || { echo "Missing $target" >&2; exit 1; }
    install_name_tool -change "$dep" "@loader_path/../Frameworks/$target" "$binary"
  done
  # All bundled dependencies now use loader-relative paths. Remove
  # redundant package-manager search paths and build-directory debug maps.
  otool -l "$binary" | awk '$1 == "cmd" {rpath = ($2 == "LC_RPATH")} rpath && $1 == "path" {print $2}' |
  while IFS= read -r path; do
    case "$path" in
      "$(brew --prefix)"/*) install_name_tool -delete_rpath "$path" "$binary" ;;
    esac
  done
  strip -S "$binary"
  codesign --force --sign - "$binary"
done
env -i "$contents/MacOS/scanimage" -V
