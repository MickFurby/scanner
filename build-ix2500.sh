#!/bin/sh
set -eu
cd "$(dirname "$0")"
root=$PWD
archive=sane-backends-1.4.0.tar.gz
digest=f99205c903dfe2fb8990f0c531232c9a00ec9c2c66ac7cb0ce50b4af9f407a72
if [ ! -f "$archive" ]; then
  curl -fL --max-time 120 -o "$archive.part" "https://gitlab.com/-/project/429008/uploads/843c156420e211859e974f78f64c3ea3/$archive"
  mv "$archive.part" "$archive"
fi
printf '%s  %s\n' "$digest" "$archive" | shasum -a 256 -c -
command -v pkg-config >/dev/null || { echo 'Install pkgconf with brew install pkgconf first.' >&2; exit 1; }
export PKG_CONFIG_PATH="$(brew --prefix libusb)/lib/pkgconfig:$(brew --prefix libpng)/lib/pkgconfig:${PKG_CONFIG_PATH:-}"
pkg-config --exists libusb-1.0 libpng || { echo 'Missing libusb or libpng' >&2; exit 1; }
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
make -j4
make install
conf="$prefix/etc/sane.d"
mkdir -p "$conf"
printf 'fujitsu\n' > "$conf/dll.conf"
printf '# ScanSnap iX2500\nusb 0x05ca 0x031a\n' > "$conf/fujitsu.conf"
"$prefix/bin/scanimage" -V
strings "$prefix"/lib/sane/libsane-fujitsu*.so | grep 'skipping unsupported USB lamp'
printf '%s\n' "$prefix" > "$root/ix2500-prefix"
echo 'Local build complete. No scan was requested.'
