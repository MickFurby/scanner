#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Build a user-local copy from this source release. No scanner access.
set -eu
umask 077
cd "$(dirname "$0")"
version=1.1.0-dev
parent="$HOME/.local/share/scansnap-local"
root="$parent/$version"
app="$HOME/Applications/ScanSnap Local Preview.app"
case "$root" in
  *[[:space:]]*) echo "SANE requires an installation path without whitespace." >&2; exit 1 ;;
esac
for path in "$root" "$app"; do
  if [ -e "$path" ] || [ -L "$path" ]; then
    echo "Existing installation left untouched: $path" >&2
    exit 1
  fi
done
command -v brew >/dev/null || { echo "Install Homebrew first. See RELEASE.md." >&2; exit 1; }
export PATH="$(brew --prefix jpeg-turbo)/bin:$(brew --prefix)/bin:/usr/bin:/bin:/usr/sbin:/sbin"
for tool in python3 cjpeg djpeg tesseract pkg-config cc; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. See RELEASE.md." >&2; exit 1; }
done
python3 -I -c 'import tkinter' || { echo "Install matching Python Tk. See RELEASE.md." >&2; exit 1; }
tesseract --list-langs | grep -qx eng || { echo "English Tesseract data required." >&2; exit 1; }
mkdir -p "$parent" "$HOME/Applications"
mkdir "$root"
echo "Installing locally in $root"
cp scan blank.py documents.py validation.py reliability.py scanner_gui.py \
   editor.py preview.py exporter.py desktop.py recover_colour.py \
   ix2500.sh duplex-batch.sh build-ix2500.sh ix2500.patch LICENSE COPYING.sane \
   README.md INSTALL.md RELEASE.md IMAGE.md CONNECTIVITY.md improve.py test_replay.py "$root/"
cd "$root"
# Tk comes from the matching Homebrew Python. Keep Pillow local to this preview.
python3 -I -m venv .venv
export PATH="$root/.venv/bin:$PATH"
python3 -I -m pip install --only-binary=:all: Pillow
python3 -I -c 'import tkinter; from PIL import Image, ImageTk'
sh build-ix2500.sh
sh ix2500.sh -V
./scan --help >/dev/null
python3 test_replay.py
python3 -I - "$app" "$version" <<'PY'
from pathlib import Path
import os, plistlib, shlex, sys
app = Path(sys.argv[1])
app.mkdir()
mac = app / 'Contents' / 'MacOS'
mac.mkdir(parents=True)
info = dict(CFBundleExecutable='ScanSnapLocal', CFBundleIdentifier='local.scanner.ix2500.preview',
            CFBundleName='ScanSnap Local Preview', CFBundlePackageType='APPL',
            CFBundleVersion='1', CFBundleShortVersionString=sys.argv[2].split('-')[0],
            NSHighResolutionCapable=True)
(app / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps(info))
launcher = mac / 'ScanSnapLocal'
launcher.write_text(f"""#!/bin/sh
set -eu
umask 077
unset PYTHONHOME PYTHONPATH
export PATH={shlex.quote(os.environ['PATH'])}
cd {shlex.quote(str(Path.cwd()))}
exec {shlex.quote(sys.executable)} -E -s scanner_gui.py
""")
launcher.chmod(0o700)
print(f'Installed {app}')
PY
