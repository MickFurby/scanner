# ScanSnap Native preview

This local SwiftUI prototype targets Apple silicon on macOS 14 or later. It uses Apple Vision for English text recognition and Core Graphics for searchable PDF output. It runs without Python or Homebrew. The original 1.1 workflow still handles scanner capture.

Build with the Xcode Command Line Tools in a normal macOS login session.

```sh
sh build-native.sh
open "build/ScanSnap Native.app"
```

The script compiles and ad hoc signs the app. It uses two temporary synthetic PNGs to test recognition, reversed page order, PDFKit text extraction and refusal to overwrite an existing file. Restricted environments can prevent Vision from running.

Select **Open PNGs** and choose 300 dpi scan sides. Files start in natural path order. Use **Earlier**, **Later** and **Exclude** to adjust the export. Reopening the files resets the selection. Originals stay untouched. Export to a new local filename. The app holds the PDF in memory until export, so use small batches. Review the output because OCR can miss text.

The preview has no direct USB capture, Dutch OCR or automatic image correction. The next step is to bundle the patched SANE driver with its native dependencies and verify duplex colours, interrupted scans and panel recovery on the iX2500. Keep the 1.1 installation for scanning during development.
