# ScanSnap Local 1.0.0-rc.1

Local evaluation build for the ScanSnap iX2500 on Apple silicon macOS.
Based on scanner main 3ff9553. This source package builds SANE on the Mac.
It requires network access during setup. Scanning and OCR run locally.
The generated launcher is unsigned and has not been notarised.

## Installation

If you already use ScanSnap Local, you can keep that installation. The RC
has a separate name, build directory and scan history. It never migrates
documents. Check the downloaded ZIP against the separately supplied SHA-256
file before extracting it. Run these commands in the extracted directory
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

## First scan

1. Open **ScanSnap Local RC** in your home Applications folder.
2. Connect one iX2500 by USB and load test sheets. The desktop defaults to
   A4, colour, 300 dpi and English. Select **Keep blank sides** if in doubt.
3. Click **Scan batch** once. Wait for the feeder to empty and the panel
   to return home. If the device stalls, stop and check the raw files.
4. Click **Open output**. Check the PDF and index against the originals.
   A fully blank batch can have an index without a PDF.

Find the installation in `~/.local/share/scansnap-local/1.0.0-rc.1`.
Each run under its `scans` folder contains private files. Keep raw scans,
OCR text, PDFs, discovery information and logs out of support reports.
To use the optional command-line features, change into the installation
directory and follow README.md. The automated development checks described
in INSTALL.md are for a full Git checkout.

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

Quit the RC before changing it. Keep the installation at its original path.
To roll back, use the original app. Before removing the RC, back up and
verify its entire scans folder. Move the RC launcher and its versioned
installation folder to Trash separately only when you no longer need them.
For a failed setup, preserve the partial version directory under a different
name before retrying. Never remove a directory containing your only copies.

See INSTALL.md and COPYING.sane for upstream notices. The owner has yet to
select distribution terms for the original project files. Keep this candidate
private pending that decision and final release approval.
