# Fresh macOS build and release checks

Start with an empty checkout directory on a Mac with Xcode Command Line Tools
and Homebrew. Run `xcode-select --install` if the developer tools are missing.
Use a checkout path without whitespace for the SANE build. The commands below
use a fresh clone and the current Homebrew formulae. No scanner is needed.

```sh
git clone https://github.com/MickFurby/scanner.git scanner
cd scanner
brew install python pkgconf libusb libpng jpeg-turbo tesseract
export PATH="$(brew --prefix jpeg-turbo)/bin:$PATH"
brew list --versions python pkgconf libusb libpng jpeg-turbo tesseract
tesseract --list-langs
sh build-ix2500.sh
sh ix2500.sh -V
./scan --help
python3 -m unittest discover -v
python3 check_release.py
```

Check that Tesseract lists `eng`, both scanimage and its backend report 1.4.0,
and all tests pass. The USB backend and its configuration live inside the
checkout. The build verifies the SANE archive hash before unpacking, requires
PNG and USB support and changes the local prefix pointer only on success.
Rebuild if the checkout moves. Keep the JPEG tools on PATH in new shells.

The macOS workflow runs on a fresh hosted runner. It installs dependencies,
builds locally and runs synthetic tests without uploading artifacts. It does
not exercise a physical scanner. Homebrew versions may change. Record actual
versions, macOS release and CPU architecture alongside each test result.

## Publication checks

Stage only reviewed files. Run `python3 check_release.py` before committing.
It reads the Git index, including staged ignore rules, and rejects paths outside
the source allowlist, links, unexpected binary data and common credential or
machine-specific patterns. It never walks ignored scan directories. Inspect
`git diff --cached` locally for content the heuristics cannot recognise, such
as personal correspondence copied into source. Review every allowlist change.
CI checks the committed snapshot after publication. It cannot retract a leak.

## Source and notices

- The checkout distributes `ix2500.patch` against SANE backends 1.4.0.
  See [SANE upstream](https://gitlab.com/sane-project/backends), the
  `backend/fujitsu.c` header in the verified archive, and the author credits
  in README.md. The header specifies GPL version 2 or later and describes
  the optional SANE library linking exception. The patch preserves that
  header. COPYING.sane matches the archive's COPYING.
- The build downloads SANE separately. Homebrew supplies Python, pkgconf,
  libusb, libpng, jpeg-turbo, Tesseract and its English data. No dependency
  binaries, training data or compiled backend are part of this source tree.
- Original ScanSnap Local material is licensed under GPL-3.0-or-later.
  The installer copies LICENSE and COPYING.sane into the version directory.
  The patch retains the upstream copyright and exception notice. It records
  the date and scope of the local modifications in the patched source.
  Review corresponding source and notices before distributing any binaries.

## Optional macOS window

After the backend build, check for Tk with `python3 -c 'import tkinter'`.
If missing, install the Tk formula matching your Homebrew Python version,
for example `brew install python-tk@3.15` for Python 3.15. Keep the JPEG
tools on PATH and run `python3 scanner_gui.py` from Terminal.

Load the feeder and choose **Scan batch** once. The window runs the same
local USB command with English OCR and can retain blank sides. Wait for
completion before closing. **Open output** reveals the completed folder
in Finder, including the index for review. No web server is started.
