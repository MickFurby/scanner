// SPDX-License-Identifier: GPL-3.0-or-later
import SwiftUI
import Vision
import PDFKit
import CoreText
import UniformTypeIdentifiers
func selfTest() throws {
    let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: false)
    defer { try? FileManager.default.removeItem(at: folder) }
    let inputs = try samplePages(["SCANNER ORANGE", "SCANNER BLUE"], in: folder)
    let dutchDir = folder.appendingPathComponent("Dutch")
    try FileManager.default.createDirectory(at: dutchDir, withIntermediateDirectories: false)
    let dutch = try samplePages(["Goedemorgen Nederland"], in: dutchDir)
    for language in Language.supported where language != .english {
        let target = dutchDir.appendingPathComponent(language.rawValue + ".pdf")
        try publish(Batch(dutch).groups, to: target, options: Options(language: language))
        guard PDFDocument(url: target)?.string?.localizedCaseInsensitiveContains("Nederland") == true
        else { throw Failure.verification }
        print(language.rawValue, "OCR passed.")
    }
    try USB.test(inputs, in: folder)
    let output = folder.appendingPathComponent("result.pdf")
    try testEdits(inputs, folder: folder)
    try publish(Batch(inputs.reversed()).groups, to: output, options: Options())
    guard let pdf = PDFDocument(url: output), pdf.pageCount == 2,
          pdf.page(at: 0)?.string?.contains("BLUE") == true,
          pdf.page(at: 1)?.string?.contains("ORANGE") == true else { throw Failure.verification }
    do {
        try publish(Batch(inputs).groups, to: output, options: Options())
        throw Failure.verification
    } catch CocoaError.fileWriteFileExists {}
    print("Native PNG import, page order, Vision OCR, PDF search and overwrite protection passed.")
}

