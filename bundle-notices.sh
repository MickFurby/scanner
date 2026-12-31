#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
out="build/ScanSnap Native.app/Contents/Resources/Licenses"
mkdir -p "$out"
sane="$(cat ix2500-native-prefix)/../sane-backends-1.4.0"
usb=$(brew --prefix libusb)
png=$(brew --prefix libpng)
jpeg=$(brew --prefix jpeg-turbo)
copy_notice() {
  test -s "$1" || { echo "Missing notice for $2" >&2; exit 1; }
  cp "$1" "$out/$2"
  cmp "$1" "$out/$2"
}
copy_notice LICENSE GPL-3.0.txt
copy_notice "$sane/COPYING" SANE-COPYING.txt
copy_notice "$sane/LICENSE" SANE-LICENSE.txt
copy_notice "$sane/AUTHORS" SANE-AUTHORS.txt
copy_notice "$usb/COPYING" libusb-COPYING.txt
copy_notice "$usb/AUTHORS" libusb-AUTHORS.txt
copy_notice "$png/LICENSE" libpng-LICENSE.txt
copy_notice "$jpeg/share/doc/libjpeg-turbo/LICENSE.md" jpeg-turbo-LICENSE.md
copy_notice "$jpeg/share/doc/libjpeg-turbo/README.ijg" README.ijg
copy_notice NOTICES.md NOTICES.md

# Use the installed keg versions, never a receipt containing local paths.
{
  echo "sane-backends 1.4.0 with ix2500.patch"
  for package in libusb libpng jpeg-turbo; do
    version=$(cd "$(brew --prefix "$package")" && basename "$(pwd -P)")
    printf '%s %s\n' "$package" "$version"
  done
} > "$out/versions.txt"
cat "$out/versions.txt"
