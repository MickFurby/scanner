# ScanSnap iX2500 on macOS

Experimental local USB workflow for A4 colour duplex at 300 dpi.
Use test sheets first. Native greyscale has caused device errors.
Wi-Fi and touchscreen initiation are untested.

## Setup

Install Xcode Command Line Tools and Homebrew, then run from the checkout

```sh
brew install python pkgconf libusb libpng jpeg-turbo tesseract
export PATH="$(brew --prefix jpeg-turbo)/bin:$PATH"
sh build-ix2500.sh
sh ix2500.sh -V
./scan --help
```

The build downloads SANE 1.4.0, verifies SHA-256 and builds inside this
directory. Rebuild after moving it. English OCR data is required.
PDF assembly expects the classic Tesseract PDF layout tested with 5.5.6.

## Scanning

Connect one iX2500 over USB, load the feeder and run `./scan` in Terminal.
For multiple scanners, use `sh ix2500.sh -L` and set `IX2500_DEVICE`
locally to the desired SANE device name. Keep device listings private.

The backend reads front and back separately until the feeder empties.
Verify page counts and panel state after each batch. Cleanup may report
a rejected cancel command. Stop if the panel keeps counting or an I/O
error occurs. Check the raw files before retrying.

Each run creates a private directory under `scans/`. Live runs retain
original PNG pairs and logs under `raw/`. Inspect `output/index.txt`
for omitted or sparse sides. The searchable batch PDF, OCR text and
review copy treat the batch as one document. Separate unrelated documents
before scanning. An all-blank batch produces no PDF by default.

To recover omitted sides without using USB, replace the example path
with a raw directory containing numbered pairs starting at side-0001.png.

```sh
./scan --from-batch /path/to/raw --keep-blanks
```

Replay writes a new run and leaves the input untouched. All outputs,
including logs and source paths, may contain private information.
Git ignores everything except explicitly listed project files.

## Upstream

`ix2500.patch` modifies the Fujitsu backend in
[SANE backends](https://gitlab.com/sane-project/backends) for USB lamp
handling, frame decoding and sequential duplex acquisition.
Upstream backend copyright belongs to Randolph Bentson (2000),
Frederik Ramm (2001), Oliver Schirrmeister (2001–2004) and
m. allan noah (2003–2023). See backend/fujitsu.c in the pinned source
for GPL v2 or later terms and the SANE linking exception.
COPYING.sane contains the upstream GPL v2 text.

## Offline check

Run `python3 test_replay.py` after installing the OCR and JPEG tools.
It generates two white pages in a temporary directory and checks omission,
two-page recovery and unchanged originals. Blank detection only targets
the two observed A4 widths (2464 and 2480 pixels at 3508 pixels high).
Unexpected dimensions are retained for review.
