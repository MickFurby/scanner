# ScanSnap iX2500 on macOS

For the native v2.0.0 release candidate, see [NATIVE.md](NATIVE.md) and [component notices](NOTICES.md). The Swift app uses Apple Vision and a bundled USB driver. It runs without Python or Homebrew.

For the v1.1 desktop app and installation, start with [RELEASE.md](RELEASE.md).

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

## Command-line scanning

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

## Licence

ScanSnap Local's original source code, scripts, tests, workflow and documentation
are licensed under the GNU General Public License, version 3 or any later
version at your option (`GPL-3.0-or-later`). This includes the project's
original contributions to the backend patch. See [LICENSE](LICENSE) for
the full terms. The software comes without warranty.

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

## Validating a batch

Use `./scan --expected-sheets 4` when loading four sheets. The feeder still
runs to exhaustion. A mismatch stops processing and preserves the raw files.
Live checks expect SANE 1.4.0 with English status lines, a distinct comparison
per pair, sequential page numbers, feeder exhaustion and matching final
counts. A rejected cleanup command is reported separately. Always check
that the panel returns to idle. To review prior runs locally, use
`python3 reliability.py --check /path/to/run/raw` with one or more raw folders.

On a jam or interruption, keep the entire run. Check for incomplete pairs,
clear the feeder and wait for idle. Reload in order and use a new run. A
replay with a scan log must also pass its completion checks. To recover
verified complete pairs from an interrupted run, copy those pairs into
a separate private folder, renumber consecutively starting at 0001, and
replay with the verified sheet count. Identify the result as partial.

Every replay checks PNG framing, checksums and consecutive side numbers.
Repeated identical files warn because two blanks can be indistinguishable.
To detect changes to the order of a **known** set of distinct sides,
save the digests after manually verifying the reference order.

```sh
umask 077
shasum -a 256 /path/to/raw/side-*.png | cut -d' ' -f1 > "$HOME/reference.sha256"
./scan --from-batch /path/to/raw --manifest "$HOME/reference.sha256"
```

The manifest checks the exact same files. Independent rescans have different
bytes. Use numbered originals to check physical order on fresh acquisitions.

## OCR, splitting and review

English is the default. For Dutch, install `brew install tesseract-lang`,
check `tesseract --list-langs` for `nld`, and use `--language nld` or
`--language eng+nld`. Missing data stops the run before feeding paper.

```sh
./scan --from-batch /path/to/raw --auto-split
./scan --from-batch /path/to/raw --start-sheets 1,3 --names-file "$HOME/names.json"
./scan --from-batch /path/to/raw --start-sheets 1 --keep-blanks
```

The default keeps a single review copy. Automatic mode proposes splits
after fully omitted sheets and on fronts with a standalone first-page
marker such as "Page 1 of 3" or "Pagina 1 van 3". Review the raw side ranges
in the index. Explicit starts replace all guesses, using **physical sheet**
numbers before blank removal. Start at 1 alone to merge. A private JSON
file outside the checkout can supply names, e.g. `{"1":"First","3":"Second"}`.
Only retained pages appear in the individual PDFs. Rerunning generates
new output. Thin pencil marks can still disappear during downsampling,
so retain originals and use `--keep-blanks` for sensitive material.

## Performance and optional tools

`output/timings.json` records counts and durations. Acquisition includes
PNG creation by scanimage and is absent during replay. OCR and JPEG encoding
overlap, so stage durations do not add up to elapsed time. PDF quality
defaults to 55. Use `--jpeg-quality 40` for a smaller review copy and check
legibility. OCR always reads original PNGs.

See [installation, CI and the optional desktop window](INSTALL.md),
[offline image experiments](IMAGE.md) and [connectivity research](CONNECTIVITY.md).
For the expanded tests use a temporary virtual environment with Pillow and
pypdf installed and run `python3 -m unittest discover -v` inside it. Dutch
tests require the additional language data. No tests need a scanner.

## iX2500 duplex colour

Rebuild the backend to correct red and blue channel order for the packed
2480 × 3508 front window at 300 dpi. The conversion runs once during USB
capture. The separate 2464-pixel planar decoder, rear side, and existing
PNG files are unchanged. Replaying a PNG never swaps channels.

If an older, unedited batch has reversed front colours, use the following
command with Pillow installed. It requires the original complete scan log
and creates a new batch folder. Choose a destination that does not exist.

```sh
python3 recover_colour.py /path/to/old/raw /path/to/corrected
```

Open the new `corrected/raw` folder in Preview or replay it with the CLI.
Only old, logged packed fronts are converted. Other PNGs are copied exactly.
The tool refuses logs with the new driver marker and leaves the legacy log
behind so the corrected copy cannot be processed a second time by mistake.
Do not pair a legacy log with edited images. To check a live build, scan
a known duplex colour chart with orange, red, blue and neutral patches on
both sides. Compare the raw PNGs, the review window and exported PDF with
colour adjustment disabled. Channel order correction is separate from
colour calibration and reverse-side show-through.
