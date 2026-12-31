#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
umask 077
cd "$(dirname "$0")"
root=$PWD
for tool in brew pkg-config patch shasum make cc; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. See INSTALL.md." >&2; exit 1; }
done
pkg_path="$(brew --prefix libusb)/lib/pkgconfig:$(brew --prefix libpng)/lib/pkgconfig"
export PKG_CONFIG_PATH="$pkg_path${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
pkg-config --exists libusb-1.0 libpng || { echo 'Missing libusb or libpng' >&2; exit 1; }
archive=sane-backends-1.4.0.tar.gz
digest=f99205c903dfe2fb8990f0c531232c9a00ec9c2c66ac7cb0ce50b4af9f407a72
if [ ! -f "$archive" ]; then
  curl -fL --max-time 120 -o "$archive.part" "https://gitlab.com/-/project/429008/uploads/843c156420e211859e974f78f64c3ea3/$archive"
  printf '%s  %s\n' "$digest" "$archive.part" | shasum -a 256 -c -
  mv "$archive.part" "$archive"
else
  printf '%s  %s\n' "$digest" "$archive" | shasum -a 256 -c -
fi
brew_root=$(brew --prefix)
export CPPFLAGS="-I$brew_root/include ${CPPFLAGS:-}"
export LDFLAGS="-L$brew_root/lib ${LDFLAGS:-}"
work=$(mktemp -d "$root/ix-build.XXXXXX")
prefix="$work/local"
tar -xzf "$archive" -C "$work"
cd "$work/sane-backends-1.4.0"
patch -p1 < "$root/ix2500.patch"
export BACKENDS=fujitsu
./configure --prefix="$prefix" --sysconfdir="$prefix/etc" --enable-local-backends --with-usb=yes --without-gphoto2
grep -q '^#define HAVE_LIBPNG 1' include/sane/config.h || { echo 'PNG support missing' >&2; exit 1; }
grep -q '^#define HAVE_LIBUSB 1' include/sane/config.h || { echo 'USB support missing' >&2; exit 1; }
# Keep the installation prefix for the CLI. The native app sets both
# search paths explicitly and must not contain developer directory names.
if [ "${1:-}" = --native ]; then
  for file in backend/Makefile sanei/Makefile; do
    sed -i.bak 's|PATH_SANE_CONFIG_DIR=$(configdir)|PATH_SANE_CONFIG_DIR=/var/empty|g; /-DLIBDIR=/s|$(libdir)/sane|/var/empty|g' "$file"
  done
  grep -q 'DLIBDIR=.*var/empty' backend/Makefile
  grep -q 'PATH_SANE_CONFIG_DIR=/var/empty' sanei/Makefile
fi
make -j4
make install
conf="$prefix/etc/sane.d"
mkdir -p "$conf"
printf 'fujitsu\n' > "$conf/dll.conf"
printf '# ScanSnap iX2500\nusb 0x05ca 0x031a\n' > "$conf/fujitsu.conf"
"$prefix/bin/scanimage" -V
strings "$prefix"/lib/sane/libsane-fujitsu*.so | grep 'skipping unsupported USB lamp'
strings "$prefix"/lib/sane/libsane-fujitsu*.so | grep 'converted packed front BGR to RGB'
printf '%s\n' "$prefix" > "$work/ix2500-prefix"
if [ "${1:-}" = --native ]; then
  mv "$work/ix2500-prefix" "$root/ix2500-native-prefix"
else
  mv "$work/ix2500-prefix" "$root/ix2500-prefix"
fi
echo 'Local build complete. No scan was requested.'
