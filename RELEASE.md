# ScanSnap Local 1.1.0-dev

Local USB scanning and OCR for the ScanSnap iX2500 on Apple silicon macOS.
This source package builds SANE on the Mac.
It requires network access during setup. Scanning and OCR run locally.
The generated launcher is unsigned and has not been notarised.

## Installation

If you already use ScanSnap Local, you can keep that installation. The preview
has a separate name, build directory and scan history. It never migrates
documents. This development build uses a local Python environment for Pillow.
Run these commands from the preview checkout
with Xcode Command Line Tools and Homebrew installed.

```sh
brew install python pkgconf libusb libpng jpeg-turbo tesseract
export PATH="$(brew --prefix)/bin:$PATH"
brew install "python-tk@$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
sh install-macos.sh
```

The installer requires a home path without spaces. It downloads and checks
SANE 1.4.0, applies the USB patch, builds into a private directory and runs
an offline test before creating the launcher. It refuses to replace an
existing installation. The real scanner stays idle throughout setup.

## Review and export

1. Open **ScanSnap Local Preview** in your home Applications folder.
2. Use **Open raw folder** to review an earlier batch containing numbered
   PNG pairs. For a live scan, connect one iX2500, load test sheets and
   click **Scan batch** once. The app captures A4 colour duplex at 300 dpi.
   Wait for the feeder to empty and the panel to return home.
3. Select thumbnails to review both sides. Zoom and drag to inspect details.
   Suspected blank sides start excluded. Check them carefully and select
   **Restore** to include them. Blank detection in the editor runs before OCR.
4. Use **Move up**, **Move down**, **Rotate 90°** and **Exclude** to edit the
   output. **Undo** reverses the last edit. **Split before** starts a document
   at the selected side. Choose **Merge back** on that side to remove the
   boundary. Boundaries move with their side even when it is excluded.
5. Enter a filename without its extension. The default destination is the
   private exports folder. Choose a local folder supporting hard links if
   you need another destination. Avoid shared or synced folders for private
   scans. Multiple PDFs get numbered suffixes. Existing files are preserved.
6. Choose English, Dutch or both. For Dutch install `brew install tesseract-lang`.
   Colour balance, deskew and greyscale apply to exported copies. The
   preview shows the original colour and rotation. Use **Export PDFs**,
   then **Show in Finder** and check the result.

Find the preview in `~/.local/share/scansnap-local/1.1.0-dev`. Local scans are
stored under `scans` and default output under `exports`. **History** reopens
originals from this installation. Unsaved edits are session-only. Use
**Open raw folder** for a different installation. Keep raw files, logs,
PDFs and text private. No scans are sent to a remote service by the app.

## Changes and limits

- Verifies feeder completion, side counts and duplex integrity. Retains raw
  scans for recovery. One rejected cancellation was seen at the end of each
  endurance run. All ten runs returned to idle without restarting.
- Builds searchable PDFs and processes JPEG images alongside OCR. Handwriting
  and faint marks can be missed. Retain originals and check sparse pages.
- Optional CLI features include Dutch OCR with extra language data, document
  grouping, private names, manual splits and adjustable PDF quality.
- USB is the tested acquisition method. Native greyscale, wireless control
  and panel-triggered scanning are outside the supported profile.

## Recovery and removal

Quit the app before changing it. Keep the installation at its original path.
To roll back, use the original app. Before removing the preview, back up and
verify both scans and exports folders. Move the preview launcher and its versioned
installation folder to Trash separately only when you no longer need them.
For a failed setup, preserve the partial version directory under a different
name before retrying. Never remove a directory containing your only copies.

Original project material is licensed under GPL-3.0-or-later. See LICENSE
and README.md for the licence and scope, and INSTALL.md and COPYING.sane for
the SANE notices.