func testEdits(_ inputs: [URL], folder: URL) throws {
    func check(_ value: Bool, line: Int = #line) throws {
        if !value {
            print("Failed editor check at line", line)
            throw Failure.verification
        }
    }
    let original = try inputs.map { try Data(contentsOf: $0) }
    let third = folder.appendingPathComponent("third.png")
    var batch = Batch(inputs + [third], blanks: [third])
    try check(batch.groups[0].count == 2)
    batch.edit(.toggle, at: 2)
    batch.edit(.boundary, at: 1)
    batch.edit(.toggle, at: 1)
    try check(batch.groups.map { $0.map(\.id) } == [[inputs[0]], [third]])
    batch.undo()
    batch.edit(.earlier, at: 1)
    try check(batch.pages[0].split && batch.pages[0].id == inputs[1])
    batch.undo()
    batch.edit(.boundary, at: 1)
    try check(batch.groups.count == 1)
    batch = Batch(inputs)
    batch.edit(.toggle, at: 1)
    batch.edit(.toggle, at: 0)
    try check(batch.groups.isEmpty)
    batch.undo()
    batch.undo()
    batch.edit(.rotate, at: 0)
    batch.edit(.boundary, at: 1)
    let dest = folder.appendingPathComponent("Split.pdf")
    let paths = targets(dest, count: 2)
    try check(paths.map(\.lastPathComponent) == ["Split-01.pdf", "Split-02.pdf"])
    try Data([1]).write(to: paths[1])
    do {
        try publish(batch.groups, to: dest, options: Options())
        throw Failure.verification
    } catch CocoaError.fileWriteFileExists {}
    try check(!FileManager.default.fileExists(atPath: paths[0].path))
    try check(try Data(contentsOf: paths[1]) == Data([1]))
    try FileManager.default.removeItem(at: paths[1])
    try publish(batch.groups, to: dest, options: Options(balance: true, grey: true))
    for (n, path) in paths.enumerated() {
        guard let doc = PDFDocument(url: path), let page = doc.page(at: 0) else { throw Failure.pdf }
        try check(doc.pageCount == 1)
        let rect = page.bounds(for: .mediaBox)
        try check((rect.width < rect.height) == (n == 0))
    }
    try check(try inputs.map { try Data(contentsOf: $0) } == original)
    let sample = try raster(inputs[0])
    let grey = try correct(sample, turns: 0, options: Options(balance: true, grey: true))
    let pixel = CGContext(data: nil, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 4,
                          space: CGColorSpace(name: CGColorSpace.sRGB)!,
                          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let values = pixel.data!.assumingMemoryBound(to: UInt8.self)
    pixel.draw(grey, in: CGRect(x: -200, y: -475, width: 1600, height: 600))
    try check(values[0] == values[1] && values[1] == values[2] && values[0] < 220)
    pixel.draw(grey, in: CGRect(x: -10, y: -10, width: 1600, height: 600))
    try check(abs(Int(values[0])-245) <= 1)
    let ctx = CGContext(data: nil, width: 2480, height: 3508, bitsPerComponent: 8,
                        bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let box = CGRect(x: 0, y: 0, width: 2480, height: 3508)
    ctx.setFillColor(CGColor(gray: 1, alpha: 1))
    ctx.fill(box)
    try check(try looksBlank(ctx.makeImage()!))
    ctx.setFillColor(CGColor(gray: 0, alpha: 1))
    ctx.rotate(by: 2 * .pi / 180)
    for y in stride(from: 200, to: 3200, by: 100) {
        ctx.fill(CGRect(x: 300, y: y, width: 1800, height: 12))
    }
    let skewed = ctx.makeImage()!
    try check(try !looksBlank(skewed))
    try check(try abs(tilt(skewed) + 2) < 0.25)
    let straight = try correct(skewed, turns: 0, options: Options(deskew: true))
    try check(try abs(tilt(straight)) < 0.25)
    print("Edit, blank review, split export, collision and deskew checks passed.")
}

func samplePages(_ words: [String], in folder: URL) throws -> [URL] {
    try words.enumerated().map { index, word -> URL in
        let url = folder.appendingPathComponent(String(format: "side-%04d.png", index+1))
        guard let ctx = CGContext(data: nil, width: 1600, height: 600, bitsPerComponent: 8,
                                  bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        else { throw Failure.image }
        ctx.setFillColor(CGColor(gray: 1, alpha: 1))
        ctx.fill(CGRect(x: 0, y: 0, width: 1600, height: 600))
        ctx.setFillColor(index == 0 ? CGColor(red: 1, green: 0.45, blue: 0, alpha: 1) : CGColor(red: 0, green: 0.3, blue: 0.9, alpha: 1))
        ctx.fill(CGRect(x: 100, y: 450, width: 300, height: 65))
        ctx.textPosition = CGPoint(x: 100, y: 250)
        CTLineDraw(CTLineCreateWithAttributedString(NSAttributedString(
            string: word, attributes: [.font: CTFontCreateWithName(
                "Helvetica" as CFString, 96, nil)])), ctx)
        guard let image = ctx.makeImage(),
              let sink = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)
        else { throw Failure.image }
        CGImageDestinationAddImage(sink, image, nil)
        guard CGImageDestinationFinalize(sink) else { throw Failure.image }
        return url
    }
}

// Exercise the complete split view. Decoding a CGImage alone cannot detect a
// loader that clears its own result each time the image appears.
@MainActor
func testPreviewWindow() async throws {
    let bounds = NSRect(x: 0, y: 0, width: 1024, height: 720)
    let window = NSWindow(contentRect: bounds, styleMask: [.borderless], backing: .buffered, defer: false)
    window.isReleasedWhenClosed = false
    defer { window.close() }
    let hosted = ProcessInfo.processInfo.environment["CI"] == "true"
    var visible: FittedPage?
    var transitions = 0
    let view = NSHostingView(rootView: Review(previewChanged: { page in
        visible = page
        transitions += 1
    }))
    view.sizingOptions = []
    view.frame = bounds
    window.contentView = view
    window.setContentSize(bounds.size)
    // Keep the preview inside the virtual display on hosted Macs. An
    // offscreen window can be occluded before AppKit draws the scroll view.
    if hosted {
        window.center()
        window.makeKeyAndOrderFront(nil)
    } else {
        window.setFrameOrigin(NSPoint(x: -10000, y: -10000))
    }
    window.orderFrontRegardless()

    // Sample the app's own generated content, never the desktop.
    var maxHits = 0
    func orangeVisible() throws -> Bool {
        view.layoutSubtreeIfNeeded()
        window.displayIfNeeded()
        guard let page = visible else { return false }
        let bitmap: NSBitmapImageRep
        if hosted {
            // Hosted display compositing can return an empty cache. Render
            // the mounted page with its actual SwiftUI layout instead.
            guard page.size.width >= 200, page.size.height >= 100 else { return false }
            let renderer = ImageRenderer(content: page)
            renderer.proposedSize = ProposedViewSize(page.size)
            guard let frame = renderer.cgImage else { return false }
            bitmap = NSBitmapImageRep(cgImage: frame)
        } else {
            guard let frame = view.bitmapImageRepForCachingDisplay(in: bounds) else { throw Failure.verification }
            view.cacheDisplay(in: bounds, to: frame)
            bitmap = frame
        }
        var hits = 0
        for y in stride(from: 0, to: bitmap.pixelsHigh, by: 6) {
            for x in stride(from: hosted ? 0 : bitmap.pixelsWide / 4, to: bitmap.pixelsWide, by: 6) {
                guard let color = bitmap.colorAt(x: x, y: y)?.usingColorSpace(.sRGB) else { continue }
                if color.redComponent > 0.85 && color.greenComponent > 0.25 &&
                    color.greenComponent < 0.65 && color.blueComponent < 0.2 { hits += 1 }
            }
        }
        maxHits = max(maxHits, hits)
        return hits > 15
    }
    var consecutive = 0, lastTransition = 0
    for _ in 0..<50 {
        try await Task.sleep(nanoseconds: 200_000_000)
        if transitions != lastTransition { consecutive = 0 }
        lastTransition = transitions
        consecutive = try orangeVisible() ? consecutive + 1 : 0
        if consecutive == 4 {
            print("SwiftUI sample page remained visible across four frames.")
            return
        }
    }
    print("Preview lifecycle events", transitions, "size", visible?.size ?? .zero, "peak orange samples", maxHits)
    throw Failure.verification
}
