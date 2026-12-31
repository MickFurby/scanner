// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import Vision

struct Side: Identifiable, Equatable {
    let id: URL
    var turns = 0
    var excluded = false
    var split = false
    var blank = false
}

struct Batch {
    private(set) var pages: [Side]
    private var history: [[Side]] = []
    init(_ urls: [URL], blanks: Set<URL> = []) {
        pages = urls.map { Side(id: $0, excluded: blanks.contains($0), blank: blanks.contains($0)) }
    }

    enum Edit { case earlier, later, rotate, toggle, boundary }
    var canUndo: Bool { !history.isEmpty }
    mutating func undo() {
        if let previous = history.popLast() { pages = previous }
    }

    mutating func edit(_ action: Edit, at index: Int) {
        guard pages.indices.contains(index) else { return }
        let original = pages
        switch action {
        case .earlier:
            guard index > 0 else { return }
            pages.swapAt(index, index - 1)
        case .later:
            guard index + 1 < pages.count else { return }
            pages.swapAt(index, index + 1)
        case .rotate: pages[index].turns = (pages[index].turns + 1) % 4
        case .toggle: pages[index].excluded.toggle()
        case .boundary:
            guard index > 0 || pages[index].split else { return }
            pages[index].split.toggle()
        }
        history.append(original)
    }

    var groups: [[Side]] {
        var result = [[Side]]()
        var current = [Side]()
        for page in pages {
            if page.split && !current.isEmpty {
                result.append(current)
                current = []
            }
            if !page.excluded { current.append(page) }
        }
        if !current.isEmpty { result.append(current) }
        return result
    }
}

enum Language: String, CaseIterable {
    case english = "English", dutch = "Dutch", both = "English + Dutch"
    var codes: [String] {
        switch self {
        case .english: return ["en-US"]
        case .dutch: return ["nl-NL"]
        case .both: return ["en-US", "nl-NL"]
        }
    }
    static let supported: [Language] = {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        let available = (try? request.supportedRecognitionLanguages()) ?? ["en-US"]
        return allCases.filter { Set($0.codes).isSubset(of: available) }
    }()
}

struct Options: Equatable {
    var language: Language = .english
    var balance = false
    var deskew = false
    var grey = false
}

func targets(_ destination: URL, count: Int) -> [URL] {
    if count == 1 { return [destination] }
    let base = destination.deletingPathExtension().lastPathComponent
    return (0..<count).map {
        destination.deletingLastPathComponent()
            .appendingPathComponent(base + String(format: "-%02d.pdf", $0 + 1))
    }
}

func publish(_ groups: [[Side]], to destination: URL, options: Options,
             progress: (Int) -> Void = { _ in }) throws {
    let fm = FileManager.default
    guard !groups.isEmpty, groups.allSatisfy({ !$0.isEmpty }),
          Language.supported.contains(options.language) else { throw Failure.pdf }
    let paths = targets(destination, count: groups.count)
    guard !paths.contains(where: { fm.fileExists(atPath: $0.path) }) else {
        throw CocoaError(.fileWriteFileExists)
    }
    let stage = destination.deletingLastPathComponent().appendingPathComponent(".scan-" + UUID().uuidString)
    try fm.createDirectory(at: stage, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
    defer { try? fm.removeItem(at: stage) }
    var files = [URL]()
    var number = 0
    for group in groups {
        let file = stage.appendingPathComponent(UUID().uuidString)
        try autoreleasepool {
            try export(group, to: file, options: options) {
                number += 1
                progress(number)
            }
        }
        files.append(file)
    }
    // A hard link publishes a finished PDF without replacing a concurrent writer.
    var linked = [(URL, URL)]()
    do {
        for (source, target) in zip(files, paths) {
            try fm.linkItem(at: source, to: target)
            linked.append((source, target))
        }
    } catch {
        for (source, target) in linked {
            var a = stat(), b = stat()
            if lstat(source.path, &a) == 0, lstat(target.path, &b) == 0,
               a.st_dev == b.st_dev, a.st_ino == b.st_ino { try? fm.removeItem(at: target) }
        }
        throw error
    }
}
