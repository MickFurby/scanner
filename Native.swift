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

func drawPage(_ image: CGImage, in pdf: CGContext, language: Language) throws {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = language.codes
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

func export(_ pages: [Side], to destination: URL, options: Options, progress: () -> Void) throws {
    let data = NSMutableData()
    guard !pages.isEmpty, let sink = CGDataConsumer(data: data),
          let pdf = CGContext(consumer: sink, mediaBox: nil, nil) else { throw Failure.pdf }
    for page in pages {
        try autoreleasepool { try drawPage(prepared(page, options), in: pdf, language: options.language) }
        progress()
    }
    pdf.closePDF()
    try (data as Data).write(to: destination, options: .withoutOverwriting)
}

@MainActor final class ReviewModel: ObservableObject {
    @Published var batch = Batch([])
    @Published var selected: URL?
    @Published var options = Options()
    @Published var busy = false
    @Published var zoom = 1.0
    @Published var status = "Scan sheets or open 300 dpi PNG pages."
    @Published var recent: [URL] = (UserDefaults.standard.stringArray(forKey: "scanFolders") ?? []).map { URL(fileURLWithPath: $0) }.filter {
        FileManager.default.fileExists(atPath: $0.path)
    }

    func load(_ urls: [URL], folder: URL? = nil) async {
        busy = true
        status = "Checking for blank sides…"
        let next = await Task.detached { inspect(urls) }.value
        batch = next
        selected = urls.first
        zoom = 1
        if let folder {
            recent = Array(([folder] + recent.filter { $0 != folder }).prefix(10))
            UserDefaults.standard.set(recent.map(\.path), forKey: "scanFolders")
        }
        let blanks = next.pages.filter(\.blank).count
        status = "\(urls.count) sides. \(blanks) possible blanks excluded. Review before export."
        busy = false
    }

    func reopen(_ folder: URL) {
        guard let urls = try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)
            .filter({ $0.lastPathComponent.range(of: #"^side-[0-9]{4,}\.png$"#, options: .regularExpression) != nil })
            .sorted(by: { $0.path.localizedStandardCompare($1.path) == .orderedAscending }),
            !urls.isEmpty else { status = "Cannot reopen this batch."; return }
        Task { await load(urls, folder: folder) }
    }
}

struct Review: View {
    var previewChanged: ((FittedPage?) -> Void)? = nil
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
                await model.load(batch, folder: folder)
                model.status += " Check the scanner panel."
            } catch {
                if FileManager.default.fileExists(atPath: folder.path) {
                    model.status = "Incomplete scan. Check paper and panel. Partial files kept in \(folder.lastPathComponent)."
                } else {
                    model.status = "Cannot start. Check that one iX2500 is connected and the folder is writable."
                }
            }
        }
    }

    private var index: Int? { model.batch.pages.firstIndex { $0.id == model.selected } }

    private var actions: some View {
        HStack {
            Button("Scan duplex…", action: scan)
            Button("Open PNGs…") {
                let panel = NSOpenPanel()
                panel.allowedContentTypes = [.png]
                panel.allowsMultipleSelection = true
                guard panel.runModal() == .OK else { return }
                let urls = panel.urls.sorted { $0.path.localizedStandardCompare($1.path) == .orderedAscending }
                Task { await model.load(urls) }
            }
            Menu("History") {
                ForEach(model.recent, id: \.self) { folder in
                    Button(folder.lastPathComponent) { model.reopen(folder) }
                }
                Divider()
                Button("Clear history") {
                    model.recent = []
                    UserDefaults.standard.removeObject(forKey: "scanFolders")
                }
            }.fixedSize().disabled(model.recent.isEmpty)
            Spacer()
            let count = model.batch.groups.count
            Text("\(count) PDF\(count == 1 ? "" : "s")")
            Button("Export searchable PDF…", action: save)
                .disabled(count == 0).buttonStyle(.borderedProminent)
        }
    }

    private var edits: some View {
        HStack {
            if let i = index {
                let page = model.batch.pages[i]
                Button("Earlier") { model.batch.edit(.earlier, at: i) }.disabled(i == 0)
                Button("Later") { model.batch.edit(.later, at: i) }.disabled(i+1 == model.batch.pages.count)
                Button("Rotate 90° ↻") { model.batch.edit(.rotate, at: i) }
                Button(page.excluded ? "Restore" : "Exclude") { model.batch.edit(.toggle, at: i) }
                Button(page.split ? "Merge" : "Split before") { model.batch.edit(.boundary, at: i) }
                    .disabled(i == 0 && !page.split)
            }
            Button("Undo") { model.batch.undo() }.keyboardShortcut("z").disabled(!model.batch.canUndo)
            Spacer()
            Button("Fit") { model.zoom = 1 }
            Slider(value: $model.zoom, in: 1...4).frame(width: 110).accessibilityLabel("Zoom")
        }
    }

    private var settings: some View {
        HStack(spacing: 18) {
            Picker("OCR", selection: $model.options.language) {
                ForEach(Language.supported, id: \.self) { lang in Text(lang.rawValue).tag(lang) }
            }.fixedSize()
            Toggle("Balance paper", isOn: $model.options.balance)
            Toggle("Deskew", isOn: $model.options.deskew)
            Toggle("Greyscale", isOn: $model.options.grey)
            Spacer()
        }
    }

    var body: some View {
        VStack(spacing: 12) {
            actions
            edits
            HSplitView {
                List(model.batch.pages, selection: $model.selected) { side in
                    VStack(alignment: .leading) {
                        if side.split { Label("New document", systemImage: "scissors").foregroundStyle(.blue) }
                        Text(side.id.lastPathComponent).strikethrough(side.excluded)
                        HStack {
                            if side.turns != 0 { Text("\(side.turns * 90)°") }
                            if side.blank { Text("Check blank") }
                            if side.excluded { Text("Excluded") }
                        }.font(.caption).foregroundStyle(.secondary)
                    }.padding(.vertical, 3)
                }.frame(minWidth: 190, idealWidth: 220)
                Group {
                    if let i = index {
                        let side = model.batch.pages[i]
                        PagePreview(previewChanged: previewChanged, side: side, options: model.options, zoom: model.zoom)
                            .id(side.id)
                    } else {
                        Text("Select a page to review")
                    }
                }.frame(minWidth: 360, maxWidth: .infinity, minHeight: 180, maxHeight: .infinity)
            }
            settings
            HStack {
                if model.busy { ProgressView().controlSize(.small) }
                Text(model.status).foregroundStyle(.secondary)
                Spacer()
            }
        }.padding().frame(minWidth: 900, minHeight: 560).disabled(model.busy)
        .task {
            guard CommandLine.arguments.contains("--demo"), model.batch.pages.isEmpty else { return }
            let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
            do {
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
                let urls = try samplePages(["SCANNER ORANGE", "SCANNER BLUE", "Goedemorgen Nederland"], in: folder)
                await model.load(urls)
                model.status = "Three sample pages. Edits affect only the preview and exported PDFs."
            } catch { model.status = "Unable to prepare sample pages." }
        }
    }

    private func save() {
        let groups = model.batch.groups
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.pdf]
        panel.nameFieldStringValue = "Document.pdf"
        if groups.count > 1 {
            panel.message = "Use a base name. \(groups.count) PDFs will be numbered -01, -02 and so on."
        }
        guard panel.runModal() == .OK, let url = panel.url else { return }
        let options = model.options
        let count = groups.reduce(0) { $0 + $1.count }
        model.busy = true
        model.status = "Recognising text locally…"
        let state = model
        Task {
            defer { state.busy = false }
            do {
                try await Task.detached {
                    try publish(groups, to: url, options: options) { n in
                        DispatchQueue.main.async { state.status = "Processed \(n) of \(count) pages." }
                    }
                }.value
                state.status = "Saved \(count) pages across \(groups.count) PDF files."
            } catch CocoaError.fileWriteFileExists {
                state.status = "File already exists. Choose a new filename."
            } catch CorrectionError.darkPaper {
                state.status = "Could not identify white paper. Turn off Balance paper and retry."
            } catch {
                state.status = "Export failed. Check the images and use a writable local folder supporting hard links."
            }
        }
    }
}

