// SPDX-License-Identifier: GPL-3.0-or-later
import SwiftUI
import Vision
import PDFKit
import CoreText
import UniformTypeIdentifiers

enum Failure: Error { case image, pdf, verification }

func raster(_ url: URL, limit: Int? = nil) throws -> CGImage {
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
              kCGImageSourceCreateThumbnailFromImageAlways: true,
              kCGImageSourceCreateThumbnailWithTransform: true,
              kCGImageSourceThumbnailMaxPixelSize: limit ?? 20000
          ] as CFDictionary) else { throw Failure.image }
    return image
}

func drawPage(_ image: CGImage, in pdf: CGContext) throws {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    try VNImageRequestHandler(cgImage: image).perform([request])

    // Scanner batches use 300 dpi. Vision and PDF both start at bottom left.
    var box = CGRect(x: 0, y: 0, width: CGFloat(image.width) * 72 / 300,
                     height: CGFloat(image.height) * 72 / 300)
    pdf.beginPage(mediaBox: &box)
    pdf.draw(image, in: box)
    let font = CTFontCreateWithName("Helvetica" as CFString, 12, nil)
    for observation in request.results ?? [] {
        guard let candidate = observation.topCandidates(1).first else { continue }
        let rect = VNImageRectForNormalizedRect(observation.boundingBox, image.width, image.height)
            .applying(CGAffineTransform(scaleX: 0.24, y: 0.24))
        let line = CTLineCreateWithAttributedString(NSAttributedString(
            string: candidate.string, attributes: [.font: font]))
        var ascent: CGFloat = 0, descent: CGFloat = 0
        let width = CGFloat(CTLineGetTypographicBounds(line, &ascent, &descent, nil))
        guard width > 0, ascent + descent > 0 else { continue }
        pdf.saveGState()
        pdf.translateBy(x: rect.minX, y: rect.minY)
        pdf.scaleBy(x: rect.width / width, y: rect.height / (ascent + descent))
        pdf.textMatrix = .identity
        pdf.textPosition = CGPoint(x: 0, y: descent)
        pdf.setTextDrawingMode(.invisible)
        CTLineDraw(line, pdf)
        pdf.restoreGState()
    }
    pdf.endPage()
}

func export(_ urls: [URL], to destination: URL) throws {
    let data = NSMutableData()
    guard !urls.isEmpty, let sink = CGDataConsumer(data: data),
          let pdf = CGContext(consumer: sink, mediaBox: nil, nil) else { throw Failure.pdf }
    for url in urls {
        try autoreleasepool { try drawPage(raster(url), in: pdf) }
    }
    pdf.closePDF()
    try (data as Data).write(to: destination, options: .withoutOverwriting)
}

func selfTest() throws {
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
    defer { try? FileManager.default.removeItem(at: folder) }
    let inputs = try ["ORANGE", "BLUE"].map { word -> URL in
        let url = folder.appendingPathComponent(word + ".png")
        guard let ctx = CGContext(data: nil, width: 1600, height: 600, bitsPerComponent: 8,
                                  bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        else { throw Failure.image }
        ctx.setFillColor(CGColor(gray: 1, alpha: 1))
        ctx.fill(CGRect(x: 0, y: 0, width: 1600, height: 600))
        ctx.textPosition = CGPoint(x: 100, y: 250)
        CTLineDraw(CTLineCreateWithAttributedString(NSAttributedString(
            string: "SCANNER " + word, attributes: [.font: CTFontCreateWithName(
                "Helvetica" as CFString, 120, nil)])), ctx)
        guard let image = ctx.makeImage(),
              let sink = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)
        else { throw Failure.image }
        CGImageDestinationAddImage(sink, image, nil)
        guard CGImageDestinationFinalize(sink) else { throw Failure.image }
        return url
    }
    try USB.test(inputs, in: folder)
    let output = folder.appendingPathComponent("result.pdf")
    try export(inputs.reversed(), to: output)
    guard let pdf = PDFDocument(url: output), pdf.pageCount == 2,
          pdf.page(at: 0)?.string?.contains("BLUE") == true,
          pdf.page(at: 1)?.string?.contains("ORANGE") == true else { throw Failure.verification }
    do {
        try export(inputs, to: output)
        throw Failure.verification
    } catch CocoaError.fileWriteFileExists {}
    print("Native PNG import, page order, Vision OCR, PDF search and overwrite protection passed.")
}

