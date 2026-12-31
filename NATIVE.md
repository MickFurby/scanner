# ScanSnap Native 2.0.0

The prebuilt app requires an Apple silicon Mac with macOS 27.2 or later. The build sets the minimum macOS version to the highest requirement across the Swift executable, USB helper and bundled libraries. Check the version printed by the build before moving the app. You can keep your v1.1 installation.

## Install the app

Download **ScanSnap-Native-2.0.0-arm64.zip** and **SHA256SUMS** from the [v2.0.0 release](https://github.com/MickFurby/scanner/releases/tag/v2.0.0). In the download folder, run the following command and check that the app archive reports OK.

```sh
grep '  ScanSnap-Native-2.0.0-arm64.zip$' SHA256SUMS | shasum -a 256 -c -
```

Extract the ZIP and move ScanSnap Native.app to Applications. This build has an ad hoc signature. It lacks Developer ID signing and Apple notarisation, so macOS may block it. You can build locally from the **ScanSnap-Sources-2.0.0.zip** kit using its BUILD.md instructions. The kit includes the project, dependency sources and build recipes.

## Build and verify

Use Xcode Command Line Tools and the Homebrew build dependencies in INSTALL.md for the patched SANE backend. Build in a checkout whose path contains no spaces or colons. Run the following in a normal macOS login session.

```sh
sh build-ix2500.sh --native
sh build-native.sh
"build/ScanSnap Native.app/Contents/MacOS/Scanner" --check-usb
open "build/ScanSnap Native.app"
```

The build packages scanimage, the Fujitsu backend, SANE, libusb, libpng and libjpeg, then ad hoc signs the bundle. Runtime requires neither Python nor Homebrew. The app uses Apple Vision for local OCR and Core Graphics for PDF output. See [component notices](NOTICES.md) for the bundled software.

The build runs synthetic checks for duplex completion, invalid batches, OCR, PDFKit text extraction, page order and overwrite protection. The separate USB check expects one iX2500 and does not feed paper.

## Live test

1. Close other scanner apps. Load three non-sensitive A4 sheets with known front and back markers and colour samples.
2. Choose **Scan duplex…** and select a private local parent folder. **Start duplex scan** captures 300 dpi colour PNGs in a new Scan- folder. Keep the window open.
3. Check that the panel returns home, six sides appear in order and the front colours match. If scanning fails, check the paper and panel. Partial captures stay in their own folder. Reload the complete batch before retrying.
4. Review pages with **Earlier**, **Later** and **Exclude**. Export to a new PDF filename and search for a known English word. Verify the PDF visually. OCR can miss faint text. Keep batches small because the PDF is assembled in memory.

## Review and export

Choose **Open PNGs** for 300 dpi images in natural filename order. **History** remembers the last ten successful native capture folders in local app preferences. Clearing history forgets the paths and keeps the originals. Opening a batch resets page edits. Reopen older batches with **Open PNGs**.

- Check sides marked **Check blank** before exporting. They are initially excluded for recognised A4 scan sizes. Select **Restore** to keep faint writing or an intentional blank.
- Move pages with **Earlier** and **Later**. **Rotate 90°** turns clockwise. **Undo** reverses a page edit. Zoom and **Fit** change only the view.
- **Split before** starts another document. **Merge** removes the selected boundary. The marker moves with its page and survives exclusion. Empty documents are skipped.
- Choose English, Dutch or both when offered by macOS Vision. Optional **Balance paper**, **Deskew** and **Greyscale** affect the preview, OCR input and PDF. Balance needs light paper. Deskew corrects angles up to four degrees when there is enough evidence. Original PNG files stay unchanged.
- Choose a new filename on a local volume supporting hard links. With two documents, Document.pdf produces Document-01.pdf and Document-02.pdf. Existing names block export. Keep the app open until export finishes.

### Try without a scanner

Run the command below after building. It opens three synthetic pages in a separate window.

```sh
open -n "build/ScanSnap Native.app" --args --demo
```

Rotate page 1, then undo. Exclude and restore page 2. Split before page 3, select English + Dutch if available and export. Expect two PDFs with two pages and one page respectively. Search the second for Nederland.

## Live result for 07c9f9e

A local test harness called the Swift capture and export functions directly with the bundled iX2500 driver. Three A4 sheets produced six validated sides and a six-page PDF. PDFKit found searchable text on all three fronts. The operator confirmed correct colours on pages 1, 3 and 5, correct order across all six pages and a normal touchscreen after scanning.

## Initial SwiftUI live result before the editing update

The operator completed a three-sheet scan, moved page 3 earlier and back, and exported through the SwiftUI window. The touchscreen returned to normal. All six PDF pages matched their corresponding original images in order when rendered at 320 × 452 in greyscale. PDFKit extracted letters on all six sides, including the backs. This confirms a searchable layer. OCR accuracy and the effect of show-through remain unverified.

## SwiftUI sample test for f4293d9

After the preview fix, the operator confirmed the orange sample appeared and the editing workflow worked as expected. The test covered rotation and undo on page 1, exclusion and restoration of page 2, and a split before page 3. Export with English + Dutch selected produced two PDFs with two pages and one page respectively.

## Packaged 2.0.0 RC1 colour test

The operator scanned three sheets through one instance of the packaged app with paper balance, deskew and greyscale disabled. All six PDF pages matched their corresponding PNGs in order at 320 × 452 in sRGB. PDFKit found text on every side. Visual checks confirmed the orange logo on page 1, the red logo on page 3 and the blue logo and headings on page 5. The touchscreen returned to normal. This verifies colour handling on the tested iX2500. OCR accuracy on reverse sides remains unverified.

## Packaged 2.0.0 RC2 colour test

A three-sheet duplex scan produced six ordered PDF pages. Each matched its original at 320 × 452 in sRGB. The operator confirmed correct colour, image quality and normal touchscreen recovery. PDFKit detected text on every side. Check reverse sides for show-through and verify OCR manually.

## Build compatibility

Build the native target from a clean checkout. Install the Xcode Command Line Tools and run `brew install pkgconf libusb libpng jpeg-turbo` before the build commands above.

The local arm64 build on macOS 27.2.1 has the following deployment targets.

| Binary | Minimum macOS |
| --- | --- |
| Swift executable | 14.0 |
| libusb 1.0.30, libpng 1.6.59, libjpeg-turbo 3.2.2 | 27.0 |
| SANE 1.4.0 helper, loader and patched Fujitsu driver | 27.2 |

The complete local app requires macOS 27.2 or later on Apple silicon. Rebuilding on an older runner tests source compatibility. It cannot lower the requirements of a previously compiled bundle. CI builds from source and runs offline synthetic tests without scanner hardware. Dutch OCR depends on available Vision languages. Intel and older macOS binaries have not been qualified.

### Distribution checklist for maintainers

- Keep the exact project revision, patched SANE sources, build scripts, library sources and any package patches and build instructions together. Verify that the source package reproduces the components actually shipped and make corresponding source available alongside the binary. A GitHub source snapshot alone omits the downloaded dependencies.
- Check the generated Licenses directory against the bundled components. Confirm replacement of the shared libusb library and document any signing steps for a modified build. See the [GPL](https://www.gnu.org/licenses/gpl-3.0.html), [LGPL](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html) and [libjpeg-turbo licensing notes](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/LICENSE.md).
- Test the final distribution build on the oldest supported OS and a physical iX2500. Verify the Developer ID signature, notarisation and Gatekeeper assessment before advertising a signed download. The current builds use local ad hoc signatures.