@MainActor final class Rendering: ObservableObject {
    @Published var image: CGImage?
    @Published var error: String?
}

struct FittedPage: View {
    let image: CGImage
    let size: CGSize
    var body: some View {
        Image(decorative: image, scale: 1).resizable().scaledToFit()
            .frame(width: size.width, height: size.height)
    }
}

struct PagePreview: View {
    var previewChanged: ((FittedPage?) -> Void)? = nil
    let side: Side
    let options: Options
    let zoom: Double
    @StateObject private var rendering = Rendering()
    private struct Key: Equatable {
        let url: URL
        let turns: Int
        let options: Options
    }

    var body: some View {
        // Keep the task on a stable parent. A Group distributes it to each
        // conditional child, restarting the load when the spinner disappears.
        GeometryReader { bounds in
            ZStack {
                if let image = rendering.image {
                    ScrollView([.horizontal, .vertical]) {
                        let size = CGSize(width: bounds.size.width * zoom, height: bounds.size.height * zoom)
                        let page = FittedPage(image: image, size: size)
                        page.onChange(of: size, initial: true) { _, _ in previewChanged?(page) }
                            .onDisappear { previewChanged?(nil) }
                    }
                } else if let message = rendering.error {
                    Text(message)
                } else {
                    ProgressView("Loading page…")
                }
            }
            .frame(width: bounds.size.width, height: bounds.size.height)
        }
        .task(id: Key(url: side.id, turns: side.turns, options: options)) {
            rendering.image = nil
            rendering.error = nil
            let page = side, settings = options
            do {
                let result = try await Task.detached { try prepared(page, settings) }.value
                if !Task.isCancelled { rendering.image = result }
            } catch {
                if !Task.isCancelled {
                    rendering.error = error is CorrectionError ? "Turn off Balance paper for this image." : "Cannot read the selected PNG."
                }
            }
        }
    }
}
struct ScannerApp: App {
    var body: some Scene { Window(CommandLine.arguments.contains("--demo") ? "ScanSnap Native · Sample pages" : "ScanSnap Native Preview", id: "review") { Review() } }
}

@main
enum Entry {
    @MainActor static func main() throws {
        if CommandLine.arguments.contains("--test-preview") {
            guard CommandLine.arguments.contains("--demo") else { exit(2) }
            let app = NSApplication.shared
            Task { @MainActor in
                do { try await testPreviewWindow(); exit(0) }
                catch { print("Preview test failed", error); exit(1) }
            }
            app.run()
            return
        }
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