@MainActor final class ReviewModel: ObservableObject {
    @Published var pages: [URL] = []
    @Published var selected: URL?
    @Published var busy = false
    @Published var status = "Choose 300 dpi PNG pages for English OCR."

}
struct Review: View {
    @StateObject private var model = ReviewModel()
    private func scan() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = true
        panel.prompt = "Start duplex scan"
        panel.message = "Load A4 sheets and choose where to keep the original colour pages. A new folder will be created. Scanning replaces the current review."
        guard panel.runModal() == .OK, let parent = panel.url else { return }
        let folder = parent.appendingPathComponent("Scan-" + UUID().uuidString)
        model.busy = true
        model.status = "Scanning both sides at 300 dpi. Keep this window open."
        Task {
            defer { model.busy = false }
            do {
                let batch = try await Task.detached { try USB.scan(into: folder) }.value
                model.pages = batch
                model.selected = batch.first
                model.status = "Captured \(batch.count) sides. Check the scanner has returned to its home screen."
            } catch {
                if FileManager.default.fileExists(atPath: folder.path) {
                    model.status = "Incomplete scan. Check paper and panel. Partial files kept in \(folder.lastPathComponent)."
                } else {
                    model.status = "Cannot start. Check that one iX2500 is connected and the folder is writable."
                }
            }
        }
    }
    var body: some View {
        VStack {
            HStack {
                Button("Scan duplex…", action: scan)
                Button("Open PNGs…") {
                    let panel = NSOpenPanel()
                    panel.allowedContentTypes = [.png]
                    panel.allowsMultipleSelection = true
                    guard panel.runModal() == .OK else { return }
                    model.pages = panel.urls.sorted { $0.path.localizedStandardCompare($1.path) == .orderedAscending }
                    model.selected = model.pages.first
                    model.status = "Review pages before exporting."
                }
                if let selected = model.selected, let index = model.pages.firstIndex(of: selected) {
                    Button("Earlier") { model.pages.swapAt(index, index - 1) }.disabled(index == 0)
                    Button("Later") { model.pages.swapAt(index, index + 1) }.disabled(index + 1 == model.pages.count)
                    Button("Exclude") {
                        model.pages.remove(at: index)
                        self.model.selected = model.pages.first
                    }
                }
                Spacer()
                Button("Export searchable PDF…", action: save).disabled(model.pages.isEmpty)
            }
            HSplitView {
                List(model.pages, id: \.self, selection: $model.selected) { url in
                    Text(url.lastPathComponent)
                }.frame(minWidth: 180, idealWidth: 220)
                Group {
                    if let selected = model.selected, let preview = try? raster(selected, limit: 1800) {
                        Image(decorative: preview, scale: 1).resizable().scaledToFit()
                    } else {
                        Text(model.selected == nil ? "No page selected" : "Cannot read this PNG")
                    }
                }.frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            Text(model.status)
        }.padding().frame(minWidth: 800, minHeight: 520).disabled(model.busy)
    }

    // Save the current review independently of the original PNG files.
    private func save() {
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.pdf]
        panel.nameFieldStringValue = "Document.pdf"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        model.busy = true
        model.status = "Recognising text locally…"
        let batch = model.pages
        Task {
            do {
                try await Task.detached { try export(batch, to: url) }.value
                model.status = "Saved \(batch.count) pages."
            } catch CocoaError.fileWriteFileExists {
                model.status = "File already exists. Choose a new filename."
            } catch {
                model.status = "Export failed. Check the images and destination."
            }
            model.busy = false
        }
    }
}

struct ScannerApp: App {
    var body: some Scene { Window("ScanSnap Native Preview", id: "review") { Review() } }
}

@main
enum Entry {
    @MainActor static func main() throws {
        if CommandLine.arguments.contains("--self-test") {
            do { try selfTest() } catch { print("Self-test failed", error); exit(1) }
        } else {
            if CommandLine.arguments.contains("--check-usb") {
                do { _ = try USB.discover(); print("One iX2500 detected.") }
                catch { print("USB discovery failed or device count differs from one."); exit(1) }
                return
            }
            ScannerApp.main()
        }
    }
}
