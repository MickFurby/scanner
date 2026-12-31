# ScanSnap Native preview

This local SwiftUI prototype targets Apple silicon and macOS 14 or later. Build on the Mac used for testing. The minimum OS of the bundled libraries depends on the build machine. Keep the 1.1 installation available during testing.

## Build and verify

Use Xcode Command Line Tools and the Homebrew build dependencies in INSTALL.md for the patched SANE backend. Build in a checkout whose path contains no spaces or colons. Run the following in a normal macOS login session.

```sh
sh build-ix2500.sh
sh build-native.sh
"build/ScanSnap Native.app/Contents/MacOS/Scanner" --check-usb
open "build/ScanSnap Native.app"
```

The build packages scanimage, the Fujitsu backend, SANE, libusb, libpng and libjpeg, then ad hoc signs the bundle. Runtime requires neither Python nor Homebrew. The app uses Apple Vision for English OCR and Core Graphics for PDF output. This is a local development build. Before binary distribution, review third-party notices and corresponding source, build paths, deployment targets, signing and notarisation.

The build runs synthetic checks for duplex completion, invalid batches, OCR, PDFKit text extraction, page order and overwrite protection. The separate USB check expects one iX2500 and does not feed paper.

## Live test

1. Close other scanner apps. Load three non-sensitive A4 sheets with known front and back markers and colour samples.
2. Choose **Scan duplex…** and select a private local parent folder. **Start duplex scan** captures 300 dpi colour PNGs in a new Scan- folder. Keep the window open.
3. Check that the panel returns home, six sides appear in order and the front colours match. If scanning fails, check the paper and panel. Partial captures stay in their own folder. Reload the complete batch before retrying.
4. Review pages with **Earlier**, **Later** and **Exclude**. Export to a new PDF filename and search for a known English word. Verify the PDF visually. OCR can miss faint text. Keep batches small because the PDF is assembled in memory.

Use **Open PNGs** to review existing 300 dpi pages in natural path order. Opening or capturing another batch resets the review. Original images remain unchanged. Dutch OCR and automatic image correction are still pending.

## Live result for 07c9f9e

A local test harness called the Swift capture and export functions directly with the bundled iX2500 driver. Three A4 sheets produced six validated sides and a six-page PDF. PDFKit found searchable text on all three fronts. The operator confirmed correct colours on pages 1, 3 and 5, correct order across all six pages and a normal touchscreen after scanning.

## SwiftUI live result

The operator completed a three-sheet scan, moved page 3 earlier and back, and exported through the SwiftUI window. The touchscreen returned to normal. All six PDF pages matched their corresponding original images in order when rendered at 320 × 452 in greyscale. PDFKit extracted letters on all six sides, including the backs. This confirms a searchable layer. OCR accuracy and the effect of show-through remain unverified.
